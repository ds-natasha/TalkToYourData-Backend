from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
[print(DATABASE_URL)]
engine = create_engine(DATABASE_URL, echo=True)  # echo=True logs SQL
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

def init_db():
    # print("Creating tables...")
    # import models.tutorial_episodes  # ensures model registration
    Base.metadata.create_all(bind=engine)
    # print("Tables created.")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
