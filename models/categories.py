from sqlalchemy import Column, String, Integer, Text, DateTime, func
from .base import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

class Categories(Base):
    __tablename__ = "categories"

    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False, unique=True)
    description = Column(Text, default="")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
