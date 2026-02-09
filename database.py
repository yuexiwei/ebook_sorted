from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os

DATABASE_URL = "sqlite:///./ebooks.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, index=True)
    path = Column(String, unique=True)
    topic = Column(String, index=True)
    difficulty = Column(String, index=True)
    language = Column(String, default="en")
    added_at = Column(DateTime, default=datetime.utcnow)
    
    # Reading Progress
    is_read = Column(Integer, default=0) # 0=Unread, 1=Reading, 2=Read
    last_read_at = Column(DateTime, nullable=True)

def init_db():
    Base.metadata.create_all(bind=engine)
