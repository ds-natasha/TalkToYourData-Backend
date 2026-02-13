from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel
import os
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import text
from utils.db import SessionLocal
from PyPDF2 import PdfReader
from docx import Document
from services.youtube_downloader import download_youtube_audio
from utils.text_splitter import safe_chunks
from services.transcript import process_video_and_generate_final_transcript
from services.embed import store_transcript_embedding_only
from services.chromadb import ChromaDBService
from services.pdf_processor import process_pdf_from_s3   # If you use it
from utils.db import get_db
from models import TutorialEpisodes
# import win32com.client
# import pdfplumber
# import time

router = APIRouter()

TEMP_DIR = "temp"
os.makedirs(TEMP_DIR, exist_ok=True)

class LinkRequest(BaseModel):
    url: str
    title: str = ""
    subtitle: str = ""
    description: str = ""
    category: str = "Uncategorized"

# def sanitize_text(text: str) -> str:
#     if not text:
#         return text
#     return text.replace("\x00", "")

# def convert_doc_to_docx(doc_path: str) -> str:
#     word = win32com.client.Dispatch("Word.Application")
#     word.Visible = False

#     doc = word.Documents.Open(os.path.abspath(doc_path))
#     new_path = doc_path + "x"  # .docx
#     doc.SaveAs(new_path, FileFormat=16)  # wdFormatXMLDocument
#     doc.Close()
#     word.Quit()

#     return new_path

def process_uploaded_file_background(file_path: str|None, filename: str|None, sql_id: int, content_type: int):
    print("1.Background processing started...")
    db = SessionLocal()

    try:
        db.execute(
            text("UPDATE tutorial_episodes SET status = :s WHERE id = :id"),
            {"s": "Processing", "id": sql_id}
        )
        db.commit()

        chroma = ChromaDBService()

        # ------------------------------------------
        # PDF Upload
        # ------------------------------------------
        if content_type == 3 or filename.lower().endswith(".pdf"):
            reader = PdfReader(file_path)
            full_text = ""

            for i, page in enumerate(reader.pages):
                text_content = page.extract_text()
                if not text_content or not text_content.strip():
                    continue

                clean = text_content.strip()
                full_text += clean + "\n"

                chroma.add(
                    doc_id=f"{sql_id}_page_{i}",
                    text=clean,
                    metadata={
                        "sql_id": sql_id,
                        "page": i,
                        "content_type": 3,
                        "source": filename
                    }
                )
                print(f"Stored PDF page {i}")

            if not full_text.strip():
                raise ValueError("No readable text extracted from PDF")

            transcript = full_text
            print(f"Transcript length: {len(transcript)}")
            
            # reader = PdfReader(file_path)

            # full_text = ""
            # for i, page in enumerate(reader.pages):
            #     text_content = page.extract_text()
            #     if not text_content or not text_content.strip():
            #         continue

            # # full_text = ""
            # # print("FilePath:",file_path)
            # # with pdfplumber.open(file_path) as pdf:
            # #     for page in pdf.pages:
            # #         full_text += page.extract_text() + "\n"
            # #         if not full_text or not full_text.strip():
            # #             continue
            # clean = full_text.strip()
            # full_text += clean + "\n"
            # transcript = full_text
            # # print(f"3.PDF page {i} text length: {len(clean)}")
            # print(f"Transcript>> {transcript} ")
            # chroma.add(
            #     doc_id=f"{sql_id}_page_{i}",
            #     text=clean,
            #     metadata={
            #         "sql_id": sql_id,
            #         "page": i,
            #         "content_type": 3,
            #         "source": filename
            #     }
            # )
            # print(f"4.Stored PDF page {i}")
            # # print("CHROMA_GET_ALL>>>",chroma.get_all())
                
            print("5.Embedding complete for PDF.")
            # Save transcript to disk
            transcript_dir = "transcripts"
            os.makedirs(transcript_dir, exist_ok=True)
            transcript_path = os.path.join(transcript_dir, f"{sql_id}.txt")

            with open(transcript_path, "w", encoding="utf-8") as f:
                f.write(full_text)

            print(f"6.PDF transcript saved: {transcript_path}")

            # Update DB
            db.execute(
                text("UPDATE tutorial_episodes SET transcript = :t, transcript_path = :tp, status = :s WHERE id = :id"),
                {
                    "t": full_text,
                    "tp": transcript_path,
                    "s": "Processing Complete",
                    "id": sql_id
                }
            )
            db.commit()

            print("7.PDF transcript saved to DB.")
            return     # <<< IMPORTANT
       
        # ------------------------------------------
        # Word Upload
        # ------------------------------------------
        if content_type == 4 or filename.lower().endswith((".docx", ".doc")):
            print("Processing Word Document...")
            if filename.lower().endswith(".doc"):
                raise HTTPException(
                    status_code=400,
                    detail="Legacy .doc files are not supported. Please upload a .docx file."
                )
            doc =  Document(file_path)
            full_text = []
            for para in doc.paragraphs:
                full_text.append(para.text)
            transcript = "\n".join(full_text)
            print(f"Transcript length: {len(transcript)}")

        # ------------------------------------------
        # Audio/Video Upload
        # ------------------------------------------
        
        if content_type == 2:
            print("Processing Audio/Video...")

            # 1️⃣ Extract transcript
            transcript = process_video_and_generate_final_transcript(file_path)
            print("Extracted Transcript:", transcript)

            if not transcript or not transcript.strip():
                print("ERROR: Transcript extraction failed")
                db.execute(
                    text("UPDATE tutorial_episodes SET status = :s WHERE id = :id"),
                    {"s": "failed", "id": sql_id}
                )
                db.commit()
                return

        # -------------------------------
        # Save transcript to filesystem
        # -------------------------------
        transcript_dir = "transcripts"
        os.makedirs(transcript_dir, exist_ok=True)

        transcript_path = os.path.join(transcript_dir, f"{sql_id}.txt")
        with open(transcript_path, "w", encoding="utf-8") as f:
            f.write(transcript)

        print(f"Transcript saved at {transcript_path}")

        # ------------------------------------------
        # Save transcript + transcript_path to DB ✔
        # ------------------------------------------

        db.execute(
            text("UPDATE tutorial_episodes SET transcript = :t, transcript_path = :tp, status = :s WHERE id = :id"),
            {
                "t": transcript,
                "tp": transcript_path,
                "s": "Processing Complete",
                "id": sql_id
            }
        )
        db.commit()
        print("Transcript saved to DB.")

        # 4️⃣ Embed chunks into chroma (batch processing)
        chunks = safe_chunks(transcript, chunk_size=5000, overlap=200)
        print(f"Embedding {len(chunks)} chunks...")

        # Batch add chunks for faster embedding
        for i, chunk in enumerate(chunks):
            try:
                chroma.add(
                    doc_id=f"{sql_id}_chunk_{i}",
                    text=chunk.strip(),
                    metadata={
                        "sql_id": sql_id,
                        "source": filename,
                        "content_type": 2
                    }
                )
                if (i + 1) % 10 == 0:
                    print(f"Stored {i + 1}/{len(chunks)} chunks")
            except Exception as e:
                print(f"Warning: Failed to embed chunk {i}: {e}")
            
        print("Embedding complete.")


    except Exception as e:
        print(f"ERROR processing MEDIA: {e}")  
        import traceback
        traceback.print_exc()
        db.execute(
            text("UPDATE tutorial_episodes SET status = :s WHERE id = :id"),
            {"s": "failed", "id": sql_id}
        )       
        db.commit()
        # raise HTTPException(status_code=500, detail=str(e))

    finally:
        db.close()
        # if os.path.exists(file_path):
        #     try:
        #         os.remove(file_path)
        #     except PermissionError:
        #         print("Waiting for file lock...")
        #         time.sleep(1)
        #         try:
        #             os.remove(file_path)
        #         except:
        #             print(f"Could not delete {file_path}")


@router.post("/file")
async def upload_file(
    file: UploadFile = File(...),
    title: str = Form(""),
    subtitle: str = Form(""),
    description: str = Form(""),
    category: str = Form("Uncategorized"),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db)
):
    filename = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(TEMP_DIR, filename)

    # Save file
    with open(file_path, "wb") as buffer:
        buffer.write(await file.read())

    # Determine content type
    ext = file.filename.lower()
    if ext.endswith(".pdf"):
        content_type = 3
    elif ext.endswith(".docx"):
        content_type = 4
    
    else:
        content_type = 2  # audio/video

    # DB save
    episode = TutorialEpisodes(
        title=title or file.filename,
        subtitle=subtitle,
        description=description,
        content_type=content_type,
        media_url=filename,
        category=category,
        status="pending"
    )
    db.add(episode)
    db.commit()
    db.refresh(episode)

    # Background task
    background_tasks.add_task(
        process_uploaded_file_background,
        file_path,
        file.filename,
        episode.id,
        content_type
    )

    return {
        "message": "File upload started",
        "id": episode.id,
        "content_type": content_type
    }

@router.post("/link")
async def upload_link(
    req: LinkRequest,
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db)
):
    episode = TutorialEpisodes(
        title=req.title or "YouTube Link",
        subtitle=req.subtitle,
        description=req.description,
        content_type=1,   # YouTube video/audio
        media_url=req.url,
        category=req.category,
        status="pending"
    )

    db.add(episode)
    db.commit()
    db.refresh(episode)
    sql_id = episode.id

    def process_link():
        from utils.db import SessionLocal
        db2 = SessionLocal()
        audio_path = None
        try:
            audio_path = download_youtube_audio(req.url, TEMP_DIR)
            transcript = process_video_and_generate_final_transcript(audio_path)
            print("Transcript:", transcript)

            ep = db2.query(TutorialEpisodes).filter(TutorialEpisodes.id == sql_id).first()
            ep.transcript = transcript
            ep.status = "Processing Complete"
            db2.commit()

            # embed afterwards
            store_transcript_embedding_only(sql_id, db2)

        except Exception as e:
            print(f"ERROR processing YouTube link {req.url}: {e}")

        finally:
            db2.close()
            if audio_path and os.path.exists(audio_path):
                os.remove(audio_path)

    background_tasks.add_task(process_link)

    return {"message": "YouTube processing started", "id": sql_id}