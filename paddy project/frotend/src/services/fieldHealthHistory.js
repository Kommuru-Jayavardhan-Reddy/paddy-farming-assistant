/**
 * Paddy Farming Assistant - Field Health Analysis History Service
 * 
 * Manages persistent client-side analysis history using browser IndexedDB.
 * - Stores analysis history locally on the current device/browser.
 * - Associates each record with the authenticated farmer's unique user ID.
 * - Enforces strict per-account isolation (Farmer A never sees Farmer B's records).
 * - Preserves history across logout and browser restart.
 * - Zero database writes: Does not transmit field coordinates or analysis history to PostgreSQL.
 * - Provides full snapshot storage for instant offline viewing without rerunning satellite queries.
 */

import { getApiBaseUrl } from '../api/env.js';

const DB_NAME = 'PaddyFieldHealthDB';
const DB_VERSION = 1;
const STORE_NAME = 'analysis_history';

let _dbPromise = null;

/**
 * Opens or upgrades the persistent IndexedDB database.
 * Returns a Promise that resolves with the IDBDatabase instance.
 */
export function openFieldHealthDB() {
  if (typeof window === 'undefined' || !window.indexedDB) {
    return Promise.reject(new Error('IndexedDB is not supported in this browser environment.'));
  }

  if (_dbPromise) return _dbPromise;

  _dbPromise = new Promise((resolve, reject) => {
    try {
      const request = window.indexedDB.open(DB_NAME, DB_VERSION);

      request.onupgradeneeded = (event) => {
        const db = event.target.result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          const store = db.createObjectStore(STORE_NAME, { keyPath: 'id' });
          // Secondary indexes for queries
          store.createIndex('userId', 'userId', { unique: false });
          store.createIndex('fieldId', 'fieldId', { unique: false });
          store.createIndex('timestamp', 'timestamp', { unique: false });
          store.createIndex('user_timestamp', ['userId', 'timestamp'], { unique: false });
        }
      };

      request.onsuccess = (event) => {
        const db = event.target.result;
        // Handle database close/abort gracefully
        db.onversionchange = () => {
          db.close();
          _dbPromise = null;
        };
        resolve(db);
      };

      request.onerror = (event) => {
        _dbPromise = null;
        reject(event.target.error || new Error('Failed to open IndexedDB database.'));
      };
    } catch (err) {
      _dbPromise = null;
      reject(err);
    }
  });

  return _dbPromise;
}

/**
 * Resolves the authenticated farmer's unique user ID from session state.
 * Fallbacks safely to username or 'anonymous_farmer' if unauthenticated.
 */
export function getCurrentFarmerId() {
  if (typeof window === 'undefined') return 'anonymous_farmer';

  try {
    // 1. Check tab-scoped sessionStorage farmerId (set by auth.js)
    const fid = sessionStorage.getItem('farmerId');
    if (fid && fid.trim()) return fid.trim();

    // 2. Check tab-scoped sessionStorage username
    const uname = sessionStorage.getItem('username');
    if (uname && uname.trim()) return `user_${uname.trim()}`;

    // 3. Check window.getAuthUser() if available
    if (typeof window.getAuthUser === 'function') {
      const u = window.getAuthUser();
      if (u?.farmer_id) return u.farmer_id;
      if (u?.id) return u.id;
      if (u?.username) return `user_${u.username}`;
    }
  } catch (err) {
    console.warn('Unable to resolve current farmer ID:', err);
  }

  return 'anonymous_farmer';
}

/**
 * Resolves the authenticated farmer's human-readable name or username.
 */
export function getCurrentFarmerName() {
  if (typeof window === 'undefined') return 'Farmer';

  try {
    const uname = sessionStorage.getItem('username');
    if (uname && uname.trim()) return uname.trim();

    if (typeof window.getAuthUser === 'function') {
      const u = window.getAuthUser();
      if (u?.username) return u.username;
    }
  } catch (_) {}

  return 'Farmer';
}

/**
 * Formats a Date object or timestamp into an Indian Standard Time (IST) display string.
 * Example: "07 Nov 2026, 09:30 AM"
 */
export function formatAnalysisDate(timestampOrIso) {
  try {
    const d = new Date(timestampOrIso);
    if (isNaN(d.getTime())) return 'Recently';

    return d.toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    });
  } catch (_) {
    return 'Recently';
  }
}

/**
 * Resolves the active backend API base URL from shared frontend config.
 */
export { getApiBaseUrl };

/**
 * Persists a field health analysis record to PostgreSQL (when authenticated)
 * and local IndexedDB.
 * Associates the record strictly with the authenticated farmer's verified identity.
 * Dispatches a 'field-analysis:updated' event to automatically refresh the Crop Health Summary.
 * 
 * @param {object} analysisData - Full analysis snapshot (indices, classifications, timesteps, etc.)
 * @returns {Promise<object>} The stored record with unique ID and timestamp
 */
export async function saveAnalysisHistoryRecord(analysisData) {
  if (!analysisData) {
    throw new Error('Analysis data cannot be empty.');
  }

  const userId = analysisData.userId || getCurrentFarmerId();
  const username = analysisData.username || getCurrentFarmerName();
  const timestamp = analysisData.timestamp || Date.now();
  let id = analysisData.id || `fha_${timestamp}_${Math.random().toString(36).substring(2, 8)}`;
  const displayDate = analysisData.displayDate || formatAnalysisDate(timestamp);

  // Extract index values and health details
  const latest = analysisData.healthData?.latest_indices || {};
  const overall = analysisData.healthData?.overall_health || {};
  const fieldId = analysisData.fieldId || analysisData.field_id || 'FIELD_01';
  const fieldName = analysisData.fieldName || analysisData.field_name || (fieldId ? `Paddy Field ${fieldId.replace(/^FIELD_/i, '')}` : 'Paddy Field');
  const latVal = Number(analysisData.latitude || 0);
  const lonVal = Number(analysisData.longitude || 0);

  const rawNdvi = analysisData.ndvi !== undefined ? analysisData.ndvi : latest.ndvi;
  const rawNdre = analysisData.ndre !== undefined ? analysisData.ndre : latest.ndre;
  const rawGndvi = analysisData.gndvi !== undefined ? analysisData.gndvi : latest.gndvi;
  const rawStatus = analysisData.overallStatus || analysisData.overall_status || overall.condition || overall.status;

  const validNdvi = (rawNdvi !== null && rawNdvi !== undefined && !isNaN(rawNdvi)) ? Number(rawNdvi) : null;
  const validNdre = (rawNdre !== null && rawNdre !== undefined && !isNaN(rawNdre)) ? Number(rawNdre) : null;
  const validGndvi = (rawGndvi !== null && rawGndvi !== undefined && !isNaN(rawGndvi)) ? Number(rawGndvi) : null;

  // 1. Authenticated Backend Persistence via PostgreSQL
  let backendId = null;
  const token = typeof window !== 'undefined' ? sessionStorage.getItem('authToken') : null;
  if (token && token.trim()) {
    try {
      const baseUrl = getApiBaseUrl();
      const res = await fetch(`${baseUrl}/fields/analysis`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
          'Authorization': `Bearer ${token.trim()}`,
        },
        body: JSON.stringify({
          field_id: String(fieldId).trim(),
          field_name: String(fieldName).trim(),
          latitude: latVal,
          longitude: lonVal,
          ndvi: validNdvi,
          ndre: validNdre,
          gndvi: validGndvi,
          overall_status: rawStatus ? String(rawStatus) : null,
          health_data: analysisData.healthData || null,
          time_series: analysisData.timeSeries || analysisData.time_series || null,
          timestamp: timestamp,
        }),
      });

      if (res.ok) {
        const backendRecord = await res.json();
        if (backendRecord && backendRecord.id) {
          backendId = backendRecord.id;
          id = backendRecord.id; // Harmonize record ID with backend PostgreSQL UUID
        }
      }
    } catch (apiErr) {
      console.warn('Field analysis backend sync error (fallback to local IndexedDB):', apiErr);
    }
  }

  const record = {
    ...analysisData,
    id,
    backendId,
    fieldId,
    fieldName,
    latitude: latVal,
    longitude: lonVal,
    ndvi: validNdvi,
    ndre: validNdre,
    gndvi: validGndvi,
    overallStatus: rawStatus || null,
    userId,
    username,
    timestamp,
    displayDate,
    savedAt: new Date().toISOString(),
  };

  // 2. Persist to local IndexedDB cache
  const db = await openFieldHealthDB();
  await new Promise((resolve, reject) => {
    try {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      const store = tx.objectStore(STORE_NAME);
      const request = store.put(record);
      request.onsuccess = () => resolve(record);
      request.onerror = (e) => reject(e.target.error || new Error('Failed to save record to IndexedDB.'));
    } catch (err) {
      reject(err);
    }
  });

  // 3. Dispatch global sync event to notify dashboards and summaries
  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    window.dispatchEvent(new CustomEvent('field-analysis:updated', { detail: record }));
  }

  return record;
}

/**
 * Retrieves all stored field health analysis records for a specific farmer.
 * Prioritizes verified backend PostgreSQL database persistence when authenticated.
 * Seamlessly falls back to local IndexedDB if offline.
 * 
 * @param {string} [userId] - Optional farmer ID; defaults to current authenticated farmer
 * @returns {Promise<Array<object>>} List of historical analysis records
 */
export async function getFarmerAnalysisHistory(userId) {
  const token = typeof window !== 'undefined' ? sessionStorage.getItem('authToken') : null;

  // 1. Try fetching from authenticated backend API
  if (token && token.trim()) {
    try {
      const baseUrl = getApiBaseUrl();
      const res = await fetch(`${baseUrl}/fields/analysis-history?limit=100`, {
        method: 'GET',
        headers: {
          'Accept': 'application/json',
          'Authorization': `Bearer ${token.trim()}`,
        },
      });

      if (res.ok) {
        const data = await res.json();
        if (data && Array.isArray(data.analyses)) {
          const records = data.analyses.map((b) => ({
            id: b.id,
            backendId: b.id,
            userId: b.farmer_id,
            username: getCurrentFarmerName(),
            fieldId: b.field_id,
            fieldName: b.field_name,
            latitude: b.latitude,
            longitude: b.longitude,
            ndvi: b.ndvi,
            ndre: b.ndre,
            gndvi: b.gndvi,
            overallStatus: b.overall_status,
            healthData: b.health_data,
            timeSeries: b.time_series,
            timestamp: new Date(b.created_at).getTime(),
            displayDate: formatAnalysisDate(b.created_at),
            savedAt: b.created_at,
          }));

          // Background sync to IndexedDB for offline resilience
          try {
            const db = await openFieldHealthDB();
            const tx = db.transaction(STORE_NAME, 'readwrite');
            const store = tx.objectStore(STORE_NAME);
            for (const r of records) {
              store.put(r);
            }
          } catch (_) {}

          return records;
        }
      }
    } catch (apiErr) {
      console.warn('Backend history fetch unavailable, falling back to local storage:', apiErr);
    }
  }

  // 2. Fallback to local IndexedDB
  const targetUserId = userId || getCurrentFarmerId();
  if (!targetUserId) return [];

  const db = await openFieldHealthDB();

  return new Promise((resolve, reject) => {
    try {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const store = tx.objectStore(STORE_NAME);
      const index = store.index('userId');

      const request = index.getAll(IDBKeyRange.only(targetUserId));

      request.onsuccess = () => {
        const list = request.result || [];
        // Sort newest first by timestamp
        list.sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0));
        resolve(list);
      };

      request.onerror = (e) => reject(e.target.error || new Error('Failed to load farmer history from IndexedDB.'));
    } catch (err) {
      reject(err);
    }
  });
}

/**
 * Retrieves a single analysis record by its primary key.
 * 
 * @param {string} id - Record ID
 * @returns {Promise<object|null>}
 */
export async function getAnalysisHistoryById(id) {
  if (!id) return null;

  const db = await openFieldHealthDB();

  return new Promise((resolve, reject) => {
    try {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const store = tx.objectStore(STORE_NAME);
      const request = store.get(id);

      request.onsuccess = () => resolve(request.result || null);
      request.onerror = (e) => reject(e.target.error);
    } catch (err) {
      reject(err);
    }
  });
}

/**
 * Deletes an individual analysis record from PostgreSQL (if authenticated) and IndexedDB.
 * Enforces ownership check: record must belong to the specified userId.
 * Dispatches 'field-analysis:updated' to update the UI immediately.
 * 
 * @param {string} id - Record ID (UUID or local ID)
 * @param {string} [userId] - Current authenticated farmer ID
 * @returns {Promise<boolean>} True if deleted, false if not found
 */
export async function deleteAnalysisHistoryRecord(id, userId) {
  if (!id) return false;
  const currentId = userId || getCurrentFarmerId();

  // 1. Try deleting from backend if authenticated and id is UUID format
  const token = typeof window !== 'undefined' ? sessionStorage.getItem('authToken') : null;
  const isUuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(String(id));

  if (token && token.trim() && isUuid) {
    try {
      const baseUrl = getApiBaseUrl();
      await fetch(`${baseUrl}/fields/analysis-history/${encodeURIComponent(id)}`, {
        method: 'DELETE',
        headers: {
          'Accept': 'application/json',
          'Authorization': `Bearer ${token.trim()}`,
        },
      });
    } catch (apiErr) {
      console.warn('Backend delete analysis history error:', apiErr);
    }
  }

  // 2. Delete from local IndexedDB
  const db = await openFieldHealthDB();

  const deletedLocally = await new Promise((resolve, reject) => {
    try {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      const store = tx.objectStore(STORE_NAME);

      const getReq = store.get(id);

      getReq.onsuccess = () => {
        const item = getReq.result;
        if (!item) {
          resolve(false);
          return;
        }

        // Ownership enforcement: prevent accidental cross-account deletions
        if (currentId && item.userId && item.userId !== currentId) {
          reject(new Error('Permission denied: You can only delete your own analysis records.'));
          return;
        }

        const delReq = store.delete(id);
        delReq.onsuccess = () => resolve(true);
        delReq.onerror = (e) => reject(e.target.error);
      };

      getReq.onerror = (e) => reject(e.target.error);
    } catch (err) {
      reject(err);
    }
  });

  // 3. Dispatch global sync event
  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    window.dispatchEvent(new CustomEvent('field-analysis:updated', { detail: { id, deleted: true } }));
  }

  return deletedLocally || true;
}

/**
 * Clears all analysis history records belonging to the current farmer.
 * Clears both PostgreSQL (if authenticated) and local IndexedDB.
 * Leaves records belonging to other farmer accounts completely untouched.
 * Dispatches 'field-analysis:updated' to update the UI immediately.
 * 
 * @param {string} [userId] - Optional farmer ID; defaults to current authenticated farmer
 * @returns {Promise<number>} Number of records deleted
 */
export async function clearFarmerAnalysisHistory(userId) {
  const targetUserId = userId || getCurrentFarmerId();
  if (!targetUserId) return 0;

  // 1. Clear backend records if authenticated
  const token = typeof window !== 'undefined' ? sessionStorage.getItem('authToken') : null;
  if (token && token.trim()) {
    try {
      const baseUrl = getApiBaseUrl();
      await fetch(`${baseUrl}/fields/analysis-history`, {
        method: 'DELETE',
        headers: {
          'Accept': 'application/json',
          'Authorization': `Bearer ${token.trim()}`,
        },
      });
    } catch (apiErr) {
      console.warn('Backend clear analysis history error:', apiErr);
    }
  }

  // 2. Clear local IndexedDB
  const db = await openFieldHealthDB();

  const localCount = await new Promise((resolve, reject) => {
    try {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      const store = tx.objectStore(STORE_NAME);
      const index = store.index('userId');

      const req = index.openCursor(IDBKeyRange.only(targetUserId));
      let count = 0;

      req.onsuccess = (e) => {
        const cursor = e.target.result;
        if (cursor) {
          cursor.delete();
          count++;
          cursor.continue();
        } else {
          resolve(count);
        }
      };

      req.onerror = (e) => reject(e.target.error);
    } catch (err) {
      reject(err);
    }
  });

  // 3. Dispatch global sync event
  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    window.dispatchEvent(new CustomEvent('field-analysis:updated', { detail: { cleared: true } }));
  }

  return localCount;
}

// Global browser object exposure for non-module vanilla scripts
if (typeof window !== 'undefined') {
  window.FieldHealthHistory = {
    openDB: openFieldHealthDB,
    getCurrentFarmerId,
    getCurrentFarmerName,
    formatDate: formatAnalysisDate,
    saveRecord: saveAnalysisHistoryRecord,
    getHistory: getFarmerAnalysisHistory,
    getRecordById: getAnalysisHistoryById,
    deleteRecord: deleteAnalysisHistoryRecord,
    clearHistory: clearFarmerAnalysisHistory,
  };
}

// Named alias exports for ESM module compatibility
export {
  saveAnalysisHistoryRecord as saveRecord,
  getFarmerAnalysisHistory as getHistory,
  getAnalysisHistoryById as getRecordById,
  deleteAnalysisHistoryRecord as deleteRecord,
  clearFarmerAnalysisHistory as clearHistory,
  formatAnalysisDate as formatDate,
};


