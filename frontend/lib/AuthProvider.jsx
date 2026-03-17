/**
 * lib/AuthProvider.jsx
 *
 * Wraps dashboard pages. Hydrates auth on mount and redirects
 * unauthenticated users to /login.
 */

"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import useAuthStore from "@/store/authStore";
import useChatStore from "@/store/chatStore";
import Spinner from "@/components/ui/Spinner";

export default function AuthProvider({ children }) {
  const router = useRouter();
  const { user, loading, hydrate } = useAuthStore();
  const { fetchSessions } = useChatStore();

  useEffect(() => {
    hydrate();
  }, []);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
    if (!loading && user) {
      fetchSessions();
    }
  }, [user, loading]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  if (!user) return null;

  return <>{children}</>;
}
