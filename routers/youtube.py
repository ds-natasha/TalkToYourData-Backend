from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from utils.db import get_db

from services.youtube_downloader import download_youtube_audio
from services.audio_processor import extract_transcript_chunks, enhance_transcript
from services.db_service import save_transcript_record
from services.embed import store_transcript_embedding_only

router = APIRouter()

class YouTubeRequest(BaseModel):
    url: str

@router.post("/")
async def youtube_transcript(
    req: YouTubeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    try:
        if not req.url.strip():
            raise HTTPException(400, "YouTube URL is required")

        # 1. Download audio
        audio_file = download_youtube_audio(req.url)

        # 2. Extract transcript using your existing pipeline
        raw_chunks = extract_transcript_chunks(audio_file)
        enhanced = [enhance_transcript(chunk) for chunk in raw_chunks]
        transcript = "\n".join(enhanced)

        if not transcript.strip():
            raise HTTPException(400, "Transcript extraction returned empty result")

        # 3. Save transcript in DB
        sql_id = save_transcript_record(db, req.url, transcript)

        # 4. Run embeddings in background
        background_tasks.add_task(store_transcript_embedding_only, sql_id, db)

        return {
            "status": "success",
            "sql_id": sql_id,
            "message": "Transcript saved and embedding started"
        }

    except Exception as e:
        raise HTTPException(400, f"Error: {str(e)}")
