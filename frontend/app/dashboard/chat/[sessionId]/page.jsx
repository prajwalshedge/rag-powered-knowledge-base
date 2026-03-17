"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { documentsApi, chatApi } from "@/services/api";
import useChatStore from "@/store/chatStore";
import ChatWindow from "@/components/ChatWindow";
import ChatInput from "@/components/ChatInput";
import DocumentList from "@/components/DocumentList";
import Spinner from "@/components/ui/Spinner";

export default function ChatPage() {
  const { sessionId } = useParams();
  const { sessionData, fetchHistory, addUserMessage, appendStreamToken, finaliseStream } = useChatStore();

  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [showDocPanel, setShowDocPanel] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const session = sessionData[sessionId];
  const messages = session?.messages ?? [];
  const streaming = session?.streaming ?? false;
  const streamingContent = session?.streamingContent ?? "";

  // Load history and documents on mount / session change
  useEffect(() => {
    setLoadingHistory(true);
    Promise.all([
      fetchHistory(sessionId),
      documentsApi.list().then((d) => setDocuments(d.documents ?? [])),
    ]).finally(() => setLoadingHistory(false));
  }, [sessionId]);

  const toggleDoc = (docId) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  };

  const handleSend = async (content) => {
    if (streaming) return;

    // Optimistically add user message
    addUserMessage(sessionId, content);

    // Stream the RAG response
    await chatApi.streamMessage(
      sessionId,
      content,
      selectedDocIds.length ? selectedDocIds : null,
      (token) => appendStreamToken(sessionId, token),
      () => finaliseStream(sessionId),
      (err) => {
        console.error("Stream error:", err);
        finaliseStream(sessionId);
      }
    );
  };

  if (loadingHistory) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  return (
    <div className="flex flex-1 overflow-hidden">
      {/* Chat area */}
      <div className="flex flex-col flex-1 overflow-hidden">
        {/* Toolbar */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 bg-white">
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold text-gray-800">Chat</h2>
            {selectedDocIds.length > 0 && (
              <span className="text-xs bg-indigo-100 text-indigo-700 px-2 py-0.5 rounded-full font-medium">
                {selectedDocIds.length} doc{selectedDocIds.length > 1 ? "s" : ""} scoped
              </span>
            )}
          </div>
          <button
            onClick={() => setShowDocPanel((v) => !v)}
            className="text-sm text-gray-500 hover:text-indigo-600 flex items-center gap-1 transition-colors"
          >
            <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            {showDocPanel ? "Hide docs" : "Scope docs"}
          </button>
        </div>

        <ChatWindow messages={messages} streaming={streaming} streamingContent={streamingContent} />
        <ChatInput onSend={handleSend} disabled={streaming} />
      </div>

      {/* Document scope panel */}
      {showDocPanel && (
        <aside className="w-72 border-l border-gray-200 bg-white flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-200">
            <h3 className="text-sm font-semibold text-gray-700">Scope to documents</h3>
            <p className="text-xs text-gray-400 mt-0.5">
              Select documents to limit the search context. Leave empty to search all.
            </p>
          </div>
          <div className="flex-1 overflow-y-auto px-3 py-2">
            <DocumentList
              documents={documents.filter((d) => d.status === "ready")}
              selectedIds={selectedDocIds}
              onToggle={toggleDoc}
            />
          </div>
        </aside>
      )}
    </div>
  );
}
