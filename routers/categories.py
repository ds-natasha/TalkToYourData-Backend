from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List
from utils.db import SessionLocal, get_db
from models import Categories

router = APIRouter()

@router.get("/")
def get_all_categories(db: Session = Depends(get_db)):
    """Get a list of all unique categories (from Categories table + existing files)."""
    try:
        # 1. Fetch from Categories table
        created_cats = [r[0] for r in db.query(Categories.name).all()]

        # 2. Fetch distinct categories from uploaded files
        file_cats = [row[0] for row in db.execute(text("SELECT DISTINCT category FROM tutorial_episodes WHERE category IS NOT NULL"))]
        
        # Merge and sort
        all_cats = sorted(list(set(created_cats + file_cats)))
        return {"categories": all_cats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/")
def create_category(
    name: str = Body(..., embed=True),
    description: str = Body("", embed=True),
    db: Session = Depends(get_db)
):
    try:
        existing = db.query(Categories).filter(Categories.name == name).first()
        if existing:
            return {"message": "Category already exists", "category": existing.name}
        
        new_cat = Categories(name=name, description=description)
        db.add(new_cat)
        db.commit()
        return {"message": "Category created", "category": new_cat.name}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/assign")
def assign_files_to_category(
    file_ids: List[str] = Body(..., embed=True), 
    category_name: str = Body(..., embed=True),
    db: Session = Depends(get_db)
):
    """Assign a list of file IDs to a specific category."""
    try:
        # Ensure category exists in Categories table for persistence
        existing = db.query(Categories).filter(Categories.name == category_name).first()
        if not existing:
            db.add(Categories(name=category_name))
            db.commit()

        # Update the category column for the specified file IDs
        if file_ids:
            query = text("UPDATE tutorial_episodes SET category = :category WHERE id = ANY(:ids)")
            db.execute(query, {"category": category_name, "ids": file_ids})
            db.commit()
            
        return {"message": f"Assigned {len(file_ids)} files to category '{category_name}'"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{name:path}")
def delete_category(name: str, db: Session = Depends(get_db)):
    try:
        # 1. Check if files exist in this category
        file_count = db.execute(
            text("SELECT COUNT(*) FROM tutorial_episodes WHERE category = :name"),
            {"name": name}
        ).scalar()

        if file_count > 0:
            raise HTTPException(
                status_code=400, 
                detail=f"Category cannot be deleted as it contains {file_count} files. Please remove or reassign them first."
            )

        # 2. Delete from Categories table
        result = db.query(Categories).filter(Categories.name == name).delete()
        
        if result == 0:
             raise HTTPException(status_code=404, detail="Category not found")

        db.commit()
        return {"message": f"Category '{name}' deleted"}
    except HTTPException as he:
        raise he
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))