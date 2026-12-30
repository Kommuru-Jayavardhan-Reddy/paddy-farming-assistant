"""
Script to build and index the Paddy Disease Knowledge Base into ChromaDB.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.knowledge_base import KnowledgeBaseService

if __name__ == "__main__":
    print("==========================================================")
    print("BUILDING PADDY DISEASE KNOWLEDGE BASE (STEP 8)")
    print("==========================================================")
    service = KnowledgeBaseService.get_instance()
    result = service.build_and_index_knowledge_base()
    print("Indexing Complete!")
    print(f"Status: {result['status']}")
    print(f"Records Extracted: {result['records_extracted']}")
    print(f"Total Chunks Generated: {result['total_chunks']}")
    print(f"ChromaDB Store Path: {result['chroma_store_path']}")
    print(f"Collection Count: {result['collection_count']}")
    print(f"Embedding Model: {result['embedding_model']}")
