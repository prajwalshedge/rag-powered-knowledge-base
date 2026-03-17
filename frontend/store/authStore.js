/**
 * store/authStore.js
 * Global auth state — user object, loading flag, login/logout actions.
 */

import { create } from "zustand";
import { authApi, TokenStorage } from "@/services/api";

const useAuthStore = create((set) => ({
  user: null,
  loading: true, // true until we've checked localStorage on mount

  // Called once on app mount to restore session from stored tokens
  hydrate: async () => {
    if (!TokenStorage.getAccess()) {
      set({ loading: false });
      return;
    }
    try {
      const user = await authApi.me();
      set({ user, loading: false });
    } catch {
      TokenStorage.clear();
      set({ user: null, loading: false });
    }
  },

  login: async (email, password) => {
    await authApi.login(email, password);
    const user = await authApi.me();
    set({ user });
  },

  register: async (email, password, fullName) => {
    await authApi.register(email, password, fullName);
    await authApi.login(email, password);
    const user = await authApi.me();
    set({ user });
  },

  logout: async () => {
    await authApi.logout();
    set({ user: null });
  },
}));

export default useAuthStore;
