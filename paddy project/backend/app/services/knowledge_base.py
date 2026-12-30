"""
Paddy Farming Assistant - Advisory Knowledge Base & Embedding Service (Step 8)
Builds and queries the searchable disease knowledge base using ChromaDB and all-MiniLM-L6-v2 embeddings.
Operates 100% locally on CPU without external API dependencies.
"""

import os
import re
import io
import logging
import threading
from collections import OrderedDict
from pathlib import Path
from typing import List, Dict, Any, Optional, Union

from app import config

# Set offline environment defaults for Hugging Face without overriding explicit env configuration
os.environ.setdefault("HF_HUB_OFFLINE", config.HF_HUB_OFFLINE)
os.environ.setdefault("TRANSFORMERS_OFFLINE", config.TRANSFORMERS_OFFLINE)

import chromadb
from chromadb.config import Settings
import pypdf
import docx
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

# Base Directories & Environment-Configurable Paths
BACKEND_DIR = config.BACKEND_DIR
BASE_PROJECT_DIR = config.BASE_PROJECT_DIR
DEFAULT_CHROMA_DIR = config.CHROMA_DIR
DEFAULT_SOURCES_DIR = config.AGRICULTURAL_SOURCES_DIR

COLLECTION_NAME = "paddy_disease_knowledge"
EMBEDDING_MODEL_NAME = config.EMBEDDING_MODEL_NAME_OR_PATH

# Canonical Disease Mapping
DISEASE_NAME_MAP = {
    "bacterial_leaf_blight": "bacterial_leaf_blight",
    "bacterial blight": "bacterial_leaf_blight",
    "blb": "bacterial_leaf_blight",
    "bacterial_leaf_streak": "bacterial_leaf_streak",
    "bacterial leaf streak": "bacterial_leaf_streak",
    "leaf_streak": "bacterial_leaf_streak",
    "leaf streak": "bacterial_leaf_streak",
    "bls": "bacterial_leaf_streak",
    "bacterial_panicle_blight": "bacterial_panicle_blight",
    "bacterial panicle blight": "bacterial_panicle_blight",
    "panicle blight": "bacterial_panicle_blight",
    "bpb": "bacterial_panicle_blight",
    "blast": "blast",
    "leaf blast": "blast",
    "collar blast": "blast",
    "brown_spot": "brown_spot",
    "brown spot": "brown_spot",
    "dead_heart": "dead_heart",
    "dead heart": "dead_heart",
    "stem borer": "dead_heart",
    "stem_borer": "dead_heart",
    "yellow stem borer": "dead_heart",
    "downy_mildew": "downy_mildew",
    "downy mildew": "downy_mildew",
    "hispa": "hispa",
    "rice hispa": "hispa",
    "leaf_scald": "leaf_scald",
    "leaf scald": "leaf_scald",
    "leaf_smut": "leaf_smut",
    "leaf smut": "leaf_smut",
    "false smut": "false_smut",
    "false_smut": "false_smut",
    "normal": "normal",
    "healthy": "normal",
    "sheath_blight": "sheath_blight",
    "sheath blight": "sheath_blight",
    "tungro": "tungro",
    "rice tungro": "tungro",
    "general_cultivation": "general_cultivation",
    "fertilizer schedule": "general_cultivation",
    "fertilizer_schedule": "general_cultivation",
    "general paddy fertilizer": "general_cultivation",
    "irrigation": "irrigation",
    "water management": "irrigation",
    "water_management": "irrigation",
    "awd": "irrigation",
    "nutrient_deficiency": "nutrient_deficiency",
    "nitrogen deficiency": "nutrient_deficiency",
    "nitrogen_deficiency": "nutrient_deficiency",
    "crop_growth": "crop_growth",
    "crop growth": "crop_growth",
    "best practices": "crop_growth",
}

# Display Title Mapping
DISEASE_DISPLAY_NAMES = {
    "bacterial_leaf_blight": "Bacterial Leaf Blight",
    "bacterial_leaf_streak": "Bacterial Leaf Streak",
    "bacterial_panicle_blight": "Bacterial Panicle Blight",
    "blast": "Blast (Leaf and Collar)",
    "brown_spot": "Brown Spot",
    "dead_heart": "Rice Yellow Stem Borer (Dead Heart)",
    "downy_mildew": "Rice Downy Mildew",
    "hispa": "Rice Hispa",
    "leaf_scald": "Leaf Scald",
    "leaf_smut": "Leaf Smut",
    "false_smut": "False Smut",
    "normal": "Healthy Rice Leaf (Normal Class)",
    "sheath_blight": "Sheath Blight",
    "tungro": "Rice Tungro Disease",
    "general_cultivation": "General Paddy Fertilizer & Cultivation Practices",
    "irrigation": "Paddy Water Management & Irrigation (AWD)",
    "nutrient_deficiency": "Paddy Nitrogen & Nutrient Deficiency Management",
    "crop_growth": "Paddy Crop Growth & Best Management Practices",
}


def normalize_disease_name(disease_input: str) -> str:
    """Normalizes any user or model input into a canonical disease key."""
    if not disease_input:
        return "unknown"
    clean = disease_input.strip().lower().replace("-", " ").replace("_", " ")
    return DISEASE_NAME_MAP.get(clean, DISEASE_NAME_MAP.get(disease_input.strip().lower(), clean))


class KnowledgeBaseService:
    """
    Manages embedding generation, indexing, persistent ChromaDB storage,
    and disease-restricted semantic search for paddy farming advisory.
    """

    _instance: Optional["KnowledgeBaseService"] = None

    def __init__(self, chroma_dir: Optional[Path] = None, sources_dir: Optional[Path] = None):
        self.chroma_dir = chroma_dir or config.CHROMA_DIR
        self.sources_dir = sources_dir or config.AGRICULTURAL_SOURCES_DIR

        self._embedding_model: Optional[SentenceTransformer] = None
        self._chroma_client: Optional[chromadb.PersistentClient] = None
        self._collection = None
        self._query_emb_cache: OrderedDict[str, List[float]] = OrderedDict()
        self._cache_lock = threading.Lock()
        self._query_cache_max_size: int = 256

    def _get_query_embedding(self, query_text: str) -> List[float]:
        """Returns cached CPU query embedding or encodes once and caches it."""
        cache_key = " ".join(query_text.strip().lower().split())
        with self._cache_lock:
            cached = self._query_emb_cache.get(cache_key)
            if cached is not None:
                self._query_emb_cache.move_to_end(cache_key)
                return cached

        embedding = self.embedding_model.encode([query_text], show_progress_bar=False)[0].tolist()
        with self._cache_lock:
            self._query_emb_cache[cache_key] = embedding
            self._query_emb_cache.move_to_end(cache_key)
            if len(self._query_emb_cache) > self._query_cache_max_size:
                self._query_emb_cache.popitem(last=False)
        return embedding

    @classmethod
    def get_instance(cls) -> "KnowledgeBaseService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @property
    def embedding_model(self) -> SentenceTransformer:
        """Lazy-loads SentenceTransformer model locally on CPU."""
        if self._embedding_model is None:
            logger.info("Loading sentence-transformers/%s on CPU...", EMBEDDING_MODEL_NAME)
            self._embedding_model = SentenceTransformer(
                EMBEDDING_MODEL_NAME,
                device="cpu",
                local_files_only=True,
            )
            logger.info("SentenceTransformer model loaded successfully.")
        return self._embedding_model

    @property
    def chroma_client(self) -> chromadb.PersistentClient:
        """Initializes persistent ChromaDB client."""
        if self._chroma_client is None:
            self.chroma_dir.mkdir(parents=True, exist_ok=True)
            self._chroma_client = chromadb.PersistentClient(
                path=str(self.chroma_dir),
                settings=Settings(anonymized_telemetry=False),
            )
        return self._chroma_client

    @property
    def collection(self):
        """Retrieves or creates the advisory knowledge collection."""
        if self._collection is None:
            self._collection = self.chroma_client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"description": "Paddy disease advisory knowledge base"},
            )
        return self._collection

    @staticmethod
    def clean_text(text: str) -> str:
        """Strips web print artifacts and redundant page footers."""
        lines = []
        for line in text.splitlines():
            s = line.strip()
            if not s:
                continue
            if "www.knowledgebank.irri.org" in s or "IRRI Rice Knowledge Bank" in s:
                continue
            if re.match(r"^\d{1,2}/\d{1,2}/\d{2,4}", s):
                continue
            lines.append(s)
        return "\n".join(lines)

    @staticmethod
    def split_into_sentences(text: str) -> List[str]:
        """Splits cleaned text into sentences without truncating middle clauses."""
        paragraphs = text.split("\n")
        sentences = []
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            s_list = re.split(r"(?<=[.!?])\s+", para)
            for s in s_list:
                s = s.strip()
                if s:
                    sentences.append(s)
        return sentences

    def chunk_document(
        self,
        text: str,
        disease_name: str,
        target_words: int = 250,
        overlap_words: int = 40,
    ) -> List[str]:
        """
        Chunks text into blocks of ~200-300 words with 30-50 words of overlap.
        Preserves complete sentences and context.
        """
        sentences = self.split_into_sentences(text)
        total_words = len(" ".join(sentences).split())
        if total_words < 200:
            return [" ".join(sentences)]

        chunks = []
        current_sentences = []
        current_words = 0
        i = 0

        while i < len(sentences):
            sent = sentences[i]
            sent_words = len(sent.split())
            current_sentences.append(sent)
            current_words += sent_words

            if current_words >= target_words and i < len(sentences) - 1:
                chunk_str = " ".join(current_sentences)
                chunks.append(chunk_str)

                # Collect trailing sentences for overlap (approx. 30-50 words)
                overlap_sentences = []
                overlap_count = 0
                for s in reversed(current_sentences):
                    w = len(s.split())
                    if overlap_count + w <= overlap_words or not overlap_sentences:
                        overlap_sentences.insert(0, s)
                        overlap_count += w
                    else:
                        break
                current_sentences = list(overlap_sentences)
                current_words = sum(len(s.split()) for s in current_sentences)

            i += 1

        if current_sentences:
            chunk_str = " ".join(current_sentences)
            if len(chunk_str.split()) < 80 and chunks:
                chunks[-1] = chunks[-1] + " " + chunk_str
            else:
                chunks.append(chunk_str)

        return chunks

    def extract_source_records(self) -> List[Dict[str, Any]]:
        """
        Reads and extracts disease text and metadata from all 13 source files
        in the Agriculture Sources directory.
        """
        if not self.sources_dir.exists():
            raise FileNotFoundError(f"Agriculture Sources directory not found at: {self.sources_dir}")

        records = []
        file_list = sorted(self.sources_dir.iterdir())

        for file_path in file_list:
            if file_path.name.startswith("."):
                continue

            raw_text = ""
            source_type = file_path.suffix.lower().lstrip(".")

            if source_type == "pdf":
                reader = pypdf.PdfReader(file_path)
                pages_text = []
                for p_idx, p in enumerate(reader.pages):
                    pt = p.extract_text() or ""
                    pages_text.append(pt)
                raw_text = "\n".join(pages_text)
                page_info = f"1-{len(reader.pages)}"
            elif source_type in ("txt", "md"):
                raw_text = file_path.read_text(encoding="utf-8", errors="ignore")
                page_info = "Record 1"
            elif source_type in ("docx", "doc"):
                doc = docx.Document(file_path)
                raw_text = "\n".join([p.text for p in doc.paragraphs if p.text])
                page_info = "Section 1"
            else:
                continue

            # Check if this is a comprehensive multi-disease markdown document
            if source_type == "md" and re.search(r"^##\s+\d+\.", raw_text, re.MULTILINE):
                sections = re.split(r"(?m)(?=^##\s+\d+\.)", raw_text)
                for s_idx, sec in enumerate(sections):
                    sec_clean = self.clean_text(sec).strip()
                    if not sec_clean:
                        continue
                    first_line = sec_clean.split("\n", 1)[0].strip()
                    key_match = re.search(r"\*\*Canonical Model Key\*\*:\s*`?([a-zA-Z0-9_]+)`?", sec_clean)
                    if key_match:
                        sec_disease = key_match.group(1).strip()
                    else:
                        sec_disease = "general_cultivation"

                    sec_display = DISEASE_DISPLAY_NAMES.get(sec_disease, first_line.replace("#", "").strip())
                    page_ref = f"{file_path.name} ({sec_display})"
                    records.append({
                        "file_name": file_path.name,
                        "file_path": str(file_path),
                        "source_type": "md",
                        "page_info": page_ref,
                        "disease": sec_disease,
                        "disease_name": sec_display,
                        "text": sec_clean,
                        "word_count": len(sec_clean.split()),
                    })
                continue

            cleaned_text = self.clean_text(raw_text)
            if not cleaned_text.strip():
                continue

            # Identify canonical disease
            stem_lower = file_path.stem.lower()
            matched_disease = None
            for key, canonical in DISEASE_NAME_MAP.items():
                if key in stem_lower:
                    matched_disease = canonical
                    break

            if not matched_disease:
                matched_disease = "normal" if "healthy" in stem_lower or "normal" in stem_lower else "unknown"

            display_name = DISEASE_DISPLAY_NAMES.get(matched_disease, file_path.stem)

            records.append({
                "file_name": file_path.name,
                "file_path": str(file_path),
                "source_type": source_type,
                "page_info": page_info,
                "disease": matched_disease,
                "disease_name": display_name,
                "text": cleaned_text,
                "word_count": len(cleaned_text.split()),
            })

        return records

    def build_and_index_knowledge_base(self) -> Dict[str, Any]:
        """
        Extracts records, creates chunks, computes embeddings, and indexes
        idempotently into persistent ChromaDB.
        """
        records = self.extract_source_records()
        total_records = len(records)

        all_chunk_ids = []
        all_chunk_texts = []
        all_metadatas = []
        total_chunks = 0

        for r_idx, rec in enumerate(records):
            chunks = self.chunk_document(rec["text"], rec["disease"])
            file_clean = re.sub(r"[^a-zA-Z0-9]+", "_", rec["file_name"].lower()).strip("_")

            for c_idx, chunk_text in enumerate(chunks):
                chunk_id = f"{rec['disease']}_{file_clean[:15]}_r{r_idx+1}_c{c_idx+1}"
                words = len(chunk_text.split())

                meta = {
                    "disease": rec["disease"],
                    "disease_name": rec["disease_name"],
                    "source_file": rec["file_name"],
                    "source_type": rec["source_type"],
                    "page_reference": rec["page_info"],
                    "chunk_index": c_idx + 1,
                    "total_chunks_in_file": len(chunks),
                    "word_count": words,
                }

                all_chunk_ids.append(chunk_id)
                all_chunk_texts.append(chunk_text)
                all_metadatas.append(meta)
                total_chunks += 1

        # Generate embeddings in local CPU batches
        logger.info("Computing embeddings for %d chunks using %s on CPU...", total_chunks, EMBEDDING_MODEL_NAME)
        embeddings = self.embedding_model.encode(all_chunk_texts, batch_size=16, show_progress_bar=False)

        # Upsert into ChromaDB (ensures repeatable, idempotent indexing without duplicates)
        self.collection.upsert(
            ids=all_chunk_ids,
            documents=all_chunk_texts,
            embeddings=embeddings.tolist(),
            metadatas=all_metadatas,
        )

        logger.info("Successfully indexed %d chunks across %d disease records.", total_chunks, total_records)
        return {
            "status": "success",
            "records_extracted": total_records,
            "total_chunks": total_chunks,
            "collection_count": self.collection.count(),
            "chroma_store_path": str(self.chroma_dir),
            "embedding_model": EMBEDDING_MODEL_NAME,
        }

    def retrieve(
        self,
        query: str,
        disease_name: Optional[str] = None,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        """
        Searches the knowledge base for relevant agricultural advice.
        If disease_name is supplied, strictly filters by that disease category.
        If disease_name is omitted or None, performs open semantic search across all records.

        Args:
            query: Farmer's question or topic.
            disease_name: Optional detected paddy disease name or class identifier.
            top_k: Number of relevant chunks to retrieve.

        Returns:
            Dict containing retrieved chunks, sources, and status.
        """
        clean_query = query.strip()

        if not clean_query:
            return {
                "status": "empty_query",
                "message": "Please provide a valid question to search the knowledge base.",
                "chunks": [],
            }

        # Determine filter
        where_filter = None
        canonical_disease = "all"
        display_name = "Paddy Farming Knowledge Base"

        if disease_name and disease_name.strip() and disease_name.strip().lower() not in ("all", "none", "unknown"):
            normalized = normalize_disease_name(disease_name)
            if normalized != "unknown":
                canonical_disease = normalized
                where_filter = {"disease": canonical_disease}
                display_name = DISEASE_DISPLAY_NAMES.get(canonical_disease, canonical_disease)

        total_docs = self.collection.count()
        if total_docs == 0:
            return {
                "status": "no_match",
                "message": f"No sufficiently relevant information found for '{disease_name or 'paddy query'}' in the indexed knowledge base.",
                "disease": canonical_disease,
                "chunks": [],
            }

        # Reuse cached query embedding on CPU when available
        query_embedding = self._get_query_embedding(clean_query)
        n_fetch = min(max(top_k * 2, 4), total_docs)

        # Query ChromaDB with disease metadata pre-filter when provided
        if where_filter:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_fetch,
                where=where_filter,
            )
        else:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_fetch,
            )

        retrieved_chunks = []
        seen_normalized_texts = set()
        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0] if "distances" in results else [0.0] * len(ids)

        for i in range(len(ids)):
            doc_text = docs[i] or ""
            norm_text = " ".join(doc_text.split()).lower()
            if not norm_text or norm_text in seen_normalized_texts:
                continue

            meta = metas[i] if i < len(metas) else {}
            source_file = str(meta.get("source_file", "Unknown"))
            if canonical_disease == "leaf_smut" and "false smut" in source_file.lower():
                continue

            dist = distances[i] if i < len(distances) else 0.0
            # Normalized similarity score for L2 or cosine distance
            score = round(max(0.0, 1.0 - (dist / 2.0)), 4) if dist is not None else 1.0

            seen_normalized_texts.add(norm_text)
            retrieved_chunks.append({
                "chunk_id": ids[i],
                "text": doc_text,
                "disease": meta.get("disease", canonical_disease),
                "disease_name": meta.get("disease_name", canonical_disease),
                "source_file": source_file,
                "source_type": meta.get("source_type", "pdf"),
                "page_reference": meta.get("page_reference", "N/A"),
                "similarity_score": score,
            })
            if len(retrieved_chunks) >= top_k:
                break

        if not retrieved_chunks:
            return {
                "status": "no_match",
                "message": f"No sufficiently relevant information found for '{disease_name or 'paddy query'}' in the indexed knowledge base.",
                "disease": canonical_disease,
                "chunks": [],
            }

        return {
            "status": "success",
            "disease": canonical_disease,
            "disease_name": display_name,
            "query": clean_query,
            "total_retrieved": len(retrieved_chunks),
            "chunks": retrieved_chunks,
        }


# Global Reusable Retrieval Function
def retrieve_disease_knowledge(
    question: str,
    disease_name: Optional[str] = None,
    top_k: int = 3,
) -> Dict[str, Any]:
    """
    Step 8 & Step 10 Reusable Retrieval Function.
    Accepts farmer's question and optional disease name, encodes with all-MiniLM-L6-v2,
    searches ChromaDB knowledge base (optionally filtered by disease), and returns relevant chunks.
    """
    service = KnowledgeBaseService.get_instance()
    return service.retrieve(query=question, disease_name=disease_name, top_k=top_k)
