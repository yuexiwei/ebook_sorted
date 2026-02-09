import os
import shutil
import re
import fitz  # PyMuPDF
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import textstat
from langdetect import detect, LangDetectException
from tqdm import tqdm
import warnings

# Suppress ebooklib warnings
warnings.filterwarnings("ignore", category=UserWarning, module='ebooklib')
warnings.filterwarnings("ignore", category=FutureWarning, module='ebooklib')

class BookClassifier:
    def __init__(self):
        self.supported_extensions = {'.pdf', '.epub', '.mobi'}
        self.topic_keywords = {
            'Python': [r'python', r'django', r'flask', r'pandas', r'numpy', r'scikit', r'pytorch', r'tensorflow', r'fastapi'],
            'Go': [r'golang', r'\bgo\b', r'gopher', r'goroutine'],
            'Rust': [r'\brust\b', r'cargo', r'crate'],
            'Java': [r'\bjava\b', r'spring boot', r'jvm', r'kotlin'],
            'JavaScript': [r'javascript', r'typescript', r'react', r'vue', r'angular', r'node\.?js', r'express\.?js'],
            'C_Cpp': [r'\bc\+\+', r'cpp', r'\bc\b', r'c programming', r'c#', r'\.net'],
            'DevOps': [r'docker', r'kubernetes', r'k8s', r'ansible', r'terraform', r'jenkins', r'ci/cd', r'linux', r'bash', r'aws', r'azure', r'cloud'],
            'Data_AI': [r'data science', r'machine learning', r'deep learning', r'neural network', r'artificial intelligence', r'\bai\b', r'statistics', r'llm', r'gpt'],
            'Database': [r'\bsql\b', r'postgres', r'mysql', r'mongodb', r'redis', r'database', r'oracle', r'select', r'insert', r'update', r'delete', r'query'],
            'Algorithms': [r'algorithm', r'data structure', r'leetcode'],
            'Security': [r'security', r'hacking', r'penetration', r'cryptography', r'cyber'],
        }

    def extract_text(self, filepath):
        """Extracts text from the ebook file based on extension."""
        ext = os.path.splitext(filepath)[1].lower()
        text = ""

        try:
            if ext == '.pdf':
                text = self._extract_pdf(filepath)
            elif ext == '.epub':
                text = self._extract_epub(filepath)
            elif ext == '.mobi':
                pass # MOBI support limited
        except Exception as e:
            print(f"Error extracting {filepath}: {e}")
        
        return text

    def _extract_pdf(self, filepath):
        text = ""
        try:
            with fitz.open(filepath) as doc:
                # Read first 15 pages to improve keyword hit rate
                for i in range(min(15, len(doc))): 
                    text += doc[i].get_text() + " "
        except Exception:
            pass
        return text

    def _extract_epub(self, filepath):
        text = ""
        try:
            # EbookLib doesn't support 'with' context manager directly in older versions, 
            # but reading it is safe.
            book = epub.read_epub(filepath)
            count = 0
            for item in book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    soup = BeautifulSoup(item.get_content(), 'html.parser')
                    text += soup.get_text() + " "
                    count += 1
                    if count > 10: 
                        break
        except Exception:
            pass
        return text

    def determine_topic(self, filename, text):
        """
        Determines the topic based on filename (primary) and text content (secondary).
        """
        # 1. Check Filename
        fname_lower = filename.lower()
        for topic, keywords in self.topic_keywords.items():
            for kw in keywords:
                if re.search(kw, fname_lower):
                    return topic
        
        # 2. Check Content (if text is available)
        if text:
            text_lower = text.lower()[:5000] # Check first 5000 chars
            scores = {topic: 0 for topic in self.topic_keywords}
            
            for topic, keywords in self.topic_keywords.items():
                for kw in keywords:
                    if re.search(kw, text_lower):
                        scores[topic] += 1
            
            # Get max score
            best_topic = max(scores, key=scores.get)
            if scores[best_topic] > 0:
                return best_topic
            else:
                pass # print(f"No keywords found in text range: {text_lower[:100]}...")

        return "Uncategorized"

    def analyze_difficulty(self, text):
        if not text or len(text.strip()) < 50:
            return "Unknown"

        # Check for non-English first to avoid bad Flesch scores
        try:
            lang = detect(text[:1000])
            if lang != 'en':
                return f"Language_{lang.upper()}"
        except LangDetectException:
            pass

        try:
            score = textstat.flesch_kincaid_grade(text)
            if score < 6:
                return "Easy"
            elif score < 12:
                return "Medium"
            else:
                return "Hard"
        except Exception:
            return "Unknown"

    def process_directory(self, source_dir, output_dir, move_mode=False):
        files_to_process = []
        for root, dirs, files in os.walk(source_dir):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in self.supported_extensions:
                    files_to_process.append(os.path.join(root, file))

        print(f"Found {len(files_to_process)} compatible files.")
        
        for filepath in tqdm(files_to_process, desc="Processing eBooks"):
            filename = os.path.basename(filepath)
            
            try:
                # Extract
                text = self.extract_text(filepath)
                
                # Classify
                topic = self.determine_topic(filename, text)
                difficulty = self.analyze_difficulty(text)
                
                # Destination: Output/Topic/Difficulty/Filename
                # If non-English, it might return "Language_ZH" as difficulty. 
                # We can keep that structure: Output/Topic/Language_ZH/Filename
                
                dest_folder = os.path.join(output_dir, topic, difficulty)
                os.makedirs(dest_folder, exist_ok=True)
                dest_path = os.path.join(dest_folder, filename)
                
                # Handle potential duplicate filenames
                if os.path.exists(dest_path):
                    base, ext = os.path.splitext(filename)
                    dest_path = os.path.join(dest_folder, f"{base}_duplicate{ext}")

                # Action
                if move_mode:
                    shutil.move(filepath, dest_path)
                else:
                    shutil.copy2(filepath, dest_path)
                    
            except Exception as e:
                print(f"Error processing {filename}: {e}")
