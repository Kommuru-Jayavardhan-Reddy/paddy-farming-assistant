"""
Advisory Module Package Entrypoint
Exposes the knowledge base indexing and retrieval functions for Step 8.
"""

import sys
from pathlib import Path

# Ensure backend is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.knowledge_base import (
    KnowledgeBaseService,
    retrieve_disease_knowledge,
    normalize_disease_name,
    DISEASE_NAME_MAP,
    DISEASE_DISPLAY_NAMES,
)
from app.services.advisory_service import (
    AdvisoryService,
    get_disease_advisory,
)
from app.services.qa_service import (
    QAService,
    answer_farmer_question,
)

__all__ = [
    "KnowledgeBaseService",
    "retrieve_disease_knowledge",
    "normalize_disease_name",
    "DISEASE_NAME_MAP",
    "DISEASE_DISPLAY_NAMES",
    "AdvisoryService",
    "get_disease_advisory",
    "QAService",
    "answer_farmer_question",
]
