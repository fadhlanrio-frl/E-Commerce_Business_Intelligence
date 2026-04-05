"""
config.py — Konfigurasi terpusat.
Membaca dari .env (lokal) atau Streamlit Secrets (cloud) secara otomatis.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def _get(key: str, default: str = "") -> str:
    """Baca dari env variable, fallback ke Streamlit secrets, lalu default."""
    val = os.getenv(key)
    if val:
        return val
    try:
        import streamlit as st
        val = st.secrets.get(key)
        if val:
            return str(val)
    except Exception:
        pass
    return default


class Settings:
    # ── OpenAI ──────────────────────────────────────────────────
    OPENAI_API_KEY: str      = _get("OPENAI_API_KEY")
    LLM_MODEL: str           = _get("LLM_MODEL", "gpt-4o-mini")
    EMBEDDING_MODEL: str     = _get("EMBEDDING_MODEL", "text-embedding-3-small")
    EMBEDDING_DIM: int       = 1536

    # ── Qdrant Cloud ────────────────────────────────────────────
    QDRANT_URL: str          = _get("QDRANT_URL")
    QDRANT_API_KEY: str      = _get("QDRANT_API_KEY")
    QDRANT_COLLECTION_PRODUCTS: str = _get("QDRANT_COLLECTION_PRODUCTS", "olist_products")
    QDRANT_COLLECTION_REVIEWS: str  = _get("QDRANT_COLLECTION_REVIEWS", "olist_reviews")

    # ── Langfuse ────────────────────────────────────────────────
    LANGFUSE_PUBLIC_KEY: str = _get("LANGFUSE_PUBLIC_KEY")
    LANGFUSE_SECRET_KEY: str = _get("LANGFUSE_SECRET_KEY")
    LANGFUSE_HOST: str       = _get("LANGFUSE_HOST", "https://cloud.langfuse.com")

    @property
    def LANGFUSE_ENABLED(self) -> bool:
        return bool(self.LANGFUSE_PUBLIC_KEY and self.LANGFUSE_SECRET_KEY)

    # ── SQLite ───────────────────────────────────────────────────
    SQLITE_DB_PATH: str      = _get("SQLITE_DB_PATH", "./database/olist.db")

    # ── App ─────────────────────────────────────────────────────
    API_HOST: str            = _get("API_HOST", "0.0.0.0")
    API_PORT: int            = int(_get("API_PORT", "8000"))
    DEBUG: bool              = _get("DEBUG", "false").lower() == "true"
    DATA_DIR: str            = "data"
    DATABASE_DIR: str        = "database"

    def validate(self):
        errors = []
        if not self.OPENAI_API_KEY:
            errors.append("OPENAI_API_KEY belum diset")
        if not self.QDRANT_URL:
            errors.append("QDRANT_URL belum diset")
        if not self.QDRANT_API_KEY:
            errors.append("QDRANT_API_KEY belum diset")
        if errors:
            raise ValueError("❌ Konfigurasi tidak lengkap:\n" + "\n".join(f"  - {e}" for e in errors))
        return True

    def summary(self) -> str:
        return (
            f"  LLM Model   : {self.LLM_MODEL}\n"
            f"  Embedding   : {self.EMBEDDING_MODEL}\n"
            f"  Qdrant URL  : {self.QDRANT_URL}\n"
            f"  SQLite Path : {self.SQLITE_DB_PATH}\n"
            f"  Langfuse    : {'✅ Aktif' if self.LANGFUSE_ENABLED else '⬜ Tidak aktif'}\n"
        )


settings = Settings()

