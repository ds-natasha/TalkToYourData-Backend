from sqlalchemy import Column, String, Integer, Boolean, Text, DateTime, func
# from sqlalchemy.ext.declarative import declarative_base
import uuid
from .base import Base

# Base = declarative_base()

def generate_uuid():
    return str(uuid.uuid4())


class TutorialEpisodes(Base):
    __tablename__ = "tutorial_episodes"

    id = Column(String, primary_key=True, default=generate_uuid)
    tutorial_id = Column(Integer, nullable=False, default=1)

    title = Column(String, default="")
    subtitle = Column(String, default="")
    description = Column(Text, default="")

    content_type = Column(Integer, nullable=False)  # 1 = link/video, 2 = PDF
    media_url = Column(String)

    transcript = Column(Text)
    status = Column(String, default="pending")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    transcript_path = Column(Text)
    category = Column(String, default="Uncategorized")

# from sqlalchemy import Column, Integer, String, Text, Boolean
# from models.base import Base

# class TutorialEpisode(Base):
#     __tablename__ = "tutorial_episodes"

#     id = Column(Integer, primary_key=True, index=True)
#     title = Column(String(255))
#     subtitle = Column(String(255))
#     description = Column(Text)
#     content_type = Column(Integer)
#     media_url = Column(String(500))
#     transcript = Column(Text)
    # status = Column(Boolean, default=False)
