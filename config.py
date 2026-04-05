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


class Settings:
    # ── OpenAI ──────────────────────────────────────────────────
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

    # Dimensi embedding untuk text-embedding-3-small
    EMBEDDING_DIM: int = 1536

    # ── Qdrant Cloud ────────────────────────────────────────────
    QDRANT_URL: str = os.getenv("QDRANT_URL", "")
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
    QDRANT_COLLECTION_PRODUCTS: str = os.getenv("QDRANT_COLLECTION_PRODUCTS", "olist_products")
    QDRANT_COLLECTION_REVIEWS: str = os.getenv("QDRANT_COLLECTION_REVIEWS", "olist_reviews")

    # ── Langfuse (Observability) ─────────────────────────────────
    LANGFUSE_PUBLIC_KEY: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    LANGFUSE_SECRET_KEY: str = os.getenv("LANGFUSE_SECRET_KEY", "")
    LANGFUSE_HOST: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    # Aktifkan Langfuse hanya jika kedua key tersedia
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
