"use client";

import { useState, useEffect } from "react";
import { documentsApi } from "@/services/api";
import DocumentUploader from "@/components/DocumentUploader";
import DocumentList from "@/components/DocumentList";
import Spinner from "@/components/ui/Spinner";

export default function DashboardPage() {
  const [documents, setDocuments] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchDocs = async () => {
    try {
      const data = await documentsApi.list();
      setDocuments(data.documents ?? []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDocs();
    // Poll every 5s to pick up status changes (pending → processing → ready)
    const interval = setInterval(fetchDocs, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleUploaded = (doc) => {
    setDocuments((prev) => [doc, ...prev]);
  };

  const handleDeleted = (docId) => {
    setDocuments((prev) => prev.filter((d) => d.id !== docId));
    setSelectedIds((prev) => prev.filter((id) => id !== docId));
  };

  const toggleSelect = (docId) => {
    setSelectedIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  };

  return (
    <div className="flex-1 overflow-y-auto p-8 max-w-3xl mx-auto w-full">
      {/* Header */}
      <div className="mb-8">
        <h2 className="text-2xl font-bold text-gray-900">Documents</h2>
        <p className="text-gray-500 text-sm mt-1">
          Upload documents to chat with them. Select documents to scope your chat queries.
        </p>
      </div>

      {/* Uploader */}
      <div className="mb-8">
        <DocumentUploader onUploaded={handleUploaded} />
      </div>

      {/* Document list */}
      <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold text-gray-700">
            Your documents ({documents.length})
          </h3>
          {selectedIds.length > 0 && (
            <span className="text-xs text-indigo-600 font-medium">
              {selectedIds.length} selected for chat
            </span>
          )}
        </div>

        {loading ? (
          <div className="flex justify-center py-8">
            <Spinner />
          </div>
        ) : (
          <DocumentList
            documents={documents}
            selectedIds={selectedIds}
            onToggle={toggleSelect}
            onDeleted={handleDeleted}
          />
        )}
      </div>
    </div>
  );
}
