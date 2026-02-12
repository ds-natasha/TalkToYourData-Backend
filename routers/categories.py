from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List
from utils.db import SessionLocal

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/")
def get_all_categories(db: Session = Depends(get_db)):
    """Get a list of all unique categories."""
    try:
        # Fetch distinct categories from the database
        result = db.execute(text("SELECT DISTINCT category FROM tutorial_episodes WHERE category IS NOT NULL"))
        categories = [row[0] for row in result]
        return {"categories": categories}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/assign")
def assign_files_to_category(
    file_ids: List[int] = Body(..., embed=True), 
    category_name: str = Body(..., embed=True),
    db: Session = Depends(get_db)
):
    """Assign a list of file IDs to a specific category."""
    try:
        # Update the category column for the specified file IDs
        query = text("UPDATE tutorial_episodes SET category = :category WHERE id = ANY(:ids)")
        db.execute(query, {"category": category_name, "ids": file_ids})
        db.commit()
        return {"message": f"Assigned {len(file_ids)} files to category '{category_name}'"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))