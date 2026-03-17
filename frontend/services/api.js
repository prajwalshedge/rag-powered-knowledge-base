/**
 * services/api.js
 *
 * Central Axios instance for all backend calls.
 *
 * Features:
 *  - Attaches Authorization: Bearer <token> to every request
 *  - On 401, attempts a silent token refresh then retries the original request
 *  - On refresh failure, clears tokens and redirects to /login
 */

import axios from "axios";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

// ── Token helpers (localStorage) ─────────────────────────────────────────────

export const TokenStorage = {
  getAccess: () => (typeof window !== "undefined" ? localStorage.getItem("access_token") : null),
  getRefresh: () => (typeof window !== "undefined" ? localStorage.getItem("refresh_token") : null),
  set: (access, refresh) => {
    localStorage.setItem("access_token", access);
    if (refresh) localStorage.setItem("refresh_token", refresh);
  },
  clear: () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
  },
};

// ── Axios instance ────────────────────────────────────────────────────────────

const api = axios.create({
  baseURL: BASE_URL,
  headers: { "Content-Type": "application/json" },
});

// Attach access token to every outgoing request
api.interceptors.request.use((config) => {
  const token = TokenStorage.getAccess();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// On 401 — try refresh, retry once, else redirect to login
let isRefreshing = false;
let pendingQueue = []; // requests waiting for the refresh to complete

const processQueue = (error, token = null) => {
  pendingQueue.forEach((p) => (error ? p.reject(error) : p.resolve(token)));
  pendingQueue = [];
};

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;

    if (error.response?.status !== 401 || original._retry) {
      return Promise.reject(error);
    }

    if (isRefreshing) {
      // Queue this request until the refresh completes
      return new Promise((resolve, reject) => {
        pendingQueue.push({
          resolve: (token) => {
            original.headers.Authorization = `Bearer ${token}`;
            resolve(api(original));
          },
          reject,
        });
      });
    }

    original._retry = true;
    isRefreshing = true;

    try {
      const refreshToken = TokenStorage.getRefresh();
      if (!refreshToken) throw new Error("No refresh token");

      const { data } = await axios.post(`${BASE_URL}/auth/refresh`, {
        refresh_token: refreshToken,
      });

      TokenStorage.set(data.access_token, data.refresh_token);
      api.defaults.headers.common.Authorization = `Bearer ${data.access_token}`;
      processQueue(null, data.access_token);

      original.headers.Authorization = `Bearer ${data.access_token}`;
      return api(original);
    } catch (refreshError) {
      processQueue(refreshError, null);
      TokenStorage.clear();
      if (typeof window !== "undefined") window.location.href = "/login";
      return Promise.reject(refreshError);
    } finally {
      isRefreshing = false;
    }
  }
);

// ── Auth endpoints ────────────────────────────────────────────────────────────

export const authApi = {
  register: (email, password, fullName) =>
    api.post("/auth/register", { email, password, full_name: fullName }),

  login: async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    TokenStorage.set(data.access_token, data.refresh_token);
    return data;
  },

  logout: async () => {
    const refresh_token = TokenStorage.getRefresh();
    if (refresh_token) await api.post("/auth/logout", { refresh_token }).catch(() => {});
    TokenStorage.clear();
  },

  me: () => api.get("/auth/me").then((r) => r.data),
};

// ── Document endpoints ────────────────────────────────────────────────────────

export const documentsApi = {
  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return api.post("/documents/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
    }).then((r) => r.data);
  },

  list: () => api.get("/documents").then((r) => r.data),

  delete: (docId) => api.delete(`/documents/${docId}`),
};

// ── Chat endpoints ────────────────────────────────────────────────────────────

export const chatApi = {
  createSession: (title = "New Chat") =>
    api.post("/chat/sessions", { title }).then((r) => r.data),

  listSessions: () => api.get("/chat/sessions").then((r) => r.data),

  getHistory: (sessionId) =>
    api.get(`/chat/sessions/${sessionId}/messages`).then((r) => r.data),

  deleteSession: (sessionId) => api.delete(`/chat/sessions/${sessionId}`),

  /**
   * Send a message and stream the response via SSE.
   * Calls onToken(token) for each streamed chunk.
   * Calls onDone() when the stream ends.
   */
  streamMessage: async (sessionId, content, documentIds, onToken, onDone, onError) => {
    const token = TokenStorage.getAccess();
    const response = await fetch(`${BASE_URL}/chat/sessions/${sessionId}/message`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ content, document_ids: documentIds ?? null }),
    });

    if (!response.ok) {
      onError?.(new Error(`HTTP ${response.status}`));
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const text = decoder.decode(value, { stream: true });
        // SSE format: "data: <token>\n\n"
        const lines = text.split("\n").filter((l) => l.startsWith("data: "));
        for (const line of lines) {
          const payload = line.slice(6); // strip "data: "
          if (payload === "[DONE]") { onDone?.(); return; }
          onToken?.(payload);
        }
      }
    } catch (err) {
      onError?.(err);
    } finally {
      reader.releaseLock();
    }
  },
};

export default api;
