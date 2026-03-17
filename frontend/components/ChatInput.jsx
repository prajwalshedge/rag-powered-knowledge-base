/**
 * components/ChatInput.jsx
 *
 * Message input bar at the bottom of the chat.
 * - Enter sends, Shift+Enter adds a newline
 * - Disabled while streaming
 */

"use client";

import { useState } from "react";

export default function ChatInput({ onSend, disabled = false }) {
  const [value, setValue] = useState("");

  const send = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
  };

  const onKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="border-t border-gray-200 bg-white px-4 py-3">
      <div className="flex items-end gap-2 max-w-4xl mx-auto">
        <textarea
          rows={1}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={disabled}
          placeholder={disabled ? "Waiting for response…" : "Ask a question about your documents…"}
          className="flex-1 resize-none rounded-xl border border-gray-300 px-4 py-2.5 text-sm
            focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:bg-gray-50
            disabled:text-gray-400 max-h-40 overflow-y-auto"
          style={{ minHeight: "42px" }}
        />
        <button
          onClick={send}
          disabled={disabled || !value.trim()}
          className="flex-shrink-0 h-10 w-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center
            hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          <svg className="h-5 w-5 rotate-90" fill="currentColor" viewBox="0 0 24 24">
            <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" />
          </svg>
        </button>
      </div>
    </div>
  );
}
