#main.py
# 
from fastapi import FastAPI
from routers import video, embed, transcript, upload_file, youtube, uploads, rag, categories
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os 
from dotenv import load_dotenv
from utils.db import init_db, SessionLocal
from sqlalchemy import text
from fastapi.staticfiles import StaticFiles


app = FastAPI(title="AI Tutor RAG System")
# Set max upload size to 5GB (5368709120 bytes) for 2-hour videos
app.add_middleware(CORSMiddleware, 
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/media", StaticFiles(directory="temp"), name="media")
load_dotenv()

# CREATE TABLES ON STARTUP
@app.on_event("startup")
def on_startup():
    init_db()
    
    # Migration to fix status column type (Boolean -> String)
    try:
        db = SessionLocal()
        # Attempt to convert status column to text if it exists
        db.execute(text("ALTER TABLE tutorial_episodes ALTER COLUMN status TYPE VARCHAR(255) USING status::text"))
        db.execute(text("ALTER TABLE tutorial_episodes ALTER COLUMN status SET DEFAULT 'pending'"))
        # Add category column for categorization
        db.execute(text("ALTER TABLE tutorial_episodes ADD COLUMN IF NOT EXISTS category VARCHAR(255) DEFAULT 'Uncategorized'"))
        db.commit()
        db.close()
    except Exception as e:
        print(f"Migration check skipped or failed: {e}")

@app.route("/")
def read_root():
    return {'message': 'Hello World'}

# print("SERVER",  os.getenv("SERVER") == 'production')
# print("SERVER 1",  os.getenv("SERVER"))
if os.getenv("SERVER") == 'production': 
    __import__("pysqlite3")
    import sys

    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")


# app.include_router(chat.router, prefix="/chat")
app.include_router(video.router, prefix="/video")
app.include_router(embed.router, prefix="/embed")
app.include_router(transcript.router, prefix="/transcript")
app.include_router(upload_file.router, prefix="/upload")
app.include_router(uploads.router, prefix="/uploads")
app.include_router(youtube.router, prefix="/youtube")
app.include_router(rag.router)
app.include_router(categories.router, prefix="/categories")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8094,
        reload=True,
        # Increase limits for large uploads
        limit_concurrency=100,
        limit_max_requests=10000,
        timeout_keep_alive=30,
        # Enable access logs
        access_log=True,
    )
