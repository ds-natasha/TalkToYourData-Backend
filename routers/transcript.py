from fastapi import APIRouter, Form, File, UploadFile, HTTPException, BackgroundTasks, Request
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_500_INTERNAL_SERVER_ERROR
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from utils.db import get_db
from services.chromadb import ChromaDBService
from PyPDF2 import PdfReader
from services.db_service import get_metadata_details
import os
import uuid

from services.audio_extractor import extract_audio
from services.audio_processor import extract_transcript_chunks, enhance_transcript, store_transcript_embedding_only

router = APIRouter()
TEMP_DIR = "temp/uploads"
os.makedirs(TEMP_DIR, exist_ok=True)

@router.post("/")
async def generate_transcript(
    request: Request,
    content_type: int = Form(...),
    file: UploadFile = File(...)
):
    try:

        if content_type not in (1, 2, 3):
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail="Invalid content type. Use 1 for video, 2 for audio, 3 for PDF."
            )
        
        # MIME type validation
        expected_mime = {
            1: ["video/mp4", "video/mpeg", "video/x-matroska", "video/quicktime"],
            2: ["audio/mpeg", "audio/wav", "audio/x-wav", "audio/mp4", "audio/aac"],
            3: ["application/pdf"]
        }

        actual_mime = file.content_type
        if actual_mime not in expected_mime[content_type]:
            return JSONResponse(
                status_code=HTTP_400_BAD_REQUEST,
                content={"status": "failed", "message": f"Uploaded file type '{actual_mime}' does not match expected type for content_type={content_type}."}
            )

        # Save uploaded file temporarily
        filename = f"{uuid.uuid4().hex}_{file.filename}"
        file_path = os.path.join(TEMP_DIR, filename)

        try:
            with open(file_path, "wb") as f:
                f.write(await file.read())
        except Exception as e:
            return JSONResponse(
                status_code=HTTP_400_BAD_REQUEST,
                content={"status": "failed", "message": f"File save failed: {str(e)}"}
            )

        # Transcript or PDF extraction logic
        if content_type in (1, 2):
            try:
                transcript = handle_audio_or_video_extract(content_type, file_path)
                if not transcript or not transcript.strip():
                    return JSONResponse(
                        status_code=HTTP_400_BAD_REQUEST,
                        content={"status": "failed", "message": "Transcript extraction returned empty result."}
                    )
                return {"status": "completed", "data": {"transcript": transcript}}
            except Exception as e:
                return JSONResponse(
                    status_code=HTTP_400_BAD_REQUEST,
                    content={"status": "failed", "message": f"Audio/Video processing failed: {str(e)}"}
                )

        elif content_type == 3:
            try:
                extracted_pages = handle_pdf_extract(file_path)

                if not extracted_pages:
                    return JSONResponse(
                        status_code=HTTP_400_BAD_REQUEST,
                        content={"status": "failed", "message": "No text could be extracted from the PDF."}
                    )

                full_text = "\n\n".join(
                    f"[Page {page['page']}]\n{page['text'].strip()}"
                    for page in extracted_pages if page.get("text")
                )

                return {"status": "completed", "data": {"transcript": full_text}}
            except Exception as e:
                return JSONResponse(
                    status_code=HTTP_400_BAD_REQUEST,
                    content={"status": "failed", "message": f"PDF processing failed: {str(e)}"}
                )

    except HTTPException as he:
        raise he
    except Exception as e:
        return JSONResponse(
            status_code=HTTP_400_BAD_REQUEST,
            content={"status": "failed", "message": f"Unexpected error: {str(e)}"}
        )
    finally:
        try:
            if 'file_path' in locals() and os.path.exists(file_path):
                os.remove(file_path)
        except Exception as cleanup_error:
            print(f"Warning: Failed to delete temp file: {cleanup_error}")


def handle_audio_or_video_extract(content_type: int, file_path: str):
    audio_path = file_path
    if content_type == 1:
        print("Extracting audio from video...")
        audio_path = extract_audio(file_path)

    try:
        print("Transcribing...")
        raw_chunks = extract_transcript_chunks(audio_path)
        enhanced = [enhance_transcript(chunk) for chunk in raw_chunks]
        final_transcript = "\n".join(enhanced)

        print("Done!")
        print(f"Final transcript: {final_transcript}")  # Print the final_transcript

        return final_transcript

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
        if content_type == 1 and os.path.exists(audio_path):
            os.remove(audio_path)


def handle_pdf_extract(file_path: str):
    reader = PdfReader(file_path)
    extracted_pages = []

    try:
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                print(f"Embedding page {i}...")
                extracted_pages.append({
                "page": i,
                "text": text.strip()
                })
                print(f"text: {text}")
                print("Done!")
        print(f"Extracted pages: {extracted_pages}")
        return extracted_pages
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
