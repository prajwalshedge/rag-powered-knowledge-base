/**
 * components/DocumentList.jsx
 *
 * Displays the user's uploaded documents with status badges.
 * Allows selecting documents to scope RAG queries and deleting documents.
 */

"use client";

import { documentsApi } from "@/services/api";
import Button from "@/components/ui/Button";

const STATUS_STYLES = {
  pending:    "bg-yellow-100 text-yellow-700",
  processing: "bg-blue-100 text-blue-700",
  ready:      "bg-green-100 text-green-700",
  failed:     "bg-red-100 text-red-700",
};

const FILE_ICONS = {
  pdf:  "📄",
  docx: "📝",
  txt:  "📃",
};

export default function DocumentList({ documents, selectedIds, onToggle, onDeleted }) {
  const handleDelete = async (docId) => {
    if (!confirm("Delete this document? This cannot be undone.")) return;
    try {
      await documentsApi.delete(docId);
      onDeleted?.(docId);
    } catch {
      alert("Failed to delete document.");
    }
  };

  if (!documents.length) {
    return (
      <div className="text-center py-12 text-gray-400">
        <p className="text-sm">No documents yet. Upload one to get started.</p>
      </div>
    );
  }

  return (
    <ul className="divide-y divide-gray-100">
      {documents.map((doc) => {
        const isSelected = selectedIds?.includes(doc.id);
        return (
          <li
            key={doc.id}
            className={`flex items-center gap-3 py-3 px-2 rounded-lg transition-colors cursor-pointer
              ${isSelected ? "bg-indigo-50" : "hover:bg-gray-50"}`}
            onClick={() => onToggle?.(doc.id)}
          >
            {/* Checkbox */}
            <input
              type="checkbox"
              checked={!!isSelected}
              onChange={() => onToggle?.(doc.id)}
              onClick={(e) => e.stopPropagation()}
              className="h-4 w-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
            />

            {/* File icon */}
            <span className="text-xl">{FILE_ICONS[doc.file_type] ?? "📁"}</span>

            {/* Name + meta */}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-gray-800 truncate">{doc.filename}</p>
              <p className="text-xs text-gray-400">
                {(doc.file_size / 1024).toFixed(1)} KB ·{" "}
                {new Date(doc.created_at).toLocaleDateString()}
              </p>
            </div>

            {/* Status badge */}
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${STATUS_STYLES[doc.status] ?? ""}`}>
              {doc.status}
            </span>

            {/* Delete */}
            <Button
              variant="ghost"
              className="text-gray-400 hover:text-red-500 p-1"
              onClick={(e) => { e.stopPropagation(); handleDelete(doc.id); }}
            >
              <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
            </Button>
          </li>
        );
      })}
    </ul>
  );
}
