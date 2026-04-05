"""
config.py
---------
Konfigurasi terpusat untuk seluruh aplikasi.
Semua nilai dibaca dari file .env secara otomatis.

Cara pakai di file lain:
    from config import settings
    print(settings.LLM_MODEL)
    print(settings.SQLITE_DB_PATH)
"""

import os
from dotenv import load_dotenv

load_dotenv()

# Coba baca dari Streamlit Secrets jika tersedia
try:
    import streamlit as st
    _secrets = st.secrets
except Exception:
    _secrets = {}

def _get(key: str, default: str = "") -> str:
    """Baca dari env atau Streamlit secrets."""
    return os.getenv(key) or _secrets.get(key, default)


class Settings:
    OPENAI_API_KEY: str = _get("OPENAI_API_KEY")
    LLM_MODEL: str = _get("LLM_MODEL", "gpt-4o-mini")
    EMBEDDING_MODEL: str = _get("EMBEDDING_MODEL", "text-embedding-3-small")
    QDRANT_URL: str = _get("QDRANT_URL")
    QDRANT_API_KEY: str = _get("QDRANT_API_KEY")
    QDRANT_COLLECTION_PRODUCTS: str = _get("QDRANT_COLLECTION_PRODUCTS", "olist_products")
    QDRANT_COLLECTION_REVIEWS: str = _get("QDRANT_COLLECTION_REVIEWS", "olist_reviews")
    LANGFUSE_PUBLIC_KEY: str = _get("LANGFUSE_PUBLIC_KEY")
    LANGFUSE_SECRET_KEY: str = _get("LANGFUSE_SECRET_KEY")
    LANGFUSE_HOST: str = _get("LANGFUSE_HOST", "https://cloud.langfuse.com")
    SQLITE_DB_PATH: str = _get("SQLITE_DB_PATH", "./database/olist.db")
    API_HOST: str = _get("API_HOST", "0.0.0.0")
    API_PORT: int = int(_get("API_PORT", "8000"))
    DEBUG: bool = _get("DEBUG", "false").lower() == "true"
    EMBEDDING_DIM: int = 1536

    @property
    def LANGFUSE_ENABLED(self) -> bool:
        return bool(self.LANGFUSE_PUBLIC_KEY and self.LANGFUSE_SECRET_KEY)

    # ── SQLite ───────────────────────────────────────────────────
    SQLITE_DB_PATH: str = os.getenv("SQLITE_DB_PATH", "./database/olist.db")

    # ── App Config ───────────────────────────────────────────────
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # ── Data Paths ───────────────────────────────────────────────
    DATA_DIR: str = "data"
    DATABASE_DIR: str = "database"

    def validate(self):
        """Cek apakah semua konfigurasi wajib sudah diisi."""
        errors = []
        if not self.OPENAI_API_KEY:
            errors.append("OPENAI_API_KEY belum diset di file .env")
        if not self.QDRANT_URL:
            errors.append("QDRANT_URL belum diset di file .env")
        if not self.QDRANT_API_KEY:
            errors.append("QDRANT_API_KEY belum diset di file .env")
        if errors:
            raise ValueError(
                "❌ Konfigurasi tidak lengkap:\n" + "\n".join(f"  - {e}" for e in errors)
            )
        return True

    def summary(self) -> str:
        """Tampilkan ringkasan konfigurasi (tanpa API key rahasia)."""
        return (
            f"  LLM Model       : {self.LLM_MODEL}\n"
            f"  Embedding Model : {self.EMBEDDING_MODEL}\n"
            f"  Qdrant URL      : {self.QDRANT_URL}\n"
            f"  Collection Prod : {self.QDRANT_COLLECTION_PRODUCTS}\n"
            f"  Collection Rev  : {self.QDRANT_COLLECTION_REVIEWS}\n"
            f"  SQLite Path     : {self.SQLITE_DB_PATH}\n"
            f"  Langfuse        : {'✅ Aktif' if self.LANGFUSE_ENABLED else '⬜ Tidak aktif'}\n"
            f"  Debug Mode      : {self.DEBUG}\n"
        )


# Singleton — import ini dari mana saja
settings = Settings()
