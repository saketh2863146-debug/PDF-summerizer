"""Application configuration and constants."""

import os
from typing import Optional

# File Upload Configuration
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_FILE_SIZE_MB = MAX_FILE_SIZE / (1024 * 1024)

# API Configuration
API_HOST = os.environ.get("API_HOST", "0.0.0.0")
API_PORT = int(os.environ.get("API_PORT", "8000"))
API_TIMEOUT = int(os.environ.get("API_TIMEOUT", "60"))

# LLM Configuration
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen/qwen3-next-80b-a3b-instruct")
LLM_TEMPERATURE = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
LLM_TOP_P = float(os.environ.get("LLM_TOP_P", "1.0"))
LLM_MAX_TOKENS = int(os.environ.get("LLM_MAX_TOKENS", "16384"))

# Text Processing Configuration
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", "200"))
RETRIEVAL_K = int(os.environ.get("RETRIEVAL_K", "5"))
MAX_TEXT_LENGTH = int(os.environ.get("MAX_TEXT_LENGTH", "100000"))

# Data Storage
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

# API Keys
NVIDIA_API_KEY: Optional[str] = os.environ.get("NVIDIA_API_KEY")
OPENAI_API_KEY: Optional[str] = os.environ.get("OPENAI_API_KEY")

def get_api_key() -> str:
    """Get the appropriate API key from environment."""
    api_key = NVIDIA_API_KEY or OPENAI_API_KEY
    if not api_key:
        raise ValueError("No API key found. Set NVIDIA_API_KEY or OPENAI_API_KEY.")
    return api_key
