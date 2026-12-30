from typing import List, Optional
from datetime import datetime
import os
import shutil
import uuid
from pydantic import BaseModel
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

SQLALCHEMY_DATABASE_URL = "sqlite:///./video_platform.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(String)
    file_path = Column(String)
    category = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class Like(Base):
    __tablename__ = "likes"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    user_id = Column(String)
    platform = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class Comment(Base):
    __tablename__ = "comments"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    user_id = Column(String)
    content = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class VideoResponse(BaseModel):
    id: int
    title: str
    description: str
    file_path: str
    category: str
    created_at: datetime
    class Config:
        orm_mode = True

class LikeCreate(BaseModel):
    video_id: int
    user_id: str
    platform: str

class CommentCreate(BaseModel):
    video_id: int
    user_id: str
    content: str

app = FastAPI()

UPLOAD_DIR = "uploaded_videos"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.get("/")
def read_root():
    return {"message": "ভিডিও প্ল্যাটফর্ম এপিআই সচল আছে"}

@app.post("/videos/", response_model=VideoResponse)
async def create_video(
    title: str = Form(...),
    description: str = Form(...),
    category: str = Form("general"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    allowed_exts = (".mp4", ".mov", ".avi")
    if not file.filename.endswith(allowed_exts):
        raise HTTPException(status_code=400, detail="শুধুমাত্র MP4, MOV বা AVI ফাইল আপলোড করা যাবে")
    
    unique_filename = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    db_video = Video(
        title=title, 
        description=description, 
        file_path=file_path, 
        category=category
    )
    db.add(db_video)
    db.commit()
    db.refresh(db_video)
    return db_video

@app.get("/videos/", response_model=List[VideoResponse])
def get_videos(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    return db.query(Video).offset(skip).limit(limit).all()

@app.post("/likes/")
def add_like(like: LikeCreate, db: Session = Depends(get_db)):
    new_like = Like(video_id=like.video_id, user_id=like.user_id, platform=like.platform)
    db.add(new_like)
    db.commit()
    return {"status": "liked"}

@app.post("/comments/")
def add_comment(comment: CommentCreate, db: Session = Depends(get_db)):
    new_comment = Comment(video_id=comment.video_id, user_id=comment.user_id, content=comment.content)
    db.add(new_comment)
    db.commit()
    return {"status": "commented"}

@app.get("/recommendations/{user_id}", response_model=List[VideoResponse])
def get_recommendations(user_id: str, db: Session = Depends(get_db)):
    recommendations = db.query(Video).order_by(Video.created_at.desc()).limit(5).all()
    return recommendations or db.query(Video).limit(5).all()
