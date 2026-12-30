/**
 * Canonical backend API base URL resolver shared across React/TypeScript
 * services, vanilla JavaScript controllers, and inline module helpers.
 *
 * Resolution precedence:
 * 1. Explicit runtime override on window.API_BASE_URL (when non-empty)
 * 2. Build-time Vite environment variable import.meta.env.VITE_API_BASE_URL
 * 3. Node process.env.VITE_API_BASE_URL (for CLI verification scripts)
 * 4. Empty string "" (same-origin relative URLs behind a reverse proxy)
 */
export const normalizeApiBaseUrl = (raw) => {
  if (typeof raw !== "string") return "";
  return raw.trim().replace(/\/+$/, "");
};

export const getApiBaseUrl = () => {
  const windowOverride =
    typeof window !== "undefined" && typeof window.API_BASE_URL === "string"
      ? normalizeApiBaseUrl(window.API_BASE_URL)
      : "";
  if (windowOverride) {
    return windowOverride;
  }

  const viteEnvUrl =
    typeof import.meta !== "undefined" &&
    import.meta.env &&
    typeof import.meta.env.VITE_API_BASE_URL === "string"
      ? normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL)
      : "";
  if (viteEnvUrl) {
    return viteEnvUrl;
  }

  const nodeEnvUrl =
    typeof globalThis !== "undefined" &&
    globalThis.process &&
    globalThis.process.env &&
    typeof globalThis.process.env.VITE_API_BASE_URL === "string"
      ? normalizeApiBaseUrl(globalThis.process.env.VITE_API_BASE_URL)
      : "";
  return nodeEnvUrl;
};

export const API_BASE_URL = getApiBaseUrl();

// Populate window.API_BASE_URL once when resolved so runtime helpers stay synchronized
if (typeof window !== "undefined" && !window.API_BASE_URL && API_BASE_URL) {
  window.API_BASE_URL = API_BASE_URL;
}
