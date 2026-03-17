"""
api/v1/routers/chat.py

Chat endpoints. Streaming uses Server-Sent Events (SSE).

SSE error handling:
  - If an AppException is raised during streaming, we emit a structured
    error event before closing the stream so the client knows what happened.
  - Format: "event: error\ndata: {json}\n\n"
"""

import json
import logging
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatHistoryResponse,
    ChatSessionCreate,
    ChatSessionResponse,
    MessageRequest,
    MessageResponse,
)
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/sessions", response_model=ChatSessionResponse, status_code=201)
async def create_session(
    body:         ChatSessionCreate,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    session = await ChatService.create_session(db, current_user.id, body.title)
    return session


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_sessions(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    return await ChatService.list_sessions(db, current_user.id)


@router.get("/sessions/{session_id}/messages", response_model=ChatHistoryResponse)
async def get_history(
    session_id:   uuid.UUID,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    session = await ChatService.get_history(db, current_user.id, session_id)
    return ChatHistoryResponse(session=session, messages=session.messages)


@router.post("/sessions/{session_id}/message")
async def send_message(
    session_id:   uuid.UUID,
    body:         MessageRequest,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    """
    Stream the RAG-generated assistant response via SSE.

    SSE event types:
      data:        — a text token
      event: error — a JSON error object
      data: [DONE] — stream complete
    """
    async def event_generator():
        try:
            async for token in ChatService.stream_response(
                db, current_user.id, session_id, body.content, body.document_ids
            ):
                # Escape newlines so each SSE message stays on one logical line
                safe_token = token.replace("\n", "\\n")
                yield f"data: {safe_token}\n\n"

            yield "data: [DONE]\n\n"

        except AppException as exc:
            logger.warning(
                "AppException during SSE stream: %s — %s",
                exc.error_code, exc.message,
            )
            error_payload = json.dumps({"error": exc.error_code, "message": exc.message})
            yield f"event: error\ndata: {error_payload}\n\n"

        except Exception:
            logger.exception("Unexpected error during SSE stream for session %s", session_id)
            error_payload = json.dumps({
                "error":   "STREAM_ERROR",
                "message": "An unexpected error interrupted the response.",
            })
            yield f"event: error\ndata: {error_payload}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":     "no-cache",
            "X-Accel-Buffering": "no",   # disable Nginx buffering for SSE
        },
    )


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(
    session_id:   uuid.UUID,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    await ChatService.delete_session(db, current_user.id, session_id)
