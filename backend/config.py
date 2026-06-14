"""Application configuration."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Resolve important paths
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

# Load environment variables in a safe, explicit order:
# 1) Project-level .env (optional, shared defaults)
# 2) backend/.env (preferred for backend secrets; overrides project defaults)
load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(BACKEND_DIR / ".env", override=True)

# Groq (strip spaces so .env typos don't cause 401)
GROQ_API_KEY = (os.environ.get("GROQ_API_KEY") or "").strip()
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

# RAG
# Default threshold tuned for semantic routing; can be overridden via env.
SIMILARITY_THRESHOLD = float(os.environ.get("SIMILARITY_THRESHOLD", "0.72"))
TOP_K_RETRIEVAL = int(os.environ.get("TOP_K_RETRIEVAL", "3"))
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

# Paths
KNOWLEDGE_BASE_PATH = PROJECT_ROOT / "data" / "knowledge_base.json"
