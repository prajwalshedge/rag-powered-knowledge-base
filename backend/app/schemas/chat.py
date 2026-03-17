"""
schemas/chat.py

Pydantic request/response schemas for chat endpoints.
Includes input validation and observability fields on responses.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
import uuid

from pydantic import BaseModel, Field, field_validator


# ── Sessions ──────────────────────────────────────────────────────────────────

class ChatSessionCreate(BaseModel):
    title: Annotated[str, Field(default="New Chat", max_length=100, strip_whitespace=True)]


class ChatSessionResponse(BaseModel):
    id:         uuid.UUID
    title:      str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Messages ──────────────────────────────────────────────────────────────────

class MessageRequest(BaseModel):
    content: Annotated[str, Field(min_length=1, max_length=4000, strip_whitespace=True)]
    document_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Scope RAG retrieval to specific document IDs. Null = search all.",
    )

    @field_validator("document_ids")
    @classmethod
    def limit_doc_ids(cls, v: list[uuid.UUID] | None) -> list[uuid.UUID] | None:
        if v is not None and len(v) > 20:
            raise ValueError("Cannot scope to more than 20 documents at once.")
        return v


class MessageResponse(BaseModel):
    id:               uuid.UUID
    role:             str
    content:          str
    source_chunk_ids: list[uuid.UUID] | None = None
    # Observability — only populated for assistant messages
    token_count:      int | None = None
    latency_ms:       int | None = None
    retrieval_score:  float | None = None
    model_name:       str | None = None
    chunks_retrieved: int | None = None
    created_at:       datetime

    model_config = {"from_attributes": True}


class ChatHistoryResponse(BaseModel):
    session:  ChatSessionResponse
    messages: list[MessageResponse]
