import os
import shutil
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from sqlalchemy.orm import Session

from utils.db import get_db
from services.transcript import process_video_and_generate_final_transcript
from services.video_download import download_bunny_video, download_bunny_source_file

load_dotenv()

router = APIRouter()

class RequestModel(BaseModel):
    tutorial_content_id: str


@router.post("/download_transcribe")
def download_transcribe(req: RequestModel, db: Session = Depends(get_db)):
    video_guid = req.tutorial_content_id

    # Download video using Bunny signed URL
    try:
        print("Downloading video...")
        output_dir = "/tmp/bunny_videos"
        video_path = download_bunny_source_file(os.getenv("BUNNY_API_KEY"), os.getenv("BUNNY_LIBRARY_ID"), video_guid)
        print(f"Video downloaded to: {video_path}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Video download failed: {e}")

    # # Transcribe the downloaded video
    # try:
    #     print("Transcribing video...")
    #     transcript = process_video_and_generate_final_transcript(video_path)
    # finally:
    #     shutil.rmtree(output_dir, ignore_errors=True)

    return {
        # "transcript": transcript,
        "video_guid": video_guid
    }
