/**
 * components/MessageBubble.jsx
 *
 * Renders a single chat message.
 * Assistant messages are rendered as Markdown.
 * Shows a blinking cursor while the assistant is streaming.
 */

"use client";

import ReactMarkdown from "react-markdown";

export default function MessageBubble({ message, isStreaming = false }) {
  const isUser = message.role === "user";

  return (
    <div className={`flex gap-3 ${isUser ? "flex-row-reverse" : "flex-row"}`}>
      {/* Avatar */}
      <div className={`flex-shrink-0 h-8 w-8 rounded-full flex items-center justify-center text-sm font-bold
        ${isUser ? "bg-indigo-600 text-white" : "bg-gray-200 text-gray-600"}`}>
        {isUser ? "U" : "AI"}
      </div>

      {/* Bubble */}
      <div
        className={`max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed
          ${isUser
            ? "bg-indigo-600 text-white rounded-tr-sm"
            : "bg-white border border-gray-200 text-gray-800 rounded-tl-sm shadow-sm"
          }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <div className="prose prose-sm max-w-none prose-p:my-1 prose-pre:bg-gray-100 prose-code:text-indigo-600">
            <ReactMarkdown>{message.content}</ReactMarkdown>
            {/* Blinking cursor while streaming */}
            {isStreaming && (
              <span className="inline-block w-2 h-4 bg-gray-500 ml-0.5 animate-pulse rounded-sm" />
            )}
          </div>
        )}
      </div>
    </div>
  );
}
