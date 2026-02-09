from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer
import time
from sorter import BookClassifier
from database import SessionLocal, Book
import os

class EbookEventHandler(FileSystemEventHandler):
    def __init__(self, classifier, output_dir, move_mode=False):
        self.classifier = classifier
        self.output_dir = output_dir
        self.move_mode = move_mode

    def on_created(self, event):
        if event.is_directory:
            return
        
        # Wait a moment for file copy to finish
        time.sleep(1)
        
        filepath = event.src_path
        ext = os.path.splitext(filepath)[1].lower()
        if ext in self.classifier.supported_extensions:
            print(f"New file detected: {filepath}")
            metadata = self.classifier.process_single_file(filepath, self.output_dir, self.move_mode)
            
            if metadata:
                self._save_to_db(metadata)
                print(f"Processed and indexed: {metadata['filename']}")

    def _save_to_db(self, metadata):
        session = SessionLocal()
        try:
            # Check if exists
            existing = session.query(Book).filter(Book.path == metadata['path']).first()
            if not existing:
                book = Book(
                    filename=metadata['filename'],
                    path=metadata['path'],
                    topic=metadata['topic'],
                    difficulty=metadata['difficulty']
                )
                session.add(book)
                session.commit()
        except Exception as e:
            print(f"DB Error: {e}")
        finally:
            session.close()

def start_watcher(source_dir, output_dir, move_mode=False):
    classifier = BookClassifier()
    event_handler = EbookEventHandler(classifier, output_dir, move_mode)
    observer = Observer()
    observer.schedule(event_handler, source_dir, recursive=True)
    observer.start()
    print(f"Watcher started on: {source_dir}")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
