/// <reference types="vite/client" />
/**
 * Centralized configuration for the backend API.
 * 
 * IMPORTANT CORS REQUIREMENT:
 * The FastAPI backend MUST enable CORS for the frontend to communicate with it.
 * 
 * Architecture:
 * Frontend Browser -> HTTP request -> FastAPI Backend (CORS enabled) -> API Response
 * 
 * The frontend must NOT attempt to bypass CORS. 
 * The backend developer must configure FastAPI CORS middleware to allow the frontend origin.
 * (e.g. allowing http://localhost:5173 for local development).
 */

import { API_BASE_URL as RESOLVED_API_BASE_URL, getApiBaseUrl } from "./env.js";

// Supports switching the backend URL centrally via VITE_API_BASE_URL without hardcoding localhost API defaults.
export { getApiBaseUrl };

export const API_BASE_URL: string = (
  RESOLVED_API_BASE_URL ||
  (typeof import.meta !== "undefined" && import.meta.env && import.meta.env.VITE_API_BASE_URL) ||
  ""
).replace(/\/+$/, "");

