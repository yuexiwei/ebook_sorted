from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from database import SessionLocal, engine, Base, Book
from watcher import start_watcher
import threading
import uvicorn
import os
from datetime import datetime

# Initialize DB
Base.metadata.create_all(bind=engine)

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global watcher_thread
    source_dir = "ebook_random"
    output_dir = "ebook_sorted"
    
    # Ensure they exist
    os.makedirs(source_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)
    
    # Sync existing files
    threading.Thread(target=sync_library, args=(output_dir,), daemon=True).start()
    
    # Start Watcher in background
    watcher_thread = threading.Thread(
        target=start_watcher, 
        args=(source_dir, output_dir, True), # True = Move Mode
        daemon=True
    )
    watcher_thread.start()
    
    yield
    # Shutdown logic (if any) can go here

app = FastAPI(lifespan=lifespan)

# Mount Static & Templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Global Watcher Thread
watcher_thread = None

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ... imports remain the same

def sync_library(output_dir):
    """
    Scans the output directory and populates the database with existing files.
    Assumes structure: output_dir/Topic/Difficulty/Filename
    """
    session = SessionLocal()
    print(f"Scanning library at: {output_dir}")
    try:
        count = 0
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                if file.startswith('.'): continue # skip hidden
                
                path = os.path.join(root, file)
                
                # Derive metadata from path
                # Path: .../ebook_sorted/Topic/Difficulty/Filename
                try:
                    rel_path = os.path.relpath(path, output_dir)
                    parts = rel_path.split(os.sep)
                    
                    if len(parts) >= 3:
                        topic = parts[0]
                        difficulty = parts[1]
                        
                        # Check exist
                        if not session.query(Book).filter(Book.path == path).first():
                            book = Book(
                                filename=file,
                                path=path,
                                topic=topic,
                                difficulty=difficulty
                            )
                            session.add(book)
                            count += 1
                except Exception as e:
                    print(f"Skipping {file}: {e}")

        session.commit()
        print(f"Sync complete. Added {count} new books.")
    except Exception as e:
        print(f"Sync error: {e}")
    finally:
        session.close()

@app.get("/", response_class=HTMLResponse)
# ... rest remains same
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/api/books")
def get_books():
    session = SessionLocal()
    books = session.query(Book).all()
    session.close()
    
    # Group by Topic for the UI
    data = {}
    for book in books:
        if book.topic not in data:
            data[book.topic] = []
        data[book.topic].append({
            "filename": book.filename,
            "difficulty": book.difficulty,
            "path": book.path,
            "is_read": book.is_read
        })
    return data

@app.get("/api/scan")
def scan_now():
    # Trigger manual sync
    output_dir = "ebook_sorted"
    threading.Thread(target=sync_library, args=(output_dir,), daemon=True).start()
    return {"message": "Scan started"}

@app.get("/api/cover/{filename}")
def get_cover(filename: str):
    session = SessionLocal()
    book = session.query(Book).filter(Book.filename == filename).first()
    book_path = book.path if book else None
    session.close()
    
    if not book_path or not os.path.exists(book_path):
        # Return a placeholder or 404
        return HTMLResponse("No Cover", status_code=404)
    
    # Check if cached cover exists
    covers_dir = "static/covers"
    os.makedirs(covers_dir, exist_ok=True)
    cover_path = os.path.join(covers_dir, f"{filename}.png")
    
    if os.path.exists(cover_path):
        from fastapi.responses import FileResponse
        return FileResponse(cover_path)
    
    # Extract
    from sorter import BookClassifier
    # We can reuse the classifier logic, but it's cleaner to instantiate just for extraction
    # or make the method static. For now, instantiate.
    # or make the method static. For now, instantiate.
    classifier = BookClassifier()
    image_data = classifier.extract_cover_image(book_path)
    
    if image_data:
        with open(cover_path, "wb") as f:
            f.write(image_data)
        from fastapi.responses import FileResponse
        return FileResponse(cover_path)
    else:
        # Create a generic placeholder if extraction fails to avoid re-extraction attempts?
        # For now, just return 404
        return HTMLResponse("No Cover", status_code=404)

@app.get("/api/read/{filename}")
def read_book(filename: str):
    session = SessionLocal()
    book = session.query(Book).filter(Book.filename == filename).first()
    
    if not book or not os.path.exists(book.path):
        session.close()
        return HTMLResponse("Book not found", status_code=404)
    
    # Update progress
    book.last_read_at = datetime.utcnow()
    if book.is_read == 0:
        book.is_read = 1 # Reading
    
    book_path = book.path
    session.commit()
    session.close()
    
    from fastapi.responses import FileResponse
    return FileResponse(book_path)

@app.post("/api/book/{filename}/status")
def update_status(filename: str, status: int):
    session = SessionLocal()
    book = session.query(Book).filter(Book.filename == filename).first()
    if book:
        book.is_read = status
        session.commit()
    session.close()
    return {"message": "Status updated"}

if __name__ == "__main__":
    uvicorn.run("web_app:app", host="0.0.0.0", port=8000, reload=True)
