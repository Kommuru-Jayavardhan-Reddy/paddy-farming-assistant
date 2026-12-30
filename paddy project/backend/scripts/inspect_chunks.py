import os
import sys
import json

sys.path.insert(0, r"c:\paddy project")
sys.path.insert(0, r"c:\paddy project\backend")
os.environ["HF_HUB_OFFLINE"] = "1"
from backend.app.services.knowledge_base import KnowledgeBaseService

kb = KnowledgeBaseService()
collection = kb.collection
print(f"Total chunks in Chroma: {collection.count()}")

results = collection.get(include=["metadatas", "documents"])
chunks_by_disease = {}
for doc, meta, cid in zip(results["documents"], results["metadatas"], results["ids"]):
    dis = meta.get("disease", "unknown")
    if dis not in chunks_by_disease:
        chunks_by_disease[dis] = []
    chunks_by_disease[dis].append({
        "id": cid,
        "source": meta.get("source_file"),
        "chunk_index": meta.get("chunk_index"),
        "word_count": meta.get("word_count"),
        "preview": doc[:200]
    })

for dis, clist in sorted(chunks_by_disease.items()):
    print(f"\n=== Disease: {dis} ({len(clist)} chunks) ===")
    for c in clist:
        print(f"  [{c['id']}] (File: {c['source']}, Words: {c['word_count']})")
        print(f"    Preview: {c['preview'].strip()}...")
