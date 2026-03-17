"""
models/chat.py

ChatSession and ChatMessage ORM models.

ChatMessage carries observability fields (latency, token count, retrieval score)
so you can build dashboards on query quality and cost without external tooling.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, ForeignKey, ARRAY, Integer, Float
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id:         Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id:    Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title:      Mapped[str]       = mapped_column(String(255), default="New Chat")
    created_at: Mapped[datetime]  = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime]  = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    owner:    Mapped["User"]             = relationship(back_populates="chat_sessions")
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id:         Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_sessions.id"), nullable=False, index=True)
    role:       Mapped[str]       = mapped_column(String(20), nullable=False)   # user | assistant | system
    content:    Mapped[str]       = mapped_column(Text, nullable=False)

    # ── Source citations ──────────────────────────────────────────────
    # UUIDs of document_chunks used to generate this response
    source_chunk_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(PG_UUID(as_uuid=True)), nullable=True
    )

    # ── Observability ─────────────────────────────────────────────────
    # Populated only for assistant messages
    token_count:      Mapped[int | None]   = mapped_column(Integer, nullable=True)
    latency_ms:       Mapped[int | None]   = mapped_column(Integer, nullable=True)
    retrieval_score:  Mapped[float | None] = mapped_column(Float,   nullable=True)  # best chunk score
    model_name:       Mapped[str | None]   = mapped_column(String(50), nullable=True)
    chunks_retrieved: Mapped[int | None]   = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    session: Mapped["ChatSession"] = relationship(back_populates="messages")
