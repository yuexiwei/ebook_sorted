from fastapi.testclient import TestClient
import sqlalchemy
from sqlalchemy.orm import sessionmaker
from database import Base, Book
from web_app import app, get_db as app_get_db
import pytest
import os
from unittest.mock import MagicMock, patch
from watcher import EbookEventHandler

# Setup Test DB
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = sqlalchemy.create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[app_get_db] = override_get_db
client = TestClient(app)

def test_read_main():
    response = client.get("/")
    assert response.status_code == 200
    assert "Ebook Manager" in response.text

def test_get_books_empty():
    # Clear DB
    db = TestingSessionLocal()
    db.query(Book).delete()
    db.commit()
    db.close()

    response = client.get("/api/books")
    assert response.status_code == 200
    assert response.json() == {}

def test_event_handler_flow():
    # Mock Classifier
    mock_classifier = MagicMock()
    mock_classifier.supported_extensions = {'.pdf'}
    mock_classifier.process_single_file.return_value = {
        "filename": "test.pdf",
        "topic": "Python",
        "difficulty": "Easy",
        "path": "/tmp/output/Python/Easy/test.pdf"
    }

    # Handler
    handler = EbookEventHandler(mock_classifier, "/tmp/output")
    
    # Mock Event
    mock_event = MagicMock()
    mock_event.is_directory = False
    mock_event.src_path = "/tmp/source/test.pdf"

    # Patch DB session in handler if needed, but integration test is better
    # Since handler uses `database.SessionLocal` directly, we need to patch it
    with patch('watcher.SessionLocal', side_effect=TestingSessionLocal):
        handler.on_created(mock_event)

    # Verify interaction
    mock_classifier.process_single_file.assert_called_once()
    
    # Verify DB insertion
    db = TestingSessionLocal()
    book = db.query(Book).filter(Book.filename == "test.pdf").first()
    assert book is not None
    assert book.topic == "Python"
    db.close()

def teardown_module(module):
    os.remove("test.db")
