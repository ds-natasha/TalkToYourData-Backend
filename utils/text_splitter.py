import re
from typing import List

def split_text_into_chunks(text: str, chunk_size: int = 1000, overlap: int = 100) -> List[str]:
    """
    Splits a long text into overlapping chunks for better embedding and retrieval.
    """
    sentences = re.split(r'(?<=[.!?]) +', text)
    chunks = []
    current_chunk = []

    total_length = 0
    for sentence in sentences:
        current_chunk.append(sentence)
        total_length += len(sentence)

        if total_length >= chunk_size:
            chunk_text = ' '.join(current_chunk).strip()
            chunks.append(chunk_text)

            # Start next chunk with overlap
            overlap_text = chunk_text[-overlap:] if overlap else ''
            current_chunk = [overlap_text] if overlap_text else []
            total_length = len(overlap_text)

    if current_chunk:
        chunks.append(' '.join(current_chunk).strip())

    return chunks

MAX_EMBEDDING_CHARS = 3000

def safe_chunks(text, chunk_size=MAX_EMBEDDING_CHARS, overlap=50):
    chunks = []
    while len(text) > chunk_size:
        split_pos = text.rfind(".", 0, chunk_size)
        if split_pos == -1:
            split_pos = chunk_size
        chunk = text[:split_pos].strip()
        chunks.append(chunk)
        text = text[split_pos - overlap:].strip()
    chunks.append(text)
    return chunks

