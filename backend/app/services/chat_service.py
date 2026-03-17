"""
services/chat_service.py

Manages chat sessions and message history.
Delegates all RAG generation to rag_service.

Production additions:
  - Auto-generates a meaningful session title from the first user message
  - Touches session.updated_at on every new message (for recency sorting)
  - Input length validation before hitting the LLM
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator

from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import get_settings
from app.core.exceptions import NotFoundException, PermissionDeniedError, ValidationError
from app.models.chat import ChatSession, ChatMessage
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)
settings = get_settings()

MAX_MESSAGE_LENGTH = 4000   # characters — hard cap before any LLM call

TITLE_PROMPT = """\
Generate a short, descriptive title (max 6 words) for a chat session that starts with this message.
Output ONLY the title, no quotes, no punctuation at the end.

Message: {message}
"""


class ChatService:

    # ------------------------------------------------------------------
    # Session management
    # ------------------------------------------------------------------

    @staticmethod
    async def create_session(db: AsyncSession, user_id: uuid.UUID, title: str) -> ChatSession:
        session = ChatSession(user_id=user_id, title=title)
        db.add(session)
        await db.flush()
        return session

    @staticmethod
    async def list_sessions(db: AsyncSession, user_id: uuid.UUID) -> list[ChatSession]:
        result = await db.execute(
            select(ChatSession)
            .where(ChatSession.user_id == user_id)
            .order_by(ChatSession.updated_at.desc())
        )
        return result.scalars().all()

    @staticmethod
    async def get_history(db: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID) -> ChatSession:
        session = await db.get(ChatSession, session_id)
        if not session:
            raise NotFoundException
        if session.user_id != user_id:
            raise PermissionDeniedError
        return session

    @staticmethod
    async def delete_session(db: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        session = await db.get(ChatSession, session_id)
        if not session:
            raise NotFoundException
        if session.user_id != user_id:
            raise PermissionDeniedError
        await db.delete(session)

    # ------------------------------------------------------------------
    # Message — delegates to RAGService for generation
    # ------------------------------------------------------------------

    @staticmethod
    async def stream_response(
        db:           AsyncSession,
        user_id:      uuid.UUID,
        session_id:   uuid.UUID,
        content:      str,
        document_ids: list[uuid.UUID] | None,
    ) -> AsyncGenerator[str, None]:
        """
        Validate → persist user message → auto-title → stream RAG response.
        """
        # ── Validate ───────────────────────────────────────────────────
        content = content.strip()
        if not content:
            raise ValidationError("Message cannot be empty.")
        if len(content) > MAX_MESSAGE_LENGTH:
            raise ValidationError(
                f"Message exceeds maximum length of {MAX_MESSAGE_LENGTH} characters."
            )

        # ── Auth check ─────────────────────────────────────────────────
        session = await db.get(ChatSession, session_id)
        if not session:
            raise NotFoundException
        if session.user_id != user_id:
            raise PermissionDeniedError

        # ── Persist user message ───────────────────────────────────────
        db.add(ChatMessage(session_id=session_id, role="user", content=content))

        # ── Touch updated_at for recency sorting ──────────────────────
        session.updated_at = datetime.now(timezone.utc)
        await db.flush()

        # ── Auto-generate title on first message ──────────────────────
        if session.title == "New Chat":
            await ChatService._auto_title(db, session, content)

        # ── Stream RAG response ────────────────────────────────────────
        async for token in rag_service.stream(db, session_id, content, doc_ids=document_ids):
            yield token

    # ------------------------------------------------------------------
    # Auto-title
    # ------------------------------------------------------------------

    @staticmethod
    async def _auto_title(db: AsyncSession, session: ChatSession, first_message: str) -> None:
        """
        Generate a short descriptive title from the first user message.
        Uses gpt-4o-mini for speed and cost efficiency.
        Silently skips on any error — title is cosmetic, not critical.
        """
        try:
            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": TITLE_PROMPT.format(message=first_message[:500])}],
                temperature=0.3,
                max_tokens=20,
            )
            title = response.choices[0].message.content.strip()
            if title:
                session.title = title[:100]   # enforce DB column limit
                logger.debug("Auto-titled session %s: %r", session.id, title)
        except Exception as e:
            logger.warning("Auto-title failed for session %s: %s", session.id, e)
