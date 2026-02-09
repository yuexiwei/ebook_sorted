import argparse
import os
import sys
from sorter import BookClassifier

def main():
    parser = argparse.ArgumentParser(description="Organize eBooks by Type and Difficulty.")
    parser.add_argument("source_dir", help="Directory container ebooks to sort")
    parser.add_argument("output_dir", help="Directory where sorted books will be placed")
    parser.add_argument("--move", action="store_true", help="Move files instead of copying (WARNING: Deletes originals)")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.source_dir):
        print(f"Error: Source directory '{args.source_dir}' does not exist.")
        sys.exit(1)
        
    print(f"Scanning: {args.source_dir}")
    print(f"Output to: {args.output_dir}")
    print(f"Mode: {'MOVE' if args.move else 'COPY'}")
    
    classifier = BookClassifier()
    classifier.process_directory(args.source_dir, args.output_dir, move_mode=args.move)
    
    print("\nProcessing complete!")

if __name__ == "__main__":
    main()
