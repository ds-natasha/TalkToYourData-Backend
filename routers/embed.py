from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Request
from pydantic import BaseModel
from fastapi.responses import JSONResponse
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_404_NOT_FOUND
from sqlalchemy.orm import Session
from services.db_service import get_media_record_by_id, get_time_records_by_id
from services.audio_processor import update_metadata_only
from utils.db import get_db
from services.embed import store_transcript_embedding_only
from services.chromadb import ChromaDBService

router = APIRouter()

class EmbedRequest(BaseModel):
    sql_id: int

class DeleteRequest(BaseModel):
    sql_id: int

@router.post("/")
def embed_content(
    req: EmbedRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    try:
        if not req.sql_id:
            raise HTTPException(HTTP_400_BAD_REQUEST, detail="sql_id is required.")

        background_tasks.add_task(store_transcript_embedding_only, req.sql_id, db)

        return {"status": "success", "message": "Embedding started in background"}

    except HTTPException as he:
        raise he
    except Exception as e:
        return JSONResponse(
            status_code=HTTP_400_BAD_REQUEST,
            content={"status": "failed", "message": f"Unexpected error: {str(e)}"}
        )

@router.delete("/delete")
def delete_embeddings_by_sql_id(req: DeleteRequest):
    try:
        if not req.sql_id:
            raise HTTPException(HTTP_400_BAD_REQUEST, detail="sql_id is required.")

        chroma = ChromaDBService()
        existing = chroma.collection.get(where={"episode_id": req.sql_id})

        if not existing or not existing.get("ids"):
            raise HTTPException(HTTP_404_NOT_FOUND, detail="No embeddings found for this sql_id")

        chroma.collection.delete(where={"episode_id": req.sql_id})
        deleted_count = len(existing["ids"])

        return {"status": "success", "message": f"Deleted {deleted_count} embeddings for sql_id={req.sql_id}"}

    except HTTPException as he:
        raise he
    except Exception as e:
        return JSONResponse(
            status_code=HTTP_400_BAD_REQUEST,
            content={"status": "failed", "message": f"Unexpected error: {str(e)}"}
        )


@router.put("/update")
def update_embeddings_by_sql_id(req: DeleteRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    try:
        if not req.sql_id:
            raise HTTPException(HTTP_400_BAD_REQUEST, detail="sql_id is required.")

        # Fetch DB record with created_at and updated_at
        record = get_time_records_by_id(db, req.sql_id)
        if not record:
            raise HTTPException(HTTP_404_NOT_FOUND, detail="No record found for the provided sql_id")

        created_at = record.get("tutorial_created_at")
        updated_at = record.get("tutorial_updated_at")

        if not created_at or not updated_at:
            raise HTTPException(HTTP_400_BAD_REQUEST, detail="Invalid timestamps in DB record.")

        # Check if embeddings exist in ChromaDB
        chroma = ChromaDBService()
        existing = chroma.collection.get(where={"episode_id": req.sql_id})
        print("existing", existing)
        if not existing or not existing.get("ids"):
            raise HTTPException(HTTP_404_NOT_FOUND, detail="No embeddings found for this sql_id")

        if updated_at > created_at:
            background_tasks.add_task(update_metadata_only, req.sql_id, db)
        else:
            raise HTTPException(HTTP_400_BAD_REQUEST, detail="Invalid record: updated_at is older than created_at")

        return {
            "status": "success",
            "message": f"Metadata update task started for {len(existing['ids'])} embeddings of sql_id={req.sql_id}"
        }

    except HTTPException as he:
        raise he
    except Exception as e:
        return JSONResponse(
            status_code=HTTP_400_BAD_REQUEST,
            content={"status": "failed", "message": f"Unexpected error: {str(e)}"}
        )