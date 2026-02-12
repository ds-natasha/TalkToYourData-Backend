import os
import uuid
import shutil
import tempfile
from pydub import AudioSegment
from sqlalchemy.orm import Session
import datetime
from services.db_service import get_metadata_details
from openai import OpenAI
from dotenv import load_dotenv
from services.chromadb import ChromaDBService
from services.rag.llm import llm 
from langchain_core.messages import HumanMessage
from faster_whisper import WhisperModel


from services.aws_downloader import download_s3_file_to_temp

load_dotenv()

# OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
# client = OpenAI(api_key=OPENAI_API_KEY)

CHUNK_DURATION_MS = 60 * 100  # 1 minute
whisper_model = WhisperModel(
    "medium",        # base / small / medium / large-v3
    device="cpu",    # "cuda" if GPU available
    compute_type="int8"
)

def extract_transcript_chunks(audio_path: str) -> list[str]:
    """
    1. Load MP3
    2. Chunk into 1-min pieces
    3. Transcribe each with Whisper
    """
    audio = AudioSegment.from_file(audio_path)
    transcripts = []
    chunk_count = len(audio) // CHUNK_DURATION_MS + 1

    for i in range(chunk_count):
        start = i * CHUNK_DURATION_MS
        end = start + CHUNK_DURATION_MS
        chunk = audio[start:end]

        chunk_path = os.path.join(tempfile.gettempdir(), f"chunk_{uuid.uuid4()}.mp3")
        chunk.export(chunk_path, format="mp3")

        segments, _ = whisper_model.transcribe(
            chunk_path,
            beam_size=5,
            vad_filter=True
        )

        chunk_text = " ".join(segment.text for segment in segments)
        transcripts.append(chunk_text)
        # with open(chunk_path, "rb") as f:
        #     response = client.audio.transcriptions.create(
        #         model="whisper-1",
        #         file=f
        #     )

        # transcripts.append(response.text)
        os.remove(chunk_path)

    return transcripts


def enhance_transcript(text: str) -> str:
    prompt = f"""
    You are a transcript cleaner.

    Please lightly enhance the transcript below **without changing the original meaning or wording significantly**.

    Your task:
    - Remove filler words like "um", "uh", "you know", "like", "I mean", etc.
    - Fix obvious grammar errors (e.g., missing punctuation, capitalization).
    - Keep sentence structure and original vocabulary as intact as possible.
    - Do NOT rephrase or rewrite—only clean lightly.

    Transcript:
    {text}
    """
    response = llm.invoke(
        [HumanMessage(content=prompt)]
    )

    return response.content

    # response = client.chat.completions.create(
    #     model="gpt-4.1",
    #     messages=[{"role": "user", "content": prompt}]
    # )

    # return response.choices[0].message.content


def process_audio_and_generate_final_transcript(s3_key: str, sql_id: int, content_type: int) -> str:
    print("Processing audio...")
    chroma = ChromaDBService()
    existing = chroma.collection.get(where={"sql_id": sql_id})

    if existing["ids"]:
        return "Already processed"

    print("Downloading audio...")
    audio_path = download_s3_file_to_temp(s3_key)

    try:
        print("Transcribing audio...")
        raw_chunks = extract_transcript_chunks(audio_path)
        print("Enhancing transcript...")
        enhanced = [enhance_transcript(chunk) for chunk in raw_chunks]
        print("Combining transcript...")
        final_transcript = "\n".join(enhanced)

        # Save final transcript into ChromaDB
        print("Saving final transcript...")
        chroma.add(
            doc_id=f"{sql_id}_final_transcript",
            text=final_transcript,
            metadata={
                "sql_id": sql_id,
                "content_type": content_type,
                "source": s3_key
            }
        )
        print("Done!")
        return final_transcript

    finally:
        if os.path.exists(audio_path):
            os.remove(audio_path)

def clean_metadata(metadata: dict) -> dict:
    """
    Ensures all metadata values are valid for ChromaDB.
    - Converts datetime to ISO strings
    - Converts None to string "null"
    - Converts lists to comma-separated strings
    - Converts dicts to JSON strings
    """
    from datetime import datetime, date
    import json

    cleaned = {}
    for key, value in metadata.items():
        if isinstance(value, (datetime, date)):
            cleaned[key] = value.isoformat()
        elif isinstance(value, (str, int, float, bool)):
            cleaned[key] = value
        elif value is None:
            cleaned[key] = "null"
        elif isinstance(value, list):
            cleaned[key] = ",".join(map(str, value))
        elif isinstance(value, dict):
            cleaned[key] = json.dumps(value)
        else:
            cleaned[key] = str(value)
    return cleaned

def update_metadata_only(sql_id: int, db: Session) -> str:
    print("Updating metadata for transcript embeddings...")
    chroma = ChromaDBService()

    # Step 1: Fetch existing documents
    print("Fetching existing embeddings...")
    existing = chroma.collection.get(where={"episode_id": sql_id}, include=["documents"])
    if not existing["ids"]:
        return "No existing embeddings found for the given sql_id"

    # Step 2: Fetch updated metadata from the database
    print("Fetching updated metadata from DB...")
    metadata = get_metadata_details(db, sql_id)
    if metadata is None:
        return "No metadata found in DB for the given sql_id"

    serialized_metadata = clean_metadata(metadata)

    # Step 3: Delete old documents
    print(f"Deleting {len(existing['ids'])} old documents...")
    chroma.collection.delete(ids=existing["ids"])

    # Step 4: Re-insert documents with the same text and updated metadata
    print("Re-inserting documents with updated metadata...")
    for doc_id, text in zip(existing["ids"], existing["documents"]):
        chroma.add(
            doc_id=doc_id,
            text=text,
            metadata=serialized_metadata
        )

    print("Metadata update complete.")
    return "Metadata successfully updated for existing embeddings"


# New approach to handle transcript and store them in chromaDB along with metadata information from database.
def store_transcript_embedding_only(
    transcript: str,
    sql_id: int,
    db: Session
) -> str:
    print("Storing transcript embedding...")

    if not transcript or not transcript.strip():
        return "Transcript is empty"

    chroma = ChromaDBService()
    existing = chroma.collection.get(where={"episode_id": sql_id})
    if existing["ids"]:
        return "Already processed"

    print("Fetching metadata from DB...")
    metadata = get_metadata_details(db, sql_id)
    print(f"Metadata: {metadata}")

    if metadata is None:
        return "No metadata found for the given sql_id"
    
    serialized_metadata = clean_metadata(metadata)

    print("Adding transcript to ChromaDB...")
    chroma.add(
        doc_id=f"{sql_id}_final_transcript",
        text=transcript.strip(),
        metadata=serialized_metadata
    )

    print("Done!")
    return "Transcript stored successfully"