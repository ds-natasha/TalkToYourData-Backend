from utils.text_splitter import split_text_into_chunks, safe_chunks
from services.db_service import get_context_by_sql_id, get_metadata_details
from services.audio_processor import clean_metadata
from services.chromadb import ChromaDBService
from sqlalchemy.orm import Session
import re
from services.transcript import get_transcript

def store_transcript_embedding_only(sql_id: int, db: Session) -> str:
    print("Storing context embedding...")

    chroma = ChromaDBService()
    existing = chroma.collection.get(where={"episode_id": sql_id})
    if existing["ids"]:
        return "Already processed"

    print("Fetching context and metadata from DB...")
    context_data = get_context_by_sql_id(db, sql_id)
    if not context_data:
        return "No context found for given sql_id"

    content_type = context_data.get("content_type")
    # context = context_data.get("transcript")
    context = get_transcript(context_data)

    # print(f"Context: {context_data}")

    if not context or not context.strip():
        return "Context is empty"

    metadata = get_metadata_details(db, sql_id)
    serialized_metadata = clean_metadata(metadata)

    print(f"Storing content_type={content_type} into ChromaDB")

    if content_type == 3:
        print("Storing PDF...")
        # Page-wise storage for PDFs
        # Split pages based on markers like [Page 0], [Page 1], etc.
        pages = re.split(r"\[Page\s+\d+\]", context)

        # The first split item may be empty if transcript starts with [Page 0]
        pages = [p.strip() for p in pages if p.strip()]

        for page_index, page_text in enumerate(pages):
            print(f"Storing page {page_index}: ", page_text[:200])  # preview for sanity
            chunks = safe_chunks(page_text, chunk_size=500, overlap=50)

            for j, chunk in enumerate(chunks):
                if len(chunk) > 3000:
                    chunk = chunk[:3000]
                print(f"Chunk {j} length: {len(chunk)}")
                chroma.add(
                    doc_id=f"{sql_id}_p{page_index}_c{j}",
                    text=chunk.strip(),
                    metadata=serialized_metadata
                )
        print("PDF storage complete.")
    else:
        # Chunk large transcript for audio/video
        chunks = safe_chunks(context, chunk_size=3000, overlap=100)
        print("Storing chunks...")
        for i, chunk in enumerate(chunks):
            if len(chunk) > 3000:
                    chunk = chunk[:3000]
            print(f"Chunk {i} length: {len(chunk)}")
            chroma.add(
                doc_id=f"{sql_id}_chunk_{i}",
                text=chunk.strip(),
                metadata=serialized_metadata
            )

    print("Embedding storage complete.")
    return "Embedding stored successfully"
