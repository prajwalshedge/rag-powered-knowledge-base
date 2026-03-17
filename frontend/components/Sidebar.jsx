/**
 * components/Sidebar.jsx
 *
 * Left sidebar: navigation, session list, logout.
 */

"use client";

import Link from "next/link";
import { useRouter, usePathname } from "next/navigation";
import useAuthStore from "@/store/authStore";
import useChatStore from "@/store/chatStore";
import Button from "@/components/ui/Button";

export default function Sidebar() {
  const router = useRouter();
  const pathname = usePathname();
  const { user, logout } = useAuthStore();
  const { sessions, createSession, deleteSession } = useChatStore();

  const handleNewChat = async () => {
    const session = await createSession("New Chat");
    router.push(`/dashboard/chat/${session.id}`);
  };

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  return (
    <aside className="w-64 flex-shrink-0 bg-gray-900 text-white flex flex-col h-screen">
      {/* Logo */}
      <div className="px-4 py-5 border-b border-gray-700">
        <h1 className="text-lg font-bold text-white">🧠 AI Knowledge</h1>
        <p className="text-xs text-gray-400 mt-0.5 truncate">{user?.email}</p>
      </div>

      {/* Nav */}
      <nav className="px-3 py-3 border-b border-gray-700">
        <Link
          href="/dashboard"
          className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors
            ${pathname === "/dashboard" ? "bg-gray-700 text-white" : "text-gray-300 hover:bg-gray-800"}`}
        >
          <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          Documents
        </Link>
      </nav>

      {/* New chat button */}
      <div className="px-3 py-3">
        <Button onClick={handleNewChat} className="w-full" variant="secondary">
          + New Chat
        </Button>
      </div>

      {/* Sessions list */}
      <div className="flex-1 overflow-y-auto px-3 pb-3 flex flex-col gap-1">
        {sessions.map((session) => {
          const isActive = pathname === `/dashboard/chat/${session.id}`;
          return (
            <div key={session.id} className="group flex items-center gap-1">
              <Link
                href={`/dashboard/chat/${session.id}`}
                className={`flex-1 truncate px-3 py-2 rounded-lg text-sm transition-colors
                  ${isActive ? "bg-gray-700 text-white" : "text-gray-300 hover:bg-gray-800"}`}
              >
                {session.title}
              </Link>
              <button
                onClick={() => deleteSession(session.id)}
                className="opacity-0 group-hover:opacity-100 p-1 text-gray-500 hover:text-red-400 transition"
              >
                <svg className="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          );
        })}
      </div>

      {/* Logout */}
      <div className="px-3 py-4 border-t border-gray-700">
        <button
          onClick={handleLogout}
          className="flex items-center gap-2 text-sm text-gray-400 hover:text-white transition-colors w-full px-3 py-2 rounded-lg hover:bg-gray-800"
        >
          <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
          </svg>
          Sign out
        </button>
      </div>
    </aside>
  );
}
