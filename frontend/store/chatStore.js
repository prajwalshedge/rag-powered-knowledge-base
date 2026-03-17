/**
 * store/chatStore.js
 * Manages chat sessions list and per-session message history.
 */

import { create } from "zustand";
import { chatApi } from "@/services/api";

const useChatStore = create((set, get) => ({
  sessions: [],
  // { [sessionId]: { messages: [], streaming: false, streamingContent: "" } }
  sessionData: {},

  // ── Sessions ──────────────────────────────────────────────────────

  fetchSessions: async () => {
    const sessions = await chatApi.listSessions();
    set({ sessions });
  },

  createSession: async (title) => {
    const session = await chatApi.createSession(title);
    set((s) => ({ sessions: [session, ...s.sessions] }));
    return session;
  },

  deleteSession: async (sessionId) => {
    await chatApi.deleteSession(sessionId);
    set((s) => ({
      sessions: s.sessions.filter((s) => s.id !== sessionId),
      sessionData: Object.fromEntries(
        Object.entries(s.sessionData).filter(([k]) => k !== sessionId)
      ),
    }));
  },

  // ── Messages ──────────────────────────────────────────────────────

  fetchHistory: async (sessionId) => {
    const data = await chatApi.getHistory(sessionId);
    set((s) => ({
      sessionData: {
        ...s.sessionData,
        [sessionId]: { messages: data.messages, streaming: false, streamingContent: "" },
      },
    }));
  },

  // Append a user message optimistically before the stream starts
  addUserMessage: (sessionId, content) => {
    const msg = { id: crypto.randomUUID(), role: "user", content, created_at: new Date().toISOString() };
    set((s) => ({
      sessionData: {
        ...s.sessionData,
        [sessionId]: {
          ...s.sessionData[sessionId],
          messages: [...(s.sessionData[sessionId]?.messages ?? []), msg],
          streaming: true,
          streamingContent: "",
        },
      },
    }));
  },

  // Append a token to the in-progress streaming bubble
  appendStreamToken: (sessionId, token) => {
    set((s) => ({
      sessionData: {
        ...s.sessionData,
        [sessionId]: {
          ...s.sessionData[sessionId],
          streamingContent: (s.sessionData[sessionId]?.streamingContent ?? "") + token,
        },
      },
    }));
  },

  // Streaming done — commit the full response as a real message
  finaliseStream: (sessionId) => {
    const current = get().sessionData[sessionId];
    if (!current) return;
    const assistantMsg = {
      id: crypto.randomUUID(),
      role: "assistant",
      content: current.streamingContent,
      created_at: new Date().toISOString(),
    };
    set((s) => ({
      sessionData: {
        ...s.sessionData,
        [sessionId]: {
          messages: [...(s.sessionData[sessionId]?.messages ?? []), assistantMsg],
          streaming: false,
          streamingContent: "",
        },
      },
    }));
  },
}));

export default useChatStore;
