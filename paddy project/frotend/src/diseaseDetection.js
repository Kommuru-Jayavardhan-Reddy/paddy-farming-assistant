/**
 * Paddy Disease Detection & AI Advisory Controller
 * Powers the redesigned #page-detection workspace and integrated Ollama + RAG chat.
 * Connects to live FastAPI endpoints:
 *   - POST /predict
 *   - POST /advisory
 *   - POST /questions
 *   - POST /reports/generate/{prediction_id}
 */

import { getApiBaseUrl } from './api/env.js';
import { translateAdvisory } from './api/client';

(function () {
  'use strict';

  const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB
  const ALLOWED_EXTENSIONS = new Set(['jpg', 'jpeg', 'png']);
  const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/jpg', 'image/png']);
  const CHAT_TIMEOUT_MS = 75000;
  const TRANSLATION_TIMEOUT_MS = 30000;
  const DEFAULT_DISCLAIMER = 'This is guidance, not a substitute for expert advice.';
  const FERTILIZER_FALLBACK_TEXT =
    "I don't have verified fertilizer information for this disease. Please consult your local agriculture officer.";
  const TRANSLATION_LANGUAGES = {
    en: { label: 'English', nativeLabel: 'English', buttonText: 'See Translation' },
    te: { label: 'Telugu', nativeLabel: 'తెలుగు', buttonText: 'Translated: తెలుగు' },
    ta: { label: 'Tamil', nativeLabel: 'தமிழ்', buttonText: 'Translated: தமிழ்' },
    hi: { label: 'Hindi', nativeLabel: 'हिन्दी', buttonText: 'Translated: हिन्दी' },
  };

  // Runtime state (cleared cleanly on new upload / detect another leaf)
  let selectedFile = null;
  let previewObjectUrl = null;
  let analyzedObjectUrl = null;
  let isAnalyzing = false;
  let isSavingReport = false;
  let isAskingQuestion = false;
  let activePrediction = null;
  let activeAdvisory = null;
  let savedReportId = null;
  let chatSessionId = createSessionId();
  let chatMessageSeq = 0;
  let chatMessageStates = {};
  let chatTranslationCache = {};

  // On-demand multilingual translation state (scoped strictly per prediction)
  let currentLanguage = 'en';
  let isTranslating = false;
  let isTranslationMenuOpen = false;
  let translationCache = {};
  let originalAdvisorySnapshot = null;
  let translationGenerationId = 0;
  let translationAbortController = null;

  // Cached DOM references (resolved in init)
  let els = {};

  function createSessionId() {
    if (typeof window.crypto !== 'undefined' && typeof window.crypto.randomUUID === 'function') {
      return `det_${window.crypto.randomUUID()}`;
    }
    return `det_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
  }

  function getApiBase() {
    return getApiBaseUrl();
  }

  function getApiUrl(path) {
    const base = getApiBase();
    if (!path) return `${base}/predict`;
    const cleanPath = String(path).startsWith('/') ? path : `/${path}`;
    return `${base}${cleanPath}`;
  }

  function getAuthToken() {
    try {
      return (
        window.sessionStorage.getItem('authToken') ||
        window.localStorage.getItem('authToken') ||
        ''
      );
    } catch {
      return '';
    }
  }

  function getAuthHeaders(includeJson = false) {
    const headers = {};
    if (includeJson) {
      headers['Content-Type'] = 'application/json';
    }
    const token = getAuthToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    return headers;
  }

  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatFileSize(bytes) {
    if (!Number.isFinite(bytes) || bytes < 0) return '0 KB';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function formatTime(date = new Date()) {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  function toConfidencePercent(rawConfidence) {
    const num = Number(rawConfidence);
    if (!Number.isFinite(num) || num < 0) return 0;
    return num <= 1 ? num * 100 : num;
  }

  function toNormalizedConfidence(rawConfidence) {
    const num = Number(rawConfidence);
    if (!Number.isFinite(num) || num < 0) return 0;
    const norm = num > 1 ? num / 100 : num;
    return Math.min(1, Math.max(0, Number(norm.toFixed(4))));
  }

  function validateSelectedFile(file) {
    if (!file) {
      return { valid: false, message: 'Please select a paddy leaf image to analyze.' };
    }

    const name = String(file.name || '');
    const ext = name.includes('.') ? name.split('.').pop().toLowerCase() : '';
    const mime = String(file.type || '').toLowerCase();

    if (!ALLOWED_EXTENSIONS.has(ext) && (!mime || !ALLOWED_MIME_TYPES.has(mime))) {
      return {
        valid: false,
        message: 'Unsupported file format. Please upload a JPG, JPEG, or PNG image.',
      };
    }

    if (ext && !ALLOWED_EXTENSIONS.has(ext)) {
      return {
        valid: false,
        message: 'Unsupported file extension. Only JPG, JPEG, and PNG images are allowed.',
      };
    }

    if (mime && !ALLOWED_MIME_TYPES.has(mime)) {
      return {
        valid: false,
        message: 'Invalid image type detected. Please upload a genuine JPG, JPEG, or PNG photo.',
      };
    }

    if (file.size === 0) {
      return {
        valid: false,
        message: 'The selected image file is empty. Please choose another photo.',
      };
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
      return {
        valid: false,
        message: `Image size (${formatFileSize(file.size)}) exceeds the 5 MB limit. Please upload a smaller image.`,
      };
    }

    return { valid: true, ext: ext.toUpperCase() || 'IMG' };
  }

  function sanitizeDisplayError(err, fallback) {
    const raw = err && err.message ? String(err.message) : '';
    if (!raw) return fallback;
    const lowered = raw.toLowerCase();
    if (
      lowered.includes('traceback') ||
      lowered.includes('syntaxerror') ||
      lowered.includes('sqlalchemy') ||
      lowered.includes('exception') ||
      raw.length > 260
    ) {
      return fallback;
    }
    return raw;
  }

  function toggleHidden(el, shouldHide) {
    if (!el) return;
    el.style.display = '';
    const isFlexContainer =
      el.classList.contains('flex-col') ||
      el.classList.contains('flex-wrap') ||
      el.classList.contains('items-center');
    if (shouldHide) {
      el.classList.add('hidden');
      if (isFlexContainer) el.classList.remove('flex');
    } else {
      el.classList.remove('hidden');
      if (isFlexContainer) el.classList.add('flex');
    }
  }

  function showWorkspaceView(viewName) {
    toggleHidden(els.viewEmpty, viewName !== 'empty');
    toggleHidden(els.viewLoading, viewName !== 'loading');
    toggleHidden(els.viewError, viewName !== 'error');
    toggleHidden(els.viewResult, viewName !== 'result');
    const showTranslationTrigger = viewName === 'result' && Boolean(activePrediction);
    toggleHidden(els.translationControlContainer, !showTranslationTrigger);
    if (!showTranslationTrigger) {
      setTranslationMenuOpen(false);
    }
  }

  function showUploadInlineError(message) {
    if (!els.uploadInlineError || !els.uploadInlineErrorText) return;
    if (!message) {
      toggleHidden(els.uploadInlineError, true);
      els.uploadInlineErrorText.textContent = '';
      return;
    }
    els.uploadInlineErrorText.textContent = message;
    toggleHidden(els.uploadInlineError, false);
  }

  function setAnalyzeButtonState() {
    if (!els.btnAnalyze) return;
    const disabled = !selectedFile || isAnalyzing;
    els.btnAnalyze.disabled = disabled;
    if (isAnalyzing) {
      toggleHidden(els.analyzeIcon, true);
      toggleHidden(els.analyzeSpinner, false);
      if (els.analyzeBtnText) els.analyzeBtnText.textContent = 'Analyzing Leaf...';
    } else {
      toggleHidden(els.analyzeIcon, false);
      toggleHidden(els.analyzeSpinner, true);
      if (els.analyzeBtnText) els.analyzeBtnText.textContent = 'Analyze Image';
    }
  }

  function revokeUrl(url) {
    if (url && typeof url === 'string' && url.startsWith('blob:')) {
      try {
        URL.revokeObjectURL(url);
      } catch {
        // Ignore cleanup errors
      }
    }
  }

  function clearSelectedPreview(keepAnalyzed = false) {
    if (previewObjectUrl && (!keepAnalyzed || previewObjectUrl !== analyzedObjectUrl)) {
      revokeUrl(previewObjectUrl);
    }
    previewObjectUrl = null;
    selectedFile = null;
    if (els.fileInput) {
      els.fileInput.value = '';
    }
    if (els.previewImage) {
      els.previewImage.src = '';
    }
    if (els.selectedFileSize) {
      els.selectedFileSize.textContent = '';
      toggleHidden(els.selectedFileSize, true);
    }
    if (els.selectedFileName) els.selectedFileName.textContent = '';
    if (els.selectedFileMeta) els.selectedFileMeta.textContent = '';
    toggleHidden(els.selectedPreviewContainer, true);
    toggleHidden(els.selectedImageEmpty, false);
    setAnalyzeButtonState();
  }

  function updateChatContextBar() {
    if (activePrediction && activePrediction.disease) {
      const displayDisease =
        (activeAdvisory && activeAdvisory.disease_name) || activePrediction.disease;
      const pct = toConfidencePercent(activePrediction.confidence).toFixed(1);
      if (els.chatContextText) {
        els.chatContextText.textContent = `Linked diagnosis: ${displayDisease} (${pct}%)`;
      }
      if (els.chatSessionBadge) {
        els.chatSessionBadge.textContent = `Context: ${displayDisease}`;
        toggleHidden(els.chatSessionBadge, false);
      }
      toggleHidden(els.chatSuggestions, false);
    } else {
      if (els.chatContextText) {
        els.chatContextText.textContent =
          'Upload and analyze a leaf to link a diagnosis, or ask general paddy farming questions.';
      }
      if (els.chatSessionBadge) {
        els.chatSessionBadge.textContent = '';
        toggleHidden(els.chatSessionBadge, true);
      }
      toggleHidden(els.chatSuggestions, false);
    }
  }

  function showChatError(message) {
    if (!els.chatErrorBanner || !els.chatErrorText) return;
    if (!message) {
      toggleHidden(els.chatErrorBanner, true);
      els.chatErrorText.textContent = '';
      return;
    }
    els.chatErrorText.textContent = message;
    toggleHidden(els.chatErrorBanner, false);
  }

  function setChatSendingState(sending) {
    isAskingQuestion = sending;
    if (els.btnChatSend) {
      els.btnChatSend.disabled = sending;
    }
    toggleHidden(els.chatLoadingIndicator, !sending);
    if (sending && els.chatMessages) {
      els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
    }
  }

  function abortPendingChatTranslations() {
    Object.values(chatMessageStates).forEach((msgState) => {
      if (msgState && msgState.abortController) {
        try {
          msgState.abortController.abort();
        } catch {
          // Ignore abort errors
        }
      }
    });
    chatMessageStates = {};
    chatTranslationCache = {};
  }

  function resetChatSession() {
    chatSessionId = createSessionId();
    abortPendingChatTranslations();
    showChatError('');
    setChatSendingState(false);

    if (els.chatMessages) {
      const bubbles = els.chatMessages.querySelectorAll('[data-chat-message="true"]');
      bubbles.forEach((node) => node.remove());
    }
    toggleHidden(els.chatEmptyPrompt, false);
    updateChatContextBar();
  }

  function resetSaveReportState() {
    isSavingReport = false;
    savedReportId = null;
    if (els.btnSaveReport) {
      els.btnSaveReport.disabled = false;
    }
    if (els.saveReportBtnText) {
      els.saveReportBtnText.textContent = 'Save to Reports';
    }
    toggleHidden(els.btnViewSavedReport, true);
    toggleHidden(els.saveReportFeedback, true);
    if (els.saveReportFeedbackText) {
      els.saveReportFeedbackText.textContent = '';
    }
  }

  function abortPendingTranslation() {
    translationGenerationId += 1;
    if (translationAbortController) {
      try {
        translationAbortController.abort();
      } catch {
        // Ignore abort errors
      }
      translationAbortController = null;
    }
    isTranslating = false;
    setTranslationLoadingUi(false);
  }

  function setTranslationMenuOpen(open) {
    isTranslationMenuOpen = Boolean(open) && !isTranslating;
    if (els.translationLanguageMenu) {
      toggleHidden(els.translationLanguageMenu, !isTranslationMenuOpen);
    }
    if (els.btnSeeTranslation) {
      els.btnSeeTranslation.setAttribute('aria-expanded', isTranslationMenuOpen ? 'true' : 'false');
    }
  }

  function showTranslationErrorBanner(message) {
    if (!els.translationErrorBanner || !els.translationErrorText) return;
    if (!message) {
      toggleHidden(els.translationErrorBanner, true);
      els.translationErrorText.textContent = '';
      return;
    }
    els.translationErrorText.textContent = message;
    toggleHidden(els.translationErrorBanner, false);
  }

  function setTranslationLoadingUi(loading, langCode = null) {
    if (els.btnSeeTranslation) {
      els.btnSeeTranslation.disabled = Boolean(loading);
    }
    if (els.translationBtnIcon) {
      toggleHidden(els.translationBtnIcon, Boolean(loading));
    }
    if (els.translationBtnSpinner) {
      toggleHidden(els.translationBtnSpinner, !loading);
    }
    if (els.translationBtnLabel) {
      if (loading) {
        els.translationBtnLabel.textContent = 'Translating...';
      } else {
        const meta = TRANSLATION_LANGUAGES[currentLanguage] || TRANSLATION_LANGUAGES.en;
        els.translationBtnLabel.textContent = meta.buttonText;
      }
    }
    if (els.translationLoadingBanner) {
      if (loading && langCode && TRANSLATION_LANGUAGES[langCode]) {
        const meta = TRANSLATION_LANGUAGES[langCode];
        if (els.translationLoadingText) {
          els.translationLoadingText.textContent = `Translating advisory to ${meta.label} (${meta.nativeLabel})...`;
        }
        toggleHidden(els.translationLoadingBanner, false);
      } else {
        toggleHidden(els.translationLoadingBanner, true);
      }
    }
    if (els.advisoryCardsGrid) {
      if (loading) {
        els.advisoryCardsGrid.classList.add('opacity-65');
      } else {
        els.advisoryCardsGrid.classList.remove('opacity-65');
      }
    }
    if (els.translationLanguageMenu) {
      els.translationLanguageMenu.querySelectorAll('.translation-lang-option').forEach((opt) => {
        opt.disabled = Boolean(loading);
      });
    }
  }

  function updateTranslationTriggerAndMenuState() {
    const isTranslated = currentLanguage !== 'en';
    const meta = TRANSLATION_LANGUAGES[currentLanguage] || TRANSLATION_LANGUAGES.en;

    if (els.translationBtnLabel && !isTranslating) {
      els.translationBtnLabel.textContent = meta.buttonText;
    }

    if (els.btnSeeTranslation) {
      if (isTranslated) {
        els.btnSeeTranslation.classList.add('border-emerald-400', 'bg-emerald-50', 'text-[#166534]');
        els.btnSeeTranslation.classList.remove('border-emerald-200', 'bg-[#f4fbf6]', 'text-[#15803d]');
      } else {
        els.btnSeeTranslation.classList.remove('border-emerald-400', 'bg-emerald-50', 'text-[#166534]');
        els.btnSeeTranslation.classList.add('border-emerald-200', 'bg-[#f4fbf6]', 'text-[#15803d]');
      }
    }

    if (els.translationLanguageMenu) {
      els.translationLanguageMenu.querySelectorAll('.translation-lang-option').forEach((opt) => {
        const optLang = opt.dataset.lang;
        const selected = optLang === currentLanguage;
        opt.setAttribute('aria-checked', selected ? 'true' : 'false');
        const checkEl = opt.querySelector('.translation-check');
        if (checkEl) {
          toggleHidden(checkEl, !selected);
        }
        if (selected) {
          opt.classList.add('bg-emerald-50/80', 'font-semibold', 'text-[#15803d]');
          opt.classList.remove('font-medium', 'text-slate-700');
        } else {
          opt.classList.remove('bg-emerald-50/80', 'font-semibold', 'text-[#15803d]');
          opt.classList.add('font-medium', 'text-slate-700');
        }
      });
    }
  }

  function renderFertilizerItems(items) {
    if (!els.resultFertilizerContainer) return;
    if (!Array.isArray(items) || items.length === 0) {
      els.resultFertilizerContainer.innerHTML = `<p class="text-sm text-slate-700 leading-relaxed break-words">${escapeHtml(
        FERTILIZER_FALLBACK_TEXT
      )}</p>`;
      return;
    }
    if (items.length === 1) {
      els.resultFertilizerContainer.innerHTML = `<p class="text-sm text-slate-700 leading-relaxed break-words">${escapeHtml(
        items[0]
      )}</p>`;
      return;
    }
    els.resultFertilizerContainer.innerHTML = `
      <ul class="space-y-1.5 text-sm text-slate-700 leading-relaxed">
        ${items
          .map(
            (line) =>
              `<li class="flex items-start gap-2"><span class="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-600"></span><span class="min-w-0 break-words">${escapeHtml(
                line
              )}</span></li>`
          )
          .join('')}
      </ul>
    `;
  }

  function applyTranslationSnapshot(langCode, snapshot) {
    if (!snapshot) return;
    currentLanguage = TRANSLATION_LANGUAGES[langCode] ? langCode : 'en';

    if (els.resultDiseaseName && snapshot.disease_name) {
      els.resultDiseaseName.textContent = snapshot.disease_name;
    }
    if (els.resultDiseaseOriginalName) {
      const origName = originalAdvisorySnapshot && originalAdvisorySnapshot.disease_name;
      if (currentLanguage !== 'en' && origName && origName !== snapshot.disease_name) {
        els.resultDiseaseOriginalName.textContent = `Original: ${origName}`;
        toggleHidden(els.resultDiseaseOriginalName, false);
      } else {
        els.resultDiseaseOriginalName.textContent = '';
        toggleHidden(els.resultDiseaseOriginalName, true);
      }
    }

    if (els.resultStatusLabel && snapshot.status_label) {
      els.resultStatusLabel.textContent = snapshot.status_label;
    }

    if (els.headingDiseaseInfo) {
      els.headingDiseaseInfo.textContent =
        (snapshot.headings && snapshot.headings.disease_info) || 'Disease Information';
    }
    if (els.headingFertilizerRec) {
      els.headingFertilizerRec.textContent =
        (snapshot.headings && snapshot.headings.fertilizer_recommendation) ||
        'Fertilizer Recommendation';
    }

    if (els.resultCausalOrganism) {
      if (snapshot.causal_organism) {
        const prefix =
          (snapshot.headings && snapshot.headings.causal_organism_prefix) || 'Causal Organism';
        els.resultCausalOrganism.textContent = `${prefix}: ${snapshot.causal_organism}`;
        toggleHidden(els.resultCausalOrganism, false);
      } else {
        els.resultCausalOrganism.textContent = '';
        toggleHidden(els.resultCausalOrganism, true);
      }
    }

    if (els.resultSymptoms && snapshot.summary) {
      els.resultSymptoms.textContent = snapshot.summary;
    }

    if (els.resultLowConfidenceText && snapshot.warning) {
      els.resultLowConfidenceText.textContent = snapshot.warning;
    }

    renderFertilizerItems(snapshot.fertilizer_items);
    updateTranslationTriggerAndMenuState();
  }

  function resetTranslationState(clearCache = true) {
    abortPendingTranslation();
    setTranslationMenuOpen(false);
    showTranslationErrorBanner('');
    currentLanguage = 'en';
    if (clearCache) {
      translationCache = {};
      originalAdvisorySnapshot = null;
    } else if (originalAdvisorySnapshot) {
      applyTranslationSnapshot('en', originalAdvisorySnapshot);
    }
    updateTranslationTriggerAndMenuState();
  }

  async function selectTranslationLanguage(targetLang) {
    const cleanLang = String(targetLang || '').trim().toLowerCase();
    if (!TRANSLATION_LANGUAGES[cleanLang]) return;

    if (isTranslating) {
      return;
    }

    setTranslationMenuOpen(false);
    showTranslationErrorBanner('');

    if (!originalAdvisorySnapshot) return;

    if (cleanLang === currentLanguage) {
      return;
    }

    // Immediate local restoration for English without any API call
    if (cleanLang === 'en') {
      applyTranslationSnapshot('en', originalAdvisorySnapshot);
      return;
    }

    // Immediate cache hit for already-translated languages
    if (translationCache[cleanLang]) {
      applyTranslationSnapshot(cleanLang, translationCache[cleanLang]);
      return;
    }

    const reqGenerationId = translationGenerationId;
    const controller = new AbortController();
    translationAbortController = controller;
    isTranslating = true;
    setTranslationLoadingUi(true, cleanLang);

    try {
      const reqPayload = {
        target_language: cleanLang,
        prediction_id: activePrediction && activePrediction.prediction_id ? String(activePrediction.prediction_id) : null,
        disease_name: originalAdvisorySnapshot.disease_name,
        status_label: originalAdvisorySnapshot.status_label,
        causal_organism: originalAdvisorySnapshot.causal_organism,
        summary: originalAdvisorySnapshot.summary,
        warning: originalAdvisorySnapshot.warning,
        fertilizer_items: Array.isArray(originalAdvisorySnapshot.fertilizer_items)
          ? originalAdvisorySnapshot.fertilizer_items
          : [],
        headings: originalAdvisorySnapshot.headings || {},
      };

      const data = await translateAdvisory(
        reqPayload,
        getApiBase(),
        TRANSLATION_TIMEOUT_MS,
        controller.signal
      );

      if (reqGenerationId !== translationGenerationId) {
        return;
      }

      const translatedSnapshot = {
        disease_name: data.disease_name || originalAdvisorySnapshot.disease_name,
        status_label: data.status_label || originalAdvisorySnapshot.status_label,
        causal_organism: data.causal_organism || originalAdvisorySnapshot.causal_organism,
        summary: data.summary || originalAdvisorySnapshot.summary,
        warning: data.warning || originalAdvisorySnapshot.warning,
        fertilizer_items:
          Array.isArray(data.fertilizer_items) && data.fertilizer_items.length > 0
            ? data.fertilizer_items
            : originalAdvisorySnapshot.fertilizer_items,
        headings: {
          ...(originalAdvisorySnapshot.headings || {}),
          ...(data.headings || {}),
        },
      };

      translationCache[cleanLang] = translatedSnapshot;
      applyTranslationSnapshot(cleanLang, translatedSnapshot);
    } catch (err) {
      if (reqGenerationId !== translationGenerationId || (err && err.name === 'AbortError')) {
        return;
      }
      // Graceful fallback: keep/restore exact original English text and show clean non-intrusive error
      applyTranslationSnapshot('en', originalAdvisorySnapshot);
      showTranslationErrorBanner('Translation unavailable right now. Showing original English.');
    } finally {
      if (translationAbortController === controller) {
        translationAbortController = null;
      }
      if (reqGenerationId === translationGenerationId) {
        isTranslating = false;
        setTranslationLoadingUi(false);
        updateTranslationTriggerAndMenuState();
      }
    }
  }

  function resetDetectionWorkspace() {
    if (isAnalyzing) return;

    resetTranslationState(true);
    showUploadInlineError('');
    clearSelectedPreview(false);
    if (analyzedObjectUrl) {
      revokeUrl(analyzedObjectUrl);
      analyzedObjectUrl = null;
    }
    if (els.resultLeafThumb) els.resultLeafThumb.src = '';
    if (els.resultImageCompat) els.resultImageCompat.src = '';

    activePrediction = null;
    activeAdvisory = null;
    if (els.summaryDiseaseName) els.summaryDiseaseName.textContent = '';
    if (els.summaryConfidence) els.summaryConfidence.textContent = '';
    if (els.resultPredictionId) els.resultPredictionId.textContent = '';

    resetSaveReportState();
    const resetSaveLangSelect = () => {
      if (els.smsLanguageContainer) {
        els.smsLanguageContainer.classList.add('hidden');
      }
    };
    const checkboxSmsConsent = document.getElementById('checkbox-sms-consent');
    if (checkboxSmsConsent) checkboxSmsConsent.checked = false;
    resetSaveLangSelect();
    resetChatSession();
    showWorkspaceView('empty');
  }

  function handleSelectedFile(file) {
    if (isAnalyzing) return;
    showUploadInlineError('');

    const validation = validateSelectedFile(file);
    if (!validation.valid) {
      showUploadInlineError(validation.message);
      clearSelectedPreview(Boolean(activePrediction));
      if (!activePrediction) {
        showWorkspaceError('Invalid Leaf Image', validation.message, [
          'Use JPG, JPEG, or PNG image files only.',
          'Ensure the file size is 5 MB or smaller.',
          'Take a clear, well-lit close-up photo of a single paddy leaf.',
        ]);
      }
      return;
    }

    if (previewObjectUrl && previewObjectUrl !== analyzedObjectUrl) {
      revokeUrl(previewObjectUrl);
    }

    selectedFile = file;
    previewObjectUrl = URL.createObjectURL(file);

    if (els.previewImage) {
      els.previewImage.src = previewObjectUrl;
    }
    if (els.selectedFileName) {
      els.selectedFileName.textContent = file.name || 'selected_leaf.jpg';
    }
    const sizeText = formatFileSize(file.size);
    if (els.selectedFileSize) {
      els.selectedFileSize.textContent = sizeText;
      toggleHidden(els.selectedFileSize, false);
    }
    if (els.selectedFileMeta) {
      els.selectedFileMeta.textContent = `${validation.ext} • ${sizeText}`;
    }

    toggleHidden(els.selectedImageEmpty, true);
    toggleHidden(els.selectedPreviewContainer, false);
    setAnalyzeButtonState();

    // Uploading a new leaf image resets any active translation back to English cleanly
    if (originalAdvisorySnapshot) {
      resetTranslationState(false);
    }

    // If user previously hit an error without an active diagnosis, return workspace to empty prompt
    if (!activePrediction && els.viewError && !els.viewError.classList.contains('hidden')) {
      showWorkspaceView('empty');
    }
  }

  function showWorkspaceError(title, message, tips = []) {
    if (els.errorViewTitle) {
      els.errorViewTitle.textContent = title || 'Unable to Analyze Image';
    }
    if (els.errorViewMessage) {
      els.errorViewMessage.textContent =
        message || 'Please upload a clear JPG, JPEG, or PNG photo of a paddy leaf.';
    }
    if (els.errorViewTips) {
      if (Array.isArray(tips) && tips.length > 0) {
        els.errorViewTips.innerHTML = tips
          .map((tip) => `<li class="flex items-start gap-1.5"><span>•</span><span>${escapeHtml(tip)}</span></li>`)
          .join('');
        toggleHidden(els.errorViewTips, false);
      } else {
        els.errorViewTips.innerHTML = '';
        toggleHidden(els.errorViewTips, true);
      }
    }
    showWorkspaceView('error');
  }

  function renderTop3Predictions(result, advisory) {
    if (!els.resultTop3Container) return;

    const rawTop3 =
      Array.isArray(result.top3) && result.top3.length > 0
        ? result.top3
        : Array.isArray(advisory && advisory.top_3_predictions)
        ? advisory.top_3_predictions
        : [];

    if (rawTop3.length === 0) {
      const diseaseLabel = result.disease || 'Unknown';
      const pct = toConfidencePercent(result.confidence);
      rawTop3.push({ disease: diseaseLabel, probability: pct });
    }

    const itemsHtml = rawTop3
      .slice(0, 3)
      .map((item, idx) => {
        const itemDisease = item.disease || item.class || item.name || 'Unknown';
        const rawProb = item.probability ?? item.confidence ?? item.score ?? 0;
        const pct = toConfidencePercent(rawProb);
        const clampedPct = Math.min(100, Math.max(0, pct));
        const isFirst = idx === 0;
        const barColorClass = isFirst ? 'bg-emerald-700' : 'bg-slate-400';
        const rankBgClass = isFirst
          ? 'bg-emerald-700 text-white'
          : 'bg-slate-200 text-slate-700';

        return `
          <div class="flex items-center gap-3 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${rankBgClass}">
              ${idx + 1}
            </span>
            <div class="min-w-0 flex-1 grid grid-cols-1 sm:grid-cols-[minmax(0,170px)_1fr] items-center gap-2 sm:gap-3">
              <span class="truncate text-sm font-semibold text-slate-800">${escapeHtml(itemDisease)}</span>
              <div class="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
                <div class="h-full rounded-full ${barColorClass} transition-all duration-500" style="width: ${clampedPct.toFixed(1)}%"></div>
              </div>
            </div>
            <span class="w-14 shrink-0 text-right text-sm font-bold text-slate-800 tabular-nums">${clampedPct.toFixed(1)}%</span>
          </div>
        `;
      })
      .join('');

    els.resultTop3Container.innerHTML = itemsHtml;
  }

  function renderDiseaseInformation(result, advisory, advisoryFailed) {
    if (els.resultCausalOrganism) {
      if (advisory && advisory.causal_organism) {
        els.resultCausalOrganism.textContent = `Causal Organism: ${advisory.causal_organism}`;
        toggleHidden(els.resultCausalOrganism, false);
      } else {
        els.resultCausalOrganism.textContent = '';
        toggleHidden(els.resultCausalOrganism, true);
      }
    }

    if (!els.resultSymptoms) return;

    if (advisory && advisory.summary && String(advisory.summary).trim()) {
      els.resultSymptoms.textContent = String(advisory.summary).trim();
    } else if (advisoryFailed) {
      els.resultSymptoms.textContent =
        'Verified disease summary is temporarily unavailable. Ask our AI assistant below for disease guidance.';
    } else if (result.is_healthy || String(result.disease || '').toLowerCase() === 'normal') {
      els.resultSymptoms.textContent =
        'Healthy rice leaf detected with no clear disease lesions. Continue routine field monitoring.';
    } else {
      els.resultSymptoms.textContent =
        'Verified disease summary was not returned for this class. Please consult your local agriculture officer.';
    }
  }

  function extractVerifiedFertilizerEntries(advisory) {
    if (!advisory) return { items: [], unavailable: true };

    const entries = [];
    const seen = new Set();

    const addItem = (text) => {
      const cleaned = String(text || '').trim();
      if (!cleaned) return;
      const lowered = cleaned.toLowerCase();
      if (
        lowered.includes("don't have verified fertilizer") ||
        lowered.includes('not available in verified') ||
        lowered.includes('no verified fertilizer')
      ) {
        return;
      }
      if (!seen.has(lowered)) {
        seen.add(lowered);
        entries.push(cleaned);
      }
    };

    const fm = advisory.fertilizer_management;
    if (fm && typeof fm === 'object') {
      if (fm.role_and_purpose) addItem(fm.role_and_purpose);
      if (Array.isArray(fm.recommended_practice)) {
        fm.recommended_practice.forEach(addItem);
      } else if (fm.recommended_practice) {
        addItem(fm.recommended_practice);
      }
    }

    if (Array.isArray(advisory.nutrients)) {
      advisory.nutrients.forEach(addItem);
    }

    return {
      items: entries,
      unavailable: entries.length === 0,
    };
  }

  function renderFertilizerRecommendation(advisory) {
    if (!els.resultFertilizerContainer) return [];

    const { items, unavailable } = extractVerifiedFertilizerEntries(advisory);
    if (unavailable) {
      renderFertilizerItems([]);
      return [FERTILIZER_FALLBACK_TEXT];
    }

    renderFertilizerItems(items);
    return items;
  }

  function renderDiagnosisResult(result, advisory, advisoryFailed) {
    const diseaseName =
      (advisory && advisory.disease_name) ||
      result.disease ||
      result.predicted_class ||
      'Unknown';
    const pct = toConfidencePercent(result.confidence);
    const pctText = `${pct.toFixed(1)}%`;
    const isHealthy = Boolean(
      result.is_healthy || String(diseaseName).trim().toLowerCase() === 'normal'
    );
    const isLowConf = Boolean(result.low_confidence || pct < 75);

    const statusLabelText = isHealthy
      ? 'Healthy Leaf Detected'
      : isLowConf
      ? 'Low Confidence Detection'
      : 'Disease Detected';

    if (els.resultLeafThumb && analyzedObjectUrl) {
      els.resultLeafThumb.src = analyzedObjectUrl;
    }
    if (els.resultImageCompat && analyzedObjectUrl) {
      els.resultImageCompat.src = analyzedObjectUrl;
    }

    if (els.resultStatusLabel) {
      els.resultStatusLabel.textContent = statusLabelText;
    }

    if (els.resultDiseaseName) {
      els.resultDiseaseName.textContent = diseaseName;
    }
    if (els.resultDiseaseOriginalName) {
      els.resultDiseaseOriginalName.textContent = '';
      toggleHidden(els.resultDiseaseOriginalName, true);
    }
    if (els.resultConfidence) {
      els.resultConfidence.textContent = `Confidence: ${pctText}`;
    }
    if (els.summaryDiseaseName) {
      els.summaryDiseaseName.textContent = diseaseName;
    }
    if (els.summaryConfidence) {
      els.summaryConfidence.textContent = pctText;
    }
    if (els.resultPredictionId) {
      els.resultPredictionId.textContent = result.prediction_id
        ? `#${result.prediction_id}`
        : 'Session Only';
    }

    if (els.resultBadgeContainer) {
      if (isHealthy) {
        els.resultBadgeContainer.textContent = 'Healthy Paddy Crop';
      } else if (isLowConf) {
        els.resultBadgeContainer.textContent = 'Verify With Clear Photo';
      } else {
        els.resultBadgeContainer.textContent = 'Healthy Crop Care Starts with Awareness';
      }
    }

    const warningText = isLowConf
      ? (advisory && advisory.warning) ||
        result.note ||
        'Model confidence is moderate or low. Please verify with a clearer close-up photo or consult a local agriculture officer.'
      : null;

    if (els.resultLowConfidenceWarning && els.resultLowConfidenceText) {
      if (isLowConf && warningText) {
        els.resultLowConfidenceText.textContent = warningText;
        toggleHidden(els.resultLowConfidenceWarning, false);
      } else {
        els.resultLowConfidenceText.textContent = '';
        toggleHidden(els.resultLowConfidenceWarning, true);
      }
    }

    if (els.headingDiseaseInfo) {
      els.headingDiseaseInfo.textContent = 'Disease Information';
    }
    if (els.headingFertilizerRec) {
      els.headingFertilizerRec.textContent = 'Fertilizer Recommendation';
    }

    renderTop3Predictions(result, advisory);
    renderDiseaseInformation(result, advisory, advisoryFailed);
    const renderedFertilizerItems = renderFertilizerRecommendation(advisory);

    const renderedSummary = els.resultSymptoms ? els.resultSymptoms.textContent.trim() : '';
    const rawCausalOrganism = advisory && advisory.causal_organism ? String(advisory.causal_organism).trim() : null;

    resetTranslationState(true);
    originalAdvisorySnapshot = {
      disease_name: diseaseName,
      status_label: statusLabelText,
      causal_organism: rawCausalOrganism,
      summary: renderedSummary,
      warning: warningText,
      fertilizer_items: renderedFertilizerItems,
      headings: {
        disease_info: 'Disease Information',
        fertilizer_recommendation: 'Fertilizer Recommendation',
        causal_organism_prefix: 'Causal Organism',
      },
    };
    translationCache = { en: originalAdvisorySnapshot };
    updateTranslationTriggerAndMenuState();

    // Update save button availability based on persisted prediction_id
    resetSaveReportState();
    if (!result.prediction_id && els.btnSaveReport) {
      els.btnSaveReport.title = 'Save to Reports requires a persisted prediction ID.';
    }

    updateChatContextBar();
    showWorkspaceView('result');
  }

  async function fetchAdvisoryForPrediction(result) {
    const disease = result.disease || result.predicted_class || '';
    const normConf = toNormalizedConfidence(result.confidence);
    const payload = {
      disease,
      confidence: normConf,
      session_id: chatSessionId,
      prediction_id: result.prediction_id || null,
    };

    const res = await fetch(getApiUrl('/advisory'), {
      method: 'POST',
      headers: getAuthHeaders(true),
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      throw new Error(`Advisory lookup failed (${res.status}).`);
    }
    return res.json();
  }

  async function analyzeLeafPhoto() {
    if (isAnalyzing) return;

    const validation = validateSelectedFile(selectedFile);
    if (!validation.valid) {
      showUploadInlineError(validation.message);
      return;
    }

    isAnalyzing = true;
    setAnalyzeButtonState();
    const checkboxSmsConsent = document.getElementById('checkbox-sms-consent');
    if (checkboxSmsConsent) checkboxSmsConsent.disabled = true;
    showUploadInlineError('');

    // Clear previous detection's chat and translation context immediately so old context never leaks
    resetTranslationState(true);
    activePrediction = null;
    activeAdvisory = null;
    resetSaveReportState();
    resetChatSession();
    showWorkspaceView('loading');

    const currentFile = selectedFile;
    const currentPreviewUrl = previewObjectUrl;
    const smsConsent = Boolean(els.smsConsentCheckbox && els.smsConsentCheckbox.checked);
    const smsLanguage =
      (els.smsLanguageSelect && els.smsLanguageSelect.value) ||
      localStorage.getItem('preferredSmsLanguage') ||
      'en';

    try {
      const formData = new FormData();
      formData.append('file', currentFile);
      formData.append('sms_consent', String(smsConsent));
      if (smsConsent) {
        formData.append('language', smsLanguage);
      }

      const response = await fetch(getApiUrl('/predict'), {
        method: 'POST',
        headers: getAuthHeaders(false),
        body: formData,
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const msg =
          data.detail ||
          data.message ||
          `Unable to process image (status ${response.status}).`;
        throw new Error(typeof msg === 'string' ? msg : 'Image prediction failed.');
      }

      const detectedDisease = data.disease || data.predicted_class || 'Unknown';
      const normalizedResult = {
        ...data,
        disease: detectedDisease,
      };

      // Rotate analyzed preview URL cleanly
      if (analyzedObjectUrl && analyzedObjectUrl !== currentPreviewUrl) {
        revokeUrl(analyzedObjectUrl);
      }
      analyzedObjectUrl = currentPreviewUrl;

      let advisory = null;
      let advisoryFailed = false;
      try {
        advisory = await fetchAdvisoryForPrediction(normalizedResult);
      } catch (advErr) {
        advisoryFailed = true;
        console.warn('Advisory fetch warning:', advErr);
      }

      activePrediction = normalizedResult;
      activeAdvisory = advisory;

      renderDiagnosisResult(normalizedResult, advisory, advisoryFailed);

      // Keep Reports & Analytics synchronized when logged-in farmer completes a new prediction
      window.dispatchEvent(
        new CustomEvent('prediction:created', { detail: normalizedResult })
      );
      if (typeof window.refreshReportsDashboard === 'function') {
        window.refreshReportsDashboard();
      }
    } catch (err) {
      const safeMsg = sanitizeDisplayError(
        err,
        'We could not analyze that leaf image right now. Please check your connection and try a clear photo.'
      );
      showWorkspaceError('Image Analysis Failed', safeMsg, [
        'Use a sharp, well-lit JPG, JPEG, or PNG image of a paddy leaf.',
        'Keep the leaf centered and avoid blurry backgrounds.',
        'Check that the backend API server is running and try again.',
      ]);
    } finally {
      isAnalyzing = false;
      const checkboxSmsConsent = document.getElementById('checkbox-sms-consent');
      if (checkboxSmsConsent) checkboxSmsConsent.disabled = false;
      setAnalyzeButtonState();
    }
  }

  async function saveCurrentPredictionToReports() {
    if (isSavingReport) return;

    if (!activePrediction || !activePrediction.prediction_id) {
      if (els.saveReportFeedbackText) {
        els.saveReportFeedbackText.textContent =
          'No saved prediction ID is available for this analysis. Log in or re-analyze the image.';
      }
      toggleHidden(els.saveReportFeedback, false);
      return;
    }

    if (savedReportId) {
      if (els.saveReportFeedbackText) {
        els.saveReportFeedbackText.textContent = `Report #${savedReportId} is already saved in Reports.`;
      }
      toggleHidden(els.btnViewSavedReport, false);
      toggleHidden(els.saveReportFeedback, false);
      return;
    }

    isSavingReport = true;
    if (els.btnSaveReport) els.btnSaveReport.disabled = true;
    if (els.saveReportBtnText) els.saveReportBtnText.textContent = 'Saving Report...';
    toggleHidden(els.saveReportFeedback, true);

    try {
      const predId = activePrediction.prediction_id;
      const endpoint = getApiUrl(
        `/reports/generate/${encodeURIComponent(predId)}?file_format=pdf&force_regenerate=false`
      );
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: getAuthHeaders(false),
      });

      const payload = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = payload.detail || payload.message || 'Unable to save report.';
        throw new Error(typeof detail === 'string' ? detail : 'Unable to save report.');
      }

      savedReportId = payload.id || predId;
      if (els.saveReportBtnText) els.saveReportBtnText.textContent = 'Saved to Reports';
      if (els.btnSaveReport) els.btnSaveReport.disabled = true;

      if (els.saveReportFeedbackText) {
        els.saveReportFeedbackText.textContent = `Saved to Reports (${payload.report_name || `Report #${savedReportId}`}).`;
      }
      toggleHidden(els.btnViewSavedReport, false);
      toggleHidden(els.saveReportFeedback, false);

      window.dispatchEvent(new CustomEvent('report:saved', { detail: payload }));
      if (typeof window.refreshReportsDashboard === 'function') {
        window.refreshReportsDashboard();
      }
    } catch (err) {
      if (els.btnSaveReport) els.btnSaveReport.disabled = false;
      if (els.saveReportBtnText) els.saveReportBtnText.textContent = 'Save to Reports';
      if (els.saveReportFeedbackText) {
        els.saveReportFeedbackText.textContent = sanitizeDisplayError(
          err,
          'Could not save report right now. Please try again.'
        );
      }
      toggleHidden(els.saveReportFeedback, false);
    } finally {
      isSavingReport = false;
    }
  }

  function formatAnswerTextToHtml(rawText) {
    const escaped = escapeHtml(rawText || '');
    const lines = escaped.split(/\r?\n/);
    const htmlParts = [];
    let listType = null; // 'ul' | 'ol' | null

    const closeActiveList = () => {
      if (listType) {
        htmlParts.push(`</${listType}>`);
        listType = null;
      }
    };

    const formatInline = (s) =>
      s.replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold text-slate-900">$1</strong>');

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) {
        closeActiveList();
        continue;
      }

      if (/^#{1,4}\s+/.test(trimmed)) {
        closeActiveList();
        htmlParts.push(
          `<h5 class="text-xs sm:text-sm font-bold text-[#14532d] pt-1">${formatInline(
            trimmed.replace(/^#{1,4}\s+/, '')
          )}</h5>`
        );
      } else if (/^[-*•]\s+/.test(trimmed)) {
        if (listType !== 'ul') {
          closeActiveList();
          htmlParts.push('<ul class="mt-1.5 space-y-1.5 pl-4 list-disc marker:text-[#15803d]">');
          listType = 'ul';
        }
        htmlParts.push(`<li>${formatInline(trimmed.replace(/^[-*•]\s+/, ''))}</li>`);
      } else if (/^\d+[.)]\s+/.test(trimmed)) {
        if (listType !== 'ol') {
          closeActiveList();
          htmlParts.push('<ol class="mt-1.5 space-y-1.5 pl-5 list-decimal marker:text-[#15803d]">');
          listType = 'ol';
        }
        htmlParts.push(`<li>${formatInline(trimmed.replace(/^\d+[.)]\s+/, ''))}</li>`);
      } else {
        closeActiveList();
        htmlParts.push(`<p class="leading-relaxed">${formatInline(trimmed)}</p>`);
      }
    }

    closeActiveList();
    return htmlParts.join('');
  }

  function closeAllChatTranslationMenus(exceptMessageId = null) {
    Object.entries(chatMessageStates).forEach(([msgId, msgState]) => {
      if (exceptMessageId && msgId === exceptMessageId) return;
      if (msgState && msgState.isMenuOpen) {
        setChatMessageMenuOpen(msgId, false);
      }
    });
  }

  function positionChatTranslationMenu(buttonEl, menuEl) {
    if (!buttonEl || !menuEl) return;
    menuEl.style.top = '0px';
    menuEl.style.left = '0px';
    const fixedOrigin = menuEl.getBoundingClientRect();

    const btnRect = buttonEl.getBoundingClientRect();
    const menuWidth = Math.min(208, Math.max(176, window.innerWidth - 24));
    menuEl.style.width = `${menuWidth}px`;
    const actualHeight = menuEl.offsetHeight || 168;
    const viewportLeft = Math.max(12, Math.min(btnRect.left, window.innerWidth - menuWidth - 12));
    const spaceBelow = window.innerHeight - btnRect.bottom;
    const spaceAbove = btnRect.top;
    const openUpward = spaceBelow < actualHeight + 12 && spaceAbove > spaceBelow;
    const viewportTop = openUpward
      ? Math.max(12, btnRect.top - actualHeight - 6)
      : Math.min(window.innerHeight - actualHeight - 12, btnRect.bottom + 6);

    menuEl.style.left = `${Math.round(viewportLeft - fixedOrigin.left)}px`;
    menuEl.style.top = `${Math.round(viewportTop - fixedOrigin.top)}px`;
  }

  function getChatBubbleRefs(messageId) {
    if (!els.chatMessages || !messageId) return null;
    const safeId =
      typeof window.CSS !== 'undefined' && typeof window.CSS.escape === 'function'
        ? window.CSS.escape(messageId)
        : String(messageId).replace(/"/g, '\\"');
    const wrapper = els.chatMessages.querySelector(`[data-message-id="${safeId}"]`);
    if (!wrapper) return null;
    return {
      wrapper,
      answerBody: wrapper.querySelector('[data-chat-answer-body="true"]'),
      loadingBanner: wrapper.querySelector('[data-chat-translation-loading="true"]'),
      loadingText: wrapper.querySelector('[data-chat-translation-loading-text="true"]'),
      errorBanner: wrapper.querySelector('[data-chat-translation-error="true"]'),
      errorText: wrapper.querySelector('[data-chat-translation-error-text="true"]'),
      control: wrapper.querySelector('[data-chat-translation-control="true"]'),
      btn: wrapper.querySelector('[data-chat-btn-translate="true"]'),
      btnIcon: wrapper.querySelector('[data-chat-btn-icon="true"]'),
      btnSpinner: wrapper.querySelector('[data-chat-btn-spinner="true"]'),
      btnLabel: wrapper.querySelector('[data-chat-btn-label="true"]'),
      menu: wrapper.querySelector('[data-chat-translation-menu="true"]'),
    };
  }

  function setChatMessageMenuOpen(messageId, open) {
    const msgState = chatMessageStates[messageId];
    const refs = getChatBubbleRefs(messageId);
    if (!msgState || !refs) return;
    const shouldOpen = Boolean(open) && !msgState.isTranslating;
    msgState.isMenuOpen = shouldOpen;
    if (shouldOpen) {
      closeAllChatTranslationMenus(messageId);
      setTranslationMenuOpen(false);
    }
    if (refs.menu) {
      toggleHidden(refs.menu, !shouldOpen);
      if (shouldOpen) {
        positionChatTranslationMenu(refs.btn, refs.menu);
      }
    }
    if (refs.btn) {
      refs.btn.setAttribute('aria-expanded', shouldOpen ? 'true' : 'false');
    }
  }

  function showChatMessageTranslationError(messageId, message) {
    const refs = getChatBubbleRefs(messageId);
    if (!refs || !refs.errorBanner || !refs.errorText) return;
    if (!message) {
      toggleHidden(refs.errorBanner, true);
      refs.errorText.textContent = '';
      return;
    }
    refs.errorText.textContent = message;
    toggleHidden(refs.errorBanner, false);
  }

  function updateChatMessageTranslationUi(messageId) {
    const msgState = chatMessageStates[messageId];
    const refs = getChatBubbleRefs(messageId);
    if (!msgState || !refs) return;

    const meta = TRANSLATION_LANGUAGES[msgState.currentLanguage] || TRANSLATION_LANGUAGES.en;
    const isTranslated = msgState.currentLanguage !== 'en';

    if (refs.btn) {
      refs.btn.disabled = Boolean(msgState.isTranslating);
      if (isTranslated) {
        refs.btn.classList.add('border-emerald-400', 'bg-emerald-50', 'text-[#166534]');
        refs.btn.classList.remove('border-emerald-200', 'bg-white', 'text-[#15803d]');
      } else {
        refs.btn.classList.remove('border-emerald-400', 'bg-emerald-50', 'text-[#166534]');
        refs.btn.classList.add('border-emerald-200', 'bg-white', 'text-[#15803d]');
      }
    }

    if (refs.btnIcon) toggleHidden(refs.btnIcon, Boolean(msgState.isTranslating));
    if (refs.btnSpinner) toggleHidden(refs.btnSpinner, !msgState.isTranslating);
    if (refs.btnLabel) {
      refs.btnLabel.textContent = msgState.isTranslating ? 'Translating...' : meta.buttonText;
    }

    if (refs.loadingBanner) {
      if (msgState.isTranslating && msgState.pendingLanguage) {
        const pendingMeta = TRANSLATION_LANGUAGES[msgState.pendingLanguage] || meta;
        if (refs.loadingText) {
          refs.loadingText.textContent = `Translating to ${pendingMeta.label} (${pendingMeta.nativeLabel})...`;
        }
        toggleHidden(refs.loadingBanner, false);
      } else {
        toggleHidden(refs.loadingBanner, true);
      }
    }

    if (refs.answerBody) {
      if (msgState.isTranslating) {
        refs.answerBody.classList.add('opacity-65');
      } else {
        refs.answerBody.classList.remove('opacity-65');
      }
    }

    if (refs.menu) {
      refs.menu.querySelectorAll('.chat-translation-lang-option').forEach((opt) => {
        const optLang = opt.dataset.lang;
        const selected = optLang === msgState.currentLanguage;
        opt.disabled = Boolean(msgState.isTranslating);
        opt.setAttribute('aria-checked', selected ? 'true' : 'false');
        const checkEl = opt.querySelector('.chat-translation-check');
        if (checkEl) toggleHidden(checkEl, !selected);
        if (selected) {
          opt.classList.add('bg-emerald-50/80', 'font-semibold', 'text-[#15803d]');
          opt.classList.remove('font-medium', 'text-slate-700');
        } else {
          opt.classList.remove('bg-emerald-50/80', 'font-semibold', 'text-[#15803d]');
          opt.classList.add('font-medium', 'text-slate-700');
        }
      });
    }
  }

  function applyChatMessageText(messageId, langCode, textToRender) {
    const msgState = chatMessageStates[messageId];
    const refs = getChatBubbleRefs(messageId);
    if (!msgState || !refs || !refs.answerBody) return;
    msgState.currentLanguage = TRANSLATION_LANGUAGES[langCode] ? langCode : 'en';
    refs.answerBody.innerHTML = formatAnswerTextToHtml(textToRender || msgState.originalText);
    updateChatMessageTranslationUi(messageId);
  }

  async function selectChatMessageTranslationLanguage(messageId, targetLang) {
    const cleanLang = String(targetLang || '').trim().toLowerCase();
    const msgState = chatMessageStates[messageId];
    if (!msgState || !TRANSLATION_LANGUAGES[cleanLang]) return;
    if (msgState.isTranslating) return;

    setChatMessageMenuOpen(messageId, false);
    showChatMessageTranslationError(messageId, '');

    if (cleanLang === msgState.currentLanguage) return;

    // Restore original English from local cache immediately with zero network calls
    if (cleanLang === 'en') {
      applyChatMessageText(messageId, 'en', msgState.originalText);
      return;
    }

    const msgCache = chatTranslationCache[messageId] || {};
    if (msgCache[cleanLang]) {
      applyChatMessageText(messageId, cleanLang, msgCache[cleanLang]);
      return;
    }

    const reqGen = ++msgState.generationId;
    const reqSession = chatSessionId;
    const controller = new AbortController();
    msgState.abortController = controller;
    msgState.isTranslating = true;
    msgState.pendingLanguage = cleanLang;
    updateChatMessageTranslationUi(messageId);

    try {
      const data = await translateAdvisory(
        {
          target_language: cleanLang,
          message_id: messageId,
          prediction_id:
            activePrediction && activePrediction.prediction_id
              ? String(activePrediction.prediction_id)
              : null,
          text: msgState.originalText,
        },
        getApiBase(),
        TRANSLATION_TIMEOUT_MS,
        controller.signal
      );

      if (
        reqSession !== chatSessionId ||
        chatMessageStates[messageId] !== msgState ||
        reqGen !== msgState.generationId
      ) {
        return;
      }

      const translated = String(data.translated_text || data.text || '').trim();
      if (!translated) {
        throw new Error('Empty translation response received.');
      }

      if (!chatTranslationCache[messageId]) {
        chatTranslationCache[messageId] = { en: msgState.originalText };
      }
      chatTranslationCache[messageId][cleanLang] = translated;
      applyChatMessageText(messageId, cleanLang, translated);
    } catch (err) {
      if (
        reqSession !== chatSessionId ||
        chatMessageStates[messageId] !== msgState ||
        reqGen !== msgState.generationId ||
        (err && err.name === 'AbortError')
      ) {
        return;
      }
      applyChatMessageText(messageId, 'en', msgState.originalText);
      showChatMessageTranslationError(
        messageId,
        'Translation unavailable right now. Showing original English.'
      );
    } finally {
      if (msgState.abortController === controller) {
        msgState.abortController = null;
      }
      if (
        reqSession === chatSessionId &&
        chatMessageStates[messageId] === msgState &&
        reqGen === msgState.generationId
      ) {
        msgState.isTranslating = false;
        msgState.pendingLanguage = null;
        updateChatMessageTranslationUi(messageId);
      }
    }
  }

  function appendUserChatBubble(questionText) {
    if (!els.chatMessages) return;
    toggleHidden(els.chatEmptyPrompt, true);

    const wrapper = document.createElement('div');
    wrapper.setAttribute('data-chat-message', 'true');
    wrapper.className = 'flex items-start justify-end gap-2.5';
    wrapper.innerHTML = `
      <div class="max-w-[85%] rounded-2xl rounded-tr-sm border border-emerald-200/90 bg-[#dcfce7] px-4 py-2.5 shadow-2xs">
        <p class="text-[13.5px] sm:text-sm text-slate-800 whitespace-pre-wrap break-words leading-relaxed">${escapeHtml(
          questionText
        )}</p>
        <div class="mt-1 flex items-center justify-end gap-1 text-[11px] font-medium text-[#15803d]/90">
          <span class="tabular-nums">${escapeHtml(formatTime())}</span>
          <span>✓✓</span>
        </div>
      </div>
      <div class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#15803d] text-white shadow-xs ring-2 ring-white" aria-hidden="true">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
        </svg>
      </div>
    `;

    els.chatMessages.appendChild(wrapper);
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
  }

  function appendAssistantChatBubble(responseData) {
    if (!els.chatMessages) return;
    toggleHidden(els.chatEmptyPrompt, true);

    const messageId = `chat_msg_${++chatMessageSeq}_${Date.now()}`;
    const originalAnswerText =
      responseData.answer ||
      'I could not find verified information for this question. Please consult a local agriculture officer.';
    const answerHtml = formatAnswerTextToHtml(originalAnswerText);
    const sources = Array.isArray(responseData.sources)
      ? responseData.sources.filter(Boolean).slice(0, 3)
      : [];
    const disclaimerText = responseData.disclaimer || DEFAULT_DISCLAIMER;

    chatTranslationCache[messageId] = { en: originalAnswerText };
    chatMessageStates[messageId] = {
      originalText: originalAnswerText,
      currentLanguage: 'en',
      isTranslating: false,
      pendingLanguage: null,
      isMenuOpen: false,
      abortController: null,
      generationId: 0,
    };

    const sourcesHtml =
      sources.length > 0
        ? `<div class="mt-2 flex flex-wrap items-center gap-1.5 border-t border-emerald-100 pt-2">
            <span class="text-[11px] font-semibold text-slate-500">Sources:</span>
            ${sources
              .map(
                (src) =>
                  `<span style="overflow-wrap: anywhere;" class="max-w-full rounded-md bg-emerald-50/70 px-1.5 py-0.5 text-[11px] font-medium text-emerald-900 border border-emerald-200/80">${escapeHtml(
                    src
                  )}</span>`
              )
              .join('')}
          </div>`
        : '';

    const menuId = `chat-translation-menu-${messageId}`;
    const wrapper = document.createElement('div');
    wrapper.setAttribute('data-chat-message', 'true');
    wrapper.setAttribute('data-message-id', messageId);
    wrapper.className = 'flex items-start gap-2.5';
    wrapper.innerHTML = `
      <div class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#22c55e] to-[#15803d] text-white shadow-xs ring-2 ring-white" aria-hidden="true">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24">
          <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z"></path>
          <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"></path>
        </svg>
      </div>
      <div class="max-w-[88%] min-w-0 rounded-2xl rounded-tl-sm border border-emerald-200/80 bg-white/95 px-4 py-3 shadow-sm space-y-2">
        <div data-chat-answer-body="true" class="paddy-chat-markdown text-[13.5px] sm:text-sm text-slate-800 space-y-1.5 break-words transition-opacity duration-200">${answerHtml}</div>
        ${sourcesHtml}
        <div data-chat-translation-loading="true" class="hidden items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50/70 px-2.5 py-1.5 text-[11px] font-medium text-[#15803d]">
          <svg class="animate-spin h-3.5 w-3.5 shrink-0 text-[#15803d]" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <span data-chat-translation-loading-text="true">Translating response...</span>
        </div>
        <div data-chat-translation-error="true" role="alert" class="hidden items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-900">
          <span data-chat-translation-error-text="true">Translation unavailable right now. Showing original English.</span>
          <button type="button" data-chat-translation-error-close="true" class="text-amber-700 hover:text-amber-900 font-bold px-1 cursor-pointer" aria-label="Dismiss translation notice">&times;</button>
        </div>
        <div class="pt-2 border-t border-emerald-100 space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div data-chat-translation-control="true" class="relative inline-block">
              <button
                type="button"
                data-chat-btn-translate="true"
                aria-haspopup="menu"
                aria-expanded="false"
                aria-controls="${menuId}"
                class="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-white hover:bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-[#15803d] shadow-2xs transition-colors cursor-pointer disabled:opacity-70 disabled:cursor-wait"
              >
                <svg data-chat-btn-icon="true" class="w-3.5 h-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129"></path>
                </svg>
                <svg data-chat-btn-spinner="true" class="hidden animate-spin w-3 h-3 shrink-0 text-[#15803d]" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                <span data-chat-btn-label="true" class="whitespace-nowrap">See Translation</span>
                <svg class="w-3 h-3 shrink-0 opacity-75" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.2" d="M19 9l-7 7-7-7"></path>
                </svg>
              </button>
              <div
                id="${menuId}"
                data-chat-translation-menu="true"
                role="menu"
                class="hidden fixed w-52 max-w-[calc(100vw-1.5rem)] rounded-xl border border-emerald-200 bg-white shadow-lg py-1.5 z-50"
              >
                <button type="button" role="menuitemradio" aria-checked="true" data-lang="en" class="chat-translation-lang-option w-full flex items-center justify-between px-3.5 py-2 text-left text-xs font-semibold text-[#15803d] bg-emerald-50/80 hover:bg-emerald-50 transition-colors cursor-pointer">
                  <span>English <span class="text-[11px] font-normal text-slate-500">(Default / Original)</span></span>
                  <span class="chat-translation-check text-[#15803d]">✓</span>
                </button>
                <button type="button" role="menuitemradio" aria-checked="false" data-lang="te" class="chat-translation-lang-option w-full flex items-center justify-between px-3.5 py-2 text-left text-xs font-medium text-slate-700 hover:bg-emerald-50/70 transition-colors cursor-pointer">
                  <span>Telugu <span class="text-[11px] text-slate-500">(తెలుగు)</span></span>
                  <span class="chat-translation-check hidden text-[#15803d]">✓</span>
                </button>
                <button type="button" role="menuitemradio" aria-checked="false" data-lang="ta" class="chat-translation-lang-option w-full flex items-center justify-between px-3.5 py-2 text-left text-xs font-medium text-slate-700 hover:bg-emerald-50/70 transition-colors cursor-pointer">
                  <span>Tamil <span class="text-[11px] text-slate-500">(தமிழ்)</span></span>
                  <span class="chat-translation-check hidden text-[#15803d]">✓</span>
                </button>
                <button type="button" role="menuitemradio" aria-checked="false" data-lang="hi" class="chat-translation-lang-option w-full flex items-center justify-between px-3.5 py-2 text-left text-xs font-medium text-slate-700 hover:bg-emerald-50/70 transition-colors cursor-pointer">
                  <span>Hindi <span class="text-[11px] text-slate-500">(हिन्दी)</span></span>
                  <span class="chat-translation-check hidden text-[#15803d]">✓</span>
                </button>
              </div>
            </div>
            <span class="shrink-0 text-[11px] text-slate-500 tabular-nums">${escapeHtml(formatTime())}</span>
          </div>
          <p class="text-[11px] text-slate-500 italic">${escapeHtml(disclaimerText)}</p>
        </div>
      </div>
    `;

    els.chatMessages.appendChild(wrapper);
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
  }

  async function submitChatQuestion(rawQuestion) {
    const question = String(rawQuestion || '').trim();
    if (!question || isAskingQuestion) return;

    showChatError('');
    appendUserChatBubble(question);
    if (els.chatQuestionInput) {
      els.chatQuestionInput.value = '';
    }
    setChatSendingState(true);

    const requestSessionId = chatSessionId;
    const payload = {
      question,
      disease: activePrediction && activePrediction.disease ? activePrediction.disease : null,
      confidence:
        activePrediction && activePrediction.confidence !== undefined
          ? toNormalizedConfidence(activePrediction.confidence)
          : null,
      session_id: requestSessionId,
    };

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT_MS);

    try {
      const res = await fetch(getApiUrl('/questions'), {
        method: 'POST',
        headers: getAuthHeaders(true),
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      const data = await res.json().catch(() => ({}));
      // Ignore stale reply if farmer reset/started a new leaf analysis mid-flight
      if (requestSessionId !== chatSessionId) {
        return;
      }

      if (!res.ok) {
        const msg =
          data.detail ||
          data.message ||
          `Unable to get an answer right now (status ${res.status}).`;
        throw new Error(typeof msg === 'string' ? msg : 'Assistant request failed.');
      }

      appendAssistantChatBubble(data);
    } catch (err) {
      if (requestSessionId !== chatSessionId) {
        return;
      }
      if (err && err.name === 'AbortError') {
        showChatError(
          'The AI assistant took longer than expected to respond. Please try asking a shorter question.'
        );
      } else {
        showChatError(
          sanitizeDisplayError(
            err,
            'Could not reach the AI assistant right now. Please try again in a moment.'
          )
        );
      }
    } finally {
      clearTimeout(timeoutId);
      setChatSendingState(false);
    }
  }

  function bindDropzoneEvents() {
    const dropzone = els.dropzone;
    if (!dropzone) return;

    const highlight = (active) => {
      if (active) {
        dropzone.classList.add('border-emerald-500', 'bg-emerald-50/70');
      } else {
        dropzone.classList.remove('border-emerald-500', 'bg-emerald-50/70');
      }
    };

    ['dragenter', 'dragover'].forEach((evtName) => {
      dropzone.addEventListener(evtName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        highlight(true);
      });
    });

    ['dragleave', 'drop'].forEach((evtName) => {
      dropzone.addEventListener(evtName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        highlight(false);
      });
    });

    dropzone.addEventListener('drop', (e) => {
      const files = e.dataTransfer && e.dataTransfer.files;
      if (files && files.length > 0) {
        handleSelectedFile(files[0]);
      }
    });

    dropzone.addEventListener('click', (e) => {
      if (e.target && e.target.closest('#btn-browse-files')) {
        return;
      }
      if (els.fileInput) {
        els.fileInput.click();
      }
    });

    dropzone.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        if (els.fileInput) els.fileInput.click();
      }
    });
  }

  function cacheDomElements() {
    const $ = (id) => document.getElementById(id);
    els = {
      pageDetection: $('page-detection'),
      fileInput: $('leaf-photo-input'),
      dropzone: $('detection-dropzone'),
      btnBrowseFiles: $('btn-browse-files'),
      smsConsentCheckbox: document.getElementById('checkbox-sms-consent'),
      smsLanguageContainer: document.getElementById('sms-language-container'),
      smsLanguageSelect: document.getElementById('select-sms-language'),
      uploadInlineError: $('upload-inline-error'),
      uploadInlineErrorText: $('upload-inline-error-text'),
      selectedFileSize: $('selected-file-size'),
      selectedImageEmpty: $('selected-image-empty'),
      selectedPreviewContainer: $('selected-image-preview-container'),
      previewImage: $('preview-image'),
      selectedFileName: $('selected-file-name'),
      selectedFileMeta: $('selected-file-meta'),
      btnReplaceImage: $('btn-replace-image'),
      btnRemoveImage: $('btn-remove-image'),
      btnAnalyze: $('btn-analyze-action'),
      analyzeIcon: $('analyze-action-icon'),
      analyzeSpinner: $('analyze-action-spinner'),
      analyzeBtnText: $('analyze-btn-text'),

      // Compat hidden elements
      btnChooseCompat: $('btn-choose-action'),
      btnTakeCompat: $('btn-take-photo'),
      btnGalleryCompat: $('btn-choose-gallery'),
      btnUseCompat: $('btn-use-photo'),
      btnRetakeCompat: $('btn-retake-photo'),
      resultImageCompat: $('result-image'),
      summaryDiseaseName: $('summary-disease-name'),
      summaryConfidence: $('summary-confidence'),

      // Workspace views
      viewEmpty: $('detection-view-empty'),
      viewLoading: $('detection-view-loading'),
      viewError: $('detection-view-bad-photo'),
      errorViewTitle: $('error-view-title'),
      errorViewMessage: $('error-view-message'),
      errorViewTips: $('error-view-tips'),
      btnErrorRetry: $('btn-error-retry'),
      btnBadPhotoRetake: $('btn-bad-photo-retake'),
      viewResult: $('detection-view-result'),

      // Result + Advisory
      resultLeafThumb: $('result-leaf-thumb'),
      resultStatusLabel: $('result-status-label'),
      resultDiseaseName: $('result-disease-name'),
      resultDiseaseOriginalName: $('result-disease-original-name'),
      resultConfidence: $('result-confidence'),
      resultBadgeContainer: $('result-badge-container'),
      resultPredictionId: $('result-prediction-id'),
      resultLowConfidenceWarning: $('result-low-confidence-warning'),
      resultLowConfidenceText: $('result-low-confidence-text'),
      resultTop3Container: $('result-top3-container'),
      headingDiseaseInfo: $('heading-disease-info'),
      resultCausalOrganism: $('result-causal-organism'),
      resultSymptoms: $('result-symptoms'),
      headingFertilizerRec: $('heading-fertilizer-rec'),
      resultFertilizerContainer: $('result-fertilizer-container'),
      advisoryCardsGrid: $('advisory-cards-grid'),

      // Multilingual Translation UI
      translationControlContainer: $('translation-control-container'),
      btnSeeTranslation: $('btn-see-translation'),
      translationBtnIcon: $('translation-btn-icon'),
      translationBtnSpinner: $('translation-btn-spinner'),
      translationBtnLabel: $('translation-btn-label'),
      translationLanguageMenu: $('translation-language-menu'),
      translationLoadingBanner: $('translation-loading-banner'),
      translationLoadingText: $('translation-loading-text'),
      translationErrorBanner: $('translation-error-banner'),
      translationErrorText: $('translation-error-text'),
      btnTranslationErrorClose: $('btn-translation-error-close'),

      // Save / Reset
      saveReportFeedback: $('save-report-feedback'),
      saveReportFeedbackText: $('save-report-feedback-text'),
      btnViewSavedReport: $('btn-view-saved-report'),
      btnSaveReport: $('btn-save-report'),
      saveReportBtnText: $('save-report-btn-text'),
      btnDetectAnother: $('btn-detect-another'),

      // AI Chat
      chatContextBar: $('chat-context-bar'),
      chatContextText: $('chat-context-text'),
      chatSessionBadge: $('chat-session-badge'),
      chatMessages: $('chat-messages'),
      chatEmptyPrompt: $('chat-empty-prompt'),
      chatSuggestions: $('chat-suggestions'),
      chatErrorBanner: $('chat-error-banner'),
      chatErrorText: $('chat-error-text'),
      btnChatErrorClose: $('btn-chat-error-close'),
      chatLoadingIndicator: $('chat-loading-indicator'),
      chatForm: $('chat-form'),
      btnChatAttach: $('btn-chat-attach'),
      chatQuestionInput: $('chat-question-input'),
      btnChatSend: $('btn-chat-send'),
    };
  }

  function bindEventListeners() {
    const syncSmsLanguageFromStorage = () => {
      if (!els.smsLanguageSelect) return;
      try {
        const savedSmsLang = (localStorage.getItem('preferredSmsLanguage') || 'en').toLowerCase();
        if (['en', 'te', 'ta', 'hi'].includes(savedSmsLang)) {
          els.smsLanguageSelect.value = savedSmsLang;
        }
      } catch {}
    };

    if (els.smsLanguageSelect) {
      syncSmsLanguageFromStorage();
      els.smsLanguageSelect.addEventListener('change', () => {
        try {
          localStorage.setItem('preferredSmsLanguage', els.smsLanguageSelect.value || 'en');
        } catch {}
      });
    }

    if (els.smsConsentCheckbox && els.smsLanguageContainer) {
      const syncSmsLanguageVisibility = () => {
        if (els.smsConsentCheckbox.checked) {
          syncSmsLanguageFromStorage();
        }
        els.smsLanguageContainer.classList.toggle('hidden', !els.smsConsentCheckbox.checked);
      };
      els.smsConsentCheckbox.addEventListener('change', syncSmsLanguageVisibility);
      syncSmsLanguageVisibility();
    }

    if (els.btnBrowseFiles && els.fileInput) {
      els.btnBrowseFiles.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        els.fileInput.click();
      });
    }

    if (els.btnReplaceImage && els.fileInput) {
      els.btnReplaceImage.addEventListener('click', (e) => {
        e.preventDefault();
        els.fileInput.click();
      });
    }

    if (els.btnRemoveImage) {
      els.btnRemoveImage.addEventListener('click', (e) => {
        e.preventDefault();
        if (activePrediction) {
          resetDetectionWorkspace();
        } else {
          showUploadInlineError('');
          clearSelectedPreview(false);
        }
      });
    }

    if (els.fileInput) {
      els.fileInput.addEventListener('change', (e) => {
        const files = e.target && e.target.files;
        if (files && files.length > 0) {
          handleSelectedFile(files[0]);
        }
      });
    }

    bindDropzoneEvents();

    if (els.btnAnalyze) {
      els.btnAnalyze.addEventListener('click', (e) => {
        e.preventDefault();
        analyzeLeafPhoto();
      });
    }

    if (els.btnErrorRetry) {
      els.btnErrorRetry.addEventListener('click', (e) => {
        e.preventDefault();
        if (selectedFile) {
          analyzeLeafPhoto();
        } else if (els.fileInput) {
          els.fileInput.click();
        }
      });
    }

    if (els.btnBadPhotoRetake) {
      els.btnBadPhotoRetake.addEventListener('click', (e) => {
        e.preventDefault();
        showUploadInlineError('');
        if (els.fileInput) els.fileInput.click();
      });
    }

    if (els.btnSaveReport) {
      els.btnSaveReport.addEventListener('click', (e) => {
        e.preventDefault();
        saveCurrentPredictionToReports();
      });
    }

    if (els.btnDetectAnother) {
      els.btnDetectAnother.addEventListener('click', (e) => {
        e.preventDefault();
        resetDetectionWorkspace();
      });
    }

    if (els.btnSeeTranslation) {
      els.btnSeeTranslation.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (isTranslating) return;
        closeAllChatTranslationMenus();
        setTranslationMenuOpen(!isTranslationMenuOpen);
      });
    }

    if (els.translationLanguageMenu) {
      els.translationLanguageMenu.addEventListener('click', (e) => {
        const option = e.target && e.target.closest('.translation-lang-option');
        if (!option) return;
        e.preventDefault();
        e.stopPropagation();
        const targetLang = option.dataset.lang;
        if (targetLang) {
          selectTranslationLanguage(targetLang);
        }
      });
    }

    if (els.btnTranslationErrorClose) {
      els.btnTranslationErrorClose.addEventListener('click', (e) => {
        e.preventDefault();
        showTranslationErrorBanner('');
      });
    }

    if (els.chatMessages) {
      els.chatMessages.addEventListener('click', (e) => {
        const msgWrapper = e.target && e.target.closest('[data-message-id]');
        if (!msgWrapper) return;
        const messageId = msgWrapper.getAttribute('data-message-id');
        if (!messageId || !chatMessageStates[messageId]) return;

        const errCloseBtn = e.target.closest('[data-chat-translation-error-close="true"]');
        if (errCloseBtn) {
          e.preventDefault();
          e.stopPropagation();
          showChatMessageTranslationError(messageId, '');
          return;
        }

        const optBtn = e.target.closest('.chat-translation-lang-option');
        if (optBtn) {
          e.preventDefault();
          e.stopPropagation();
          const targetLang = optBtn.dataset.lang;
          if (targetLang) {
            selectChatMessageTranslationLanguage(messageId, targetLang);
          }
          return;
        }

        const triggerBtn = e.target.closest('[data-chat-btn-translate="true"]');
        if (triggerBtn) {
          e.preventDefault();
          e.stopPropagation();
          const msgState = chatMessageStates[messageId];
          if (msgState.isTranslating) return;
          setChatMessageMenuOpen(messageId, !msgState.isMenuOpen);
        }
      });

      els.chatMessages.addEventListener('scroll', () => {
        closeAllChatTranslationMenus();
      });
    }

    window.addEventListener('resize', () => {
      closeAllChatTranslationMenus();
    });

    document.addEventListener('click', (e) => {
      if (
        isTranslationMenuOpen &&
        els.translationControlContainer &&
        !els.translationControlContainer.contains(e.target)
      ) {
        setTranslationMenuOpen(false);
      }

      const openChatEntry = Object.entries(chatMessageStates).find(
        ([, state]) => state && state.isMenuOpen
      );
      if (openChatEntry) {
        const [openMsgId] = openChatEntry;
        const refs = getChatBubbleRefs(openMsgId);
        if (!refs || !refs.control || !refs.control.contains(e.target)) {
          setChatMessageMenuOpen(openMsgId, false);
        }
      }
    });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        if (isTranslationMenuOpen) {
          setTranslationMenuOpen(false);
          if (els.btnSeeTranslation) {
            els.btnSeeTranslation.focus();
          }
        }
        const openChatEntry = Object.entries(chatMessageStates).find(
          ([, state]) => state && state.isMenuOpen
        );
        if (openChatEntry) {
          const [openMsgId] = openChatEntry;
          setChatMessageMenuOpen(openMsgId, false);
          const refs = getChatBubbleRefs(openMsgId);
          if (refs && refs.btn) refs.btn.focus();
        }
      }
    });

    if (els.btnChatErrorClose) {
      els.btnChatErrorClose.addEventListener('click', (e) => {
        e.preventDefault();
        showChatError('');
      });
    }

    if (els.chatForm) {
      els.chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const text = els.chatQuestionInput ? els.chatQuestionInput.value : '';
        submitChatQuestion(text);
      });
    }

    if (els.btnChatAttach && els.fileInput) {
      els.btnChatAttach.addEventListener('click', (e) => {
        e.preventDefault();
        els.fileInput.click();
      });
    }

    if (els.chatSuggestions) {
      els.chatSuggestions.addEventListener('click', (e) => {
        const btn = e.target && e.target.closest('.chat-suggestion-btn');
        if (!btn) return;
        const promptText = btn.dataset.question || btn.textContent || '';
        if (promptText.trim()) {
          submitChatQuestion(promptText.trim());
        }
      });
    }

    // Compatibility handlers for legacy hidden triggers
    [els.btnChooseCompat, els.btnTakeCompat, els.btnGalleryCompat, els.btnRetakeCompat].forEach(
      (btn) => {
        if (btn && els.fileInput) {
          btn.addEventListener('click', (e) => {
            e.preventDefault();
            els.fileInput.click();
          });
        }
      }
    );
    if (els.btnUseCompat) {
      els.btnUseCompat.addEventListener('click', (e) => {
        e.preventDefault();
        analyzeLeafPhoto();
      });
    }
  }

  function initDiseaseDetectionPage() {
    cacheDomElements();
    if (!els.pageDetection) return;

    bindEventListeners();
    setAnalyzeButtonState();
    resetChatSession();
    showWorkspaceView('empty');
  }

  // Expose safe helpers for automated checks or external navigation resets
  window.PaddyDetectionController = {
    reset: resetDetectionWorkspace,
    getSessionId: () => chatSessionId,
    getActivePrediction: () => activePrediction,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initDiseaseDetectionPage);
  } else {
    initDiseaseDetectionPage();
  }
})();
