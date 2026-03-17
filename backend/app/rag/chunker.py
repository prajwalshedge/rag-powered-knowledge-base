"""
rag/chunker.py

Splits parsed document pages into overlapping token-based chunks.

Strategy:
  - Sentence-boundary aware: never cuts mid-sentence
  - Sliding window with configurable size and overlap
  - Each chunk carries source metadata (page_number, chunk_index)
    so the RAG pipeline can cite exact locations
"""

import re
from dataclasses import dataclass
import tiktoken
from app.rag.parser import ParsedDocument, ParsedPage

CHUNK_SIZE = 512        # max tokens per chunk
CHUNK_OVERLAP = 50      # tokens shared between consecutive chunks
ENCODING = "cl100k_base"  # matches text-embedding-3-small tokenizer


@dataclass
class TextChunk:
    """A single chunk ready for embedding."""
    chunk_index: int       # global index across the whole document
    page_number: int       # source page this chunk came from
    text: str
    token_count: int


def chunk_document(doc: ParsedDocument) -> list[TextChunk]:
    """
    Main entry point. Chunks all pages of a ParsedDocument.
    Returns a flat list of TextChunk objects with source metadata.
    """
    enc = tiktoken.get_encoding(ENCODING)
    all_chunks: list[TextChunk] = []
    global_index = 0

    for page in doc.pages:
        if not page.text.strip():
            continue
        page_chunks = _chunk_page(page, enc, global_index)
        all_chunks.extend(page_chunks)
        global_index += len(page_chunks)

    return all_chunks


def _chunk_page(page: ParsedPage, enc: tiktoken.Encoding, start_index: int) -> list[TextChunk]:
    """
    Chunk a single page using a sliding token window.
    Splits text into sentences first to avoid cutting mid-sentence.
    """
    sentences = _split_sentences(page.text)
    chunks: list[TextChunk] = []
    current_sentences: list[str] = []
    current_tokens: list[int] = []
    chunk_index = start_index

    for sentence in sentences:
        sentence_tokens = enc.encode(sentence)

        # If adding this sentence exceeds chunk size, flush current buffer
        if current_tokens and len(current_tokens) + len(sentence_tokens) > CHUNK_SIZE:
            chunk_text = " ".join(current_sentences)
            chunks.append(TextChunk(
                chunk_index=chunk_index,
                page_number=page.page_number,
                text=chunk_text,
                token_count=len(current_tokens),
            ))
            chunk_index += 1

            # Keep overlap: retain sentences from the tail of the current buffer
            current_sentences, current_tokens = _apply_overlap(
                current_sentences, enc, CHUNK_OVERLAP
            )

        # Handle sentence longer than CHUNK_SIZE on its own — hard split by tokens
        if len(sentence_tokens) > CHUNK_SIZE:
            hard_chunks = _hard_split(sentence, sentence_tokens, enc, chunk_index, page.page_number)
            chunks.extend(hard_chunks)
            chunk_index += len(hard_chunks)
            current_sentences = []
            current_tokens = []
            continue

        current_sentences.append(sentence)
        current_tokens.extend(sentence_tokens)

    # Flush remaining sentences
    if current_sentences:
        chunk_text = " ".join(current_sentences)
        chunks.append(TextChunk(
            chunk_index=chunk_index,
            page_number=page.page_number,
            text=chunk_text,
            token_count=len(current_tokens),
        ))

    return chunks


def _split_sentences(text: str) -> list[str]:
    """
    Naive but effective sentence splitter.
    Splits on '. ', '! ', '? ' while preserving the delimiter.
    """
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    return [p.strip() for p in parts if p.strip()]


def _apply_overlap(
    sentences: list[str],
    enc: tiktoken.Encoding,
    overlap_tokens: int,
) -> tuple[list[str], list[int]]:
    """
    Retain sentences from the end of the buffer until we have ~overlap_tokens.
    This ensures continuity between consecutive chunks.
    """
    retained_sentences: list[str] = []
    retained_tokens: list[int] = []

    for sentence in reversed(sentences):
        tokens = enc.encode(sentence)
        if len(retained_tokens) + len(tokens) > overlap_tokens:
            break
        retained_sentences.insert(0, sentence)
        retained_tokens = enc.encode(" ".join(retained_sentences))

    return retained_sentences, retained_tokens


def _hard_split(
    sentence: str,
    tokens: list[int],
    enc: tiktoken.Encoding,
    start_index: int,
    page_number: int,
) -> list[TextChunk]:
    """
    Force-split a single oversized sentence into CHUNK_SIZE token windows.
    Used only when a sentence exceeds the chunk size limit.
    """
    chunks = []
    idx = start_index
    pos = 0

    while pos < len(tokens):
        end = min(pos + CHUNK_SIZE, len(tokens))
        chunk_tokens = tokens[pos:end]
        chunk_text = enc.decode(chunk_tokens)
        chunks.append(TextChunk(
            chunk_index=idx,
            page_number=page_number,
            text=chunk_text,
            token_count=len(chunk_tokens),
        ))
        idx += 1
        pos += CHUNK_SIZE - CHUNK_OVERLAP

    return chunks
