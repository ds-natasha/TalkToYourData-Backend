from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from sqlalchemy import text
from models import TutorialEpisodes
from datetime import datetime




def get_tutorial_episode_by_id(db: Session, episode_id: int):
    sql = text("SELECT * FROM tutorial_episodes WHERE id = :id LIMIT 1")
    result = db.execute(sql, {"id": episode_id}).mappings().first()
    return result

def get_media_record_by_id(db: Session, content_id: int):
    sql = text("SELECT id, media_url, content_type FROM tutorial_episodes WHERE id = :id AND deleted_at IS NULL LIMIT 1")
    result = db.execute(sql, {"id": content_id}).mappings().first()
    return result

def get_context_by_sql_id(db: Session, sql_id: int):
    """
    Fetches context (transcript or PDF pages), content_type, and metadata using the sql_id.
    Handles both text and structured PDF formats.
    """
    sql = text("""
        SELECT id, content_type, transcript
        FROM tutorial_episodes
        WHERE id = :id 
        LIMIT 1
    """)
    record = db.execute(sql, {"id": sql_id}).mappings().first()
    return record

def get_time_records_by_id(db: Session, content_id: int):
    sql = text("""
        SELECT 
            e.id AS episode_id,
            e.created_at AS episode_created_at,
            e.updated_at AS episode_updated_at,
            t.created_at AS tutorial_created_at,
            t.updated_at AS tutorial_updated_at
        FROM tutorial_episodes e
        JOIN tutorials t ON e.tutorial_id = t.id
        WHERE e.id = :id AND e.deleted_at IS NULL AND t.deleted_at IS NULL
        LIMIT 1
    """)
    result = db.execute(sql, {"id": content_id}).mappings().first()
    return result

def get_metadata_details(db: Session, content_id: int) -> Optional[Dict[str, Any]]:
    # Fetch episode info
    episode_sql = text("""
        SELECT id AS episode_id, title, tutorial_id, media_url, status, bunny_guid, content_type,
        episode_number, created_at AS episode_created_at, updated_at AS episode_updated_at, category
        FROM tutorial_episodes
        WHERE id = :id AND deleted_at IS NULL
        LIMIT 1
    """)
    episode = db.execute(episode_sql, {"id": content_id}).mappings().first()
    
    if not episode:
        return None

    # Fetch tutorial info
    tutorial_sql = text("""
        SELECT id AS tutorial_id, created_at AS tutorial_created_at, updated_at AS tutorial_updated_at,
        trade_id, bunny_collection_id, status, is_featured
        FROM tutorials
        WHERE id = :tutorial_id AND deleted_at IS NULL
        LIMIT 1
    """)
    tutorial = db.execute(tutorial_sql, {"tutorial_id": episode["tutorial_id"]}).mappings().first()

    # Fetch tag ids
    tag_sql = text("""
        SELECT tag_id FROM tutorial_tags
        WHERE tutorial_id = :tutorial_id
    """)
    tags = db.execute(tag_sql, {"tutorial_id": episode["tutorial_id"]}).mappings().fetchall()
    tag_ids = [row["tag_id"] for row in tags]

    # Combine metadata
    metadata = dict(episode)
    if tutorial:
        metadata.update(tutorial)
        metadata["tag_ids"] = tag_ids

    return metadata


def save_transcript_record(db: Session, url: str, transcript: str) -> int:
    record = TutorialEpisodes(
        title="YouTube Transcript",
        video_url=url,
        transcript=transcript,
        tutorial_created_at=datetime.utcnow(),
        tutorial_updated_at=datetime.utcnow()
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record.id
