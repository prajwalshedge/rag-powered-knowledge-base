"""
services/document_service.py

Handles document upload, background ingestion, listing, and deletion.

Ingestion pipeline:
  upload → save to disk → parse → chunk → embed → store in FAISS + PostgreSQL
"""

import os
import uuid
import logging
import aiofiles
from fastapi import UploadFile, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.document import Document, DocumentChunk, DocumentStatus
from app.core.config import get_settings
from app.core.exceptions import NotFoundException, ForbiddenException, UnprocessableException
from app.rag.parser import parse_file
from app.rag.chunker import chunk_document
from app.services.embedding_service import embedding_service
from app.services.vector_store_service import vector_store_service

logger = logging.getLogger(__name__)
settings = get_settings()

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentService:

    # ------------------------------------------------------------------
    # Upload — saves file and queues ingestion as a background task
    # ------------------------------------------------------------------

    @staticmethod
    async def upload(
        db: AsyncSession,
        user_id: uuid.UUID,
        file: UploadFile,
        background_tasks: BackgroundTasks,
    ) -> Document:
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise UnprocessableException

        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        file_id = uuid.uuid4()
        storage_path = f"{settings.UPLOAD_DIR}/{file_id}{ext}"

        # Stream file bytes to disk
        async with aiofiles.open(storage_path, "wb") as out:
            content = await file.read()
            await out.write(content)

        doc = Document(
            user_id=user_id,
            filename=file.filename,
            file_type=ext.lstrip("."),
            file_size=len(content),
            storage_path=storage_path,
            status=DocumentStatus.PENDING,
        )
        db.add(doc)
        await db.flush()   # get doc.id before returning

        # Ingestion runs in the background — upload returns 202 immediately
        background_tasks.add_task(DocumentService._ingest, doc.id, storage_path)
        logger.info("Document %s queued for ingestion", doc.id)
        return doc

    # ------------------------------------------------------------------
    # Ingestion — parse → chunk → embed → store
    # ------------------------------------------------------------------

    @staticmethod
    async def _ingest(doc_id: uuid.UUID, storage_path: str) -> None:
        """
        Background task: full ingestion pipeline for one document.
        Opens its own DB session since background tasks run outside the
        request lifecycle.
        """
        from app.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            try:
                # Mark as processing
                await _update_status(db, doc_id, DocumentStatus.PROCESSING)

                # ── Step 1: Parse ──────────────────────────────────────
                parsed_doc = parse_file(storage_path)
                logger.info("Parsed %s — %d pages, %d chars",
                            storage_path, len(parsed_doc.pages), parsed_doc.total_chars)

                # ── Step 2: Chunk ──────────────────────────────────────
                chunks = chunk_document(parsed_doc)
                logger.info("Chunked into %d chunks", len(chunks))

                if not chunks:
                    raise ValueError("Document produced zero chunks after parsing")

                # ── Step 3: Embed ──────────────────────────────────────
                texts = [c.text for c in chunks]
                vectors = await embedding_service.embed_documents(texts)
                logger.info("Generated %d embeddings", len(vectors))

                # ── Step 4: Store in FAISS ─────────────────────────────
                chunk_indices = [c.chunk_index for c in chunks]
                faiss_indices = vector_store_service.add_chunks(doc_id, vectors, chunk_indices)

                # ── Step 5: Persist chunks to PostgreSQL ───────────────
                db_chunks = [
                    DocumentChunk(
                        document_id=doc_id,
                        chunk_index=chunks[i].chunk_index,
                        chunk_text=chunks[i].text,
                        token_count=chunks[i].token_count,
                        page_number=chunks[i].page_number,
                        faiss_index=faiss_indices[i],
                    )
                    for i in range(len(chunks))
                ]
                db.add_all(db_chunks)
                await _update_status(db, doc_id, DocumentStatus.READY)
                await db.commit()
                logger.info("Document %s ingestion complete (%d chunks)", doc_id, len(chunks))

            except Exception as exc:
                logger.exception("Ingestion failed for document %s: %s", doc_id, exc)
                await _update_status(db, doc_id, DocumentStatus.FAILED)
                await db.commit()

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    @staticmethod
    async def list_documents(db: AsyncSession, user_id: uuid.UUID) -> list[Document]:
        result = await db.execute(select(Document).where(Document.user_id == user_id))
        return result.scalars().all()

    @staticmethod
    async def get_document(db: AsyncSession, user_id: uuid.UUID, doc_id: uuid.UUID) -> Document:
        doc = await db.get(Document, doc_id)
        if not doc:
            raise NotFoundException
        if doc.user_id != user_id:
            raise ForbiddenException
        return doc

    @staticmethod
    async def delete(db: AsyncSession, user_id: uuid.UUID, doc_id: uuid.UUID) -> None:
        doc = await db.get(Document, doc_id)
        if not doc:
            raise NotFoundException
        if doc.user_id != user_id:
            raise ForbiddenException

        # Remove vectors from FAISS
        vector_store_service.delete_document(doc_id)

        # Remove file from disk
        if os.path.exists(doc.storage_path):
            os.remove(doc.storage_path)

        await db.delete(doc)
        logger.info("Document %s deleted", doc_id)


# ------------------------------------------------------------------
# Helper
# ------------------------------------------------------------------

async def _update_status(db: AsyncSession, doc_id: uuid.UUID, status: DocumentStatus) -> None:
    await db.execute(
        Document.__table__.update()
        .where(Document.id == doc_id)
        .values(status=status)
    )
