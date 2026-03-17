/**
 * components/ChatWindow.jsx
 *
 * Scrollable message list. Shows:
 *  - Past messages (from store)
 *  - A live streaming bubble while the assistant is responding
 *  - Empty state when no messages exist
 */

"use client";

import { useEffect, useRef } from "react";
import MessageBubble from "@/components/MessageBubble";
import Spinner from "@/components/ui/Spinner";

export default function ChatWindow({ messages = [], streaming, streamingContent }) {
  const bottomRef = useRef(null);

  // Auto-scroll to bottom on new messages or streaming tokens
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent]);

  if (!messages.length && !streaming) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center text-gray-400 gap-2">
        <svg className="h-12 w-12 text-gray-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
            d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
        </svg>
        <p className="text-sm">Ask anything about your documents</p>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 flex flex-col gap-4">
      {messages.map((msg) => (
        <MessageBubble key={msg.id} message={msg} />
      ))}

      {/* Live streaming bubble */}
      {streaming && streamingContent && (
        <MessageBubble
          message={{ role: "assistant", content: streamingContent }}
          isStreaming
        />
      )}

      {/* Thinking indicator before first token arrives */}
      {streaming && !streamingContent && (
        <div className="flex gap-3">
          <div className="h-8 w-8 rounded-full bg-gray-200 flex items-center justify-center text-sm font-bold text-gray-600">
            AI
          </div>
          <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm">
            <Spinner size="sm" />
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
