from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from services.transcript import get_transcript
from utils.db import get_db
from models import TutorialEpisodes  # Your DB model
from uuid import UUID
from fastapi.responses import FileResponse
from services.chromadb import ChromaDBService
from openai import OpenAI
from dotenv import load_dotenv


load_dotenv()
# client = OpenAI()

import os
import mimetypes

TEMP_DIR = "temp"
os.makedirs(TEMP_DIR, exist_ok=True)
router = APIRouter()


# -----------------------------
# Pydantic Schemas
# -----------------------------
class UploadBase(BaseModel):
    id: UUID
    title: str
    subtitle: str  = ""
    description: str = ""
    content_type: int   # 1=youtube, 2=audio/video, 3=pdf
    media_url: str
    status: str = "pending"
    transcript: str | None = ""
    transcript_path: str | None = ""
    category: Optional[str] = "Uncategorized"


class UploadCreate(UploadBase):
    pass


class UploadUpdate(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class UploadOut(UploadBase):
    id: UUID

    class Config:
        orm_mode = True


# -----------------------------
# GET: List all uploads
# -----------------------------
@router.get("/", response_model=List[UploadOut])
def list_uploads(db: Session = Depends(get_db)):
    return db.query(TutorialEpisodes).order_by(TutorialEpisodes.id.desc()).all()



# -----------------------------
# GET: Get single upload
# -----------------------------
@router.get("/{upload_id}", response_model=UploadOut)
def get_upload(upload_id: UUID, db: Session = Depends(get_db)):

    # print("upload_id",upload_id)
    # print("db",db)
    record = db.query(TutorialEpisodes).filter(TutorialEpisodes.id == str(upload_id)).first()
    if not record:
        return {"error": "Not found"}

    return {
        "id": record.id,
        "title": record.title,
        "subtitle": record.subtitle,
        "description": record.description,
        "content_type": record.content_type,
        "media_url": record.media_url,
        "transcript": get_transcript(record),        # <-- Always text now
        "transcript_path": record.transcript_path,    # Optional pointer
    }



# -----------------------------
# POST: Create upload manually
# -----------------------------
@router.post("/", response_model=UploadOut)
def create_upload(data: UploadCreate, db: Session = Depends(get_db)):
    upload = TutorialEpisodes(**data.dict())
    db.add(upload)
    db.commit()
    db.refresh(upload)
    return upload

# -----------------------------
# GET: Get upload status    
# -----------------------------
@router.get("/{upload_id}/status")
def get_upload_status(upload_id: UUID, db: Session = Depends(get_db)):
    ep = db.query(TutorialEpisodes).filter(
        TutorialEpisodes.id == str(upload_id)
    ).first()

    if not ep:
        raise HTTPException(status_code=404, detail="Not found")

    print("EP STATUS", ep.status)
    return {
        "status": ep.status
    }

# -----------------------------
# GET: View file inline             
# -----------------------------
@router.get("/{upload_id}/view")
def view_file(upload_id: UUID, db: Session = Depends(get_db)):
    episode = db.query(TutorialEpisodes).filter(TutorialEpisodes.id == str(upload_id)).first()
    if not episode:
        raise HTTPException(status_code=404, detail="Upload not found")
    print("EPISODE MEDIA URL:", episode.media_url)
    file_path = os.path.join(TEMP_DIR, episode.media_url)
    print("VIEW FILE PATH:", file_path)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")
    mime_type, _ = mimetypes.guess_type(file_path)
    headers = {"Content-Disposition": f'inline; filename="{episode.media_url}"'}
    return FileResponse(path=file_path, media_type=mime_type or "application/octet-stream", headers=headers)

# -----------------------------
# PUT: Update upload
# -----------------------------
@router.put("/{upload_id}", response_model=UploadOut)
def update_upload(upload_id: UUID, data: UploadUpdate, db: Session = Depends(get_db)):
    upload = db.query(TutorialEpisodes).filter(TutorialEpisodes.id == str(upload_id)).first()

    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found")

    update_data = data.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(upload, key, value)

    db.commit()
    db.refresh(upload)
    return upload


# -----------------------------
# DELETE: Delete upload
# -----------------------------
@router.delete("/{upload_id}")
def delete_upload(upload_id: UUID, db: Session = Depends(get_db)):
    upload = db.query(TutorialEpisodes).filter(TutorialEpisodes.id == str(upload_id)).first()

    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found")

    db.delete(upload)
    db.commit()

    # Delete from ChromaDB
    try:
        chroma = ChromaDBService()
        chroma.delete_document(str(upload_id))
    except Exception as e:
        print(f"Failed to delete from ChromaDB: {e}")

    return {"message": "Upload deleted successfully"}


# # -----------------------------
# # GET: DOWNLOAD FILE
# # -----------------------------
# @router.get("/{upload_id}/download_file")
# def download_file(upload_id: UUID, db: Session = Depends(get_db)):
#     episode = db.query(TutorialEpisodes).filter(TutorialEpisodes.id == str(upload_id)).first()
#     if not episode:
#         raise HTTPException(status_code=404, detail="Upload not found")

#     file_path = os.path.join(TEMP_DIR, episode.media_url)

#     if not os.path.exists(file_path):
#         raise HTTPException(status_code=404, detail="File not found on disk")

#     return FileResponse(
#         path=file_path,
#         filename=episode.media_url,
#         media_type="application/octet-stream"
#     )

# -----------------------------
# GET: DOWNLOAD TRANSCRIPT
# -----------------------------
DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

@router.get("/{upload_id}/download_transcript")
def download_transcript(upload_id: UUID, db: Session = Depends(get_db)):
    # Lookup with ORM — no raw queries
    upload = db.query(TutorialEpisodes).filter(TutorialEpisodes.id == str(upload_id)).first()

    if not upload:
        raise HTTPException(status_code=404, detail="Episode not found")

    if not upload.transcript:
        raise HTTPException(status_code=400, detail="Transcript not available yet")

    title = upload.title if upload.title else f"upload_{upload_id}"

    # Create temp transcript file
    safe_title = "".join(c for c in title if c.isalnum() or c in (" ", "_")).rstrip()
    file_path = os.path.join(DOWNLOAD_DIR, f"{safe_title}_{upload_id}.txt")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(upload.transcript)

    return FileResponse(
        path=file_path,
        filename=f"{safe_title}.txt",
        media_type="text/plain"
    )
