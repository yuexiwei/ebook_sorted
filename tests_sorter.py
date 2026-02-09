import unittest
from unittest.mock import MagicMock, patch
import os
import shutil
import tempfile
from sorter import BookClassifier

class TestBookClassifier(unittest.TestCase):
    def setUp(self):
        self.classifier = BookClassifier()

    def test_determine_topic_filename(self):
        # Python
        self.assertEqual(self.classifier.determine_topic("Learn Python.pdf", ""), "Python")
        self.assertEqual(self.classifier.determine_topic("Deep Learning with PyTorch.epub", ""), "Python")
        
        # Go
        self.assertEqual(self.classifier.determine_topic("The Go Programming Language.pdf", ""), "Go")
        
        # DevOps
        self.assertEqual(self.classifier.determine_topic("Docker for Beginners.pdf", ""), "DevOps")

    def test_determine_topic_content(self):
        # Filename is generic, but content screams Python
        text = "def main(): print('Hello World') import pandas as pd import numpy as np"
        self.assertEqual(self.classifier.determine_topic("book.pdf", text), "Python")
        
        # Database content
        text = "SELECT * FROM users WHERE id = 1; INSERT INTO table VALUES (...)"
        self.assertEqual(self.classifier.determine_topic("db_guide.pdf", text), "Database")
        
    def test_determine_topic_uncategorized(self):
        self.assertEqual(self.classifier.determine_topic("RandomBook.pdf", "Nothing special here."), "Uncategorized")

    def test_process_directory_structure(self):
        # Create a temp dir
        with tempfile.TemporaryDirectory() as temp_dir:
            source = os.path.join(temp_dir, "source")
            output = os.path.join(temp_dir, "output")
            os.makedirs(source)
            
            # Create dummy files
            with open(os.path.join(source, "Python_Guide.pdf"), 'w') as f:
                f.write("dummy")
            
            # Mock extract_text to return something simple (Easy difficulty)
            # Mock determine_topic to be sure (though filename match should work)
            with patch.object(self.classifier, 'extract_text', return_value="The quick brown fox jumps over the lazy dog. " * 20):
                self.classifier.process_directory(source, output)
            
            # Expected: Output/Python/Easy/Python_Guide.pdf
            expected_path = os.path.join(output, "Python", "Easy", "Python_Guide.pdf")

            self.assertTrue(os.path.exists(expected_path))

if __name__ == '__main__':
    unittest.main()
