"""
api/main.py
-----------
FastAPI app untuk Olist AI Business Analyst.
Semua konfigurasi dibaca dari .env via config.py

Endpoints:
  GET  /                    → Health check
  GET  /health              → Status detail
  POST /chat                → Chat teks
  POST /chat-with-image     → Chat + gambar
  GET  /sample-questions    → Contoh pertanyaan

Jalankan: uvicorn api.main:app --reload --port 8000
"""

import os
import base64
import logging
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import settings
from observability import flush as langfuse_flush

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger(__name__)

app_state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Memulai Olist AI Business Analyst...")
    logger.info(f"\n{settings.summary()}")

    try:
        settings.validate()
    except ValueError as e:
        logger.error(str(e))
        app_state["init_error"] = str(e)
        yield
        return

    try:
        from agents.main_agent import MainAgent
        app_state["agent"] = MainAgent()
        logger.info("✅ MainAgent siap")
    except Exception as e:
        logger.error(f"❌ Gagal menginisialisasi agent: {e}")
        app_state["init_error"] = str(e)

    yield  # Server berjalan

    langfuse_flush()
    logger.info("👋 Server shutdown selesai")
    app_state.clear()


app = FastAPI(
    title="Olist AI Business Analyst",
    description="Multi-agent AI system untuk analisis data e-commerce Olist Brazil.",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic Models ─────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str

    class Config:
        json_schema_extra = {
            "example": {"question": "Kategori apa yang paling sering terlambat?"}
        }


class ChatResponse(BaseModel):
    question: str
    answer: str
    route: str
    sql: str = ""
    error: str = ""


# ── Helpers ─────────────────────────────────────────────────────────────────

def get_agent():
    if "init_error" in app_state:
        raise HTTPException(503, detail=f"Agent error: {app_state['init_error']}")
    if "agent" not in app_state:
        raise HTTPException(503, detail="Agent belum siap. Tunggu beberapa saat.")
    return app_state["agent"]


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    return {
        "status": "running",
        "service": "Olist AI Business Analyst",
        "version": "1.0.0",
        "model": settings.LLM_MODEL,
        "langfuse": settings.LANGFUSE_ENABLED,
    }


@app.get("/health", tags=["Health"])
def health():
    import sqlite3, os
    status = {
        "api": "ok",
        "agent": "unknown",
        "sqlite": "unknown",
        "qdrant": "unknown",
        "langfuse": "enabled" if settings.LANGFUSE_ENABLED else "disabled",
    }

    status["agent"] = "ok" if "agent" in app_state else f"error: {app_state.get('init_error', 'not ready')}"

    try:
        conn = sqlite3.connect(settings.SQLITE_DB_PATH)
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        conn.close()
        status["sqlite"] = f"ok ({count:,} orders)"
    except Exception as e:
        status["sqlite"] = f"error: {e}"

    try:
        if "agent" in app_state:
            agent = app_state["agent"]
            rev_count = agent.rag_agent.qdrant.get_collection(
                settings.QDRANT_COLLECTION_REVIEWS
            ).points_count
            status["qdrant"] = f"ok ({rev_count:,} review vectors)"
    except Exception as e:
        status["qdrant"] = f"error: {e}"

    return status


@app.post("/chat", response_model=ChatResponse, tags=["Chat"])
def chat(request: ChatRequest):
    """Chat dengan AI menggunakan pertanyaan teks."""
    agent = get_agent()
    result = agent.chat(question=request.question)
    return ChatResponse(
        question=request.question,
        answer=result["answer"],
        route=result["route"],
        sql=result.get("sql", ""),
        error=result.get("error", "")
    )


@app.post("/chat-with-image", tags=["Chat"])
async def chat_with_image(
    question: str = Form(default="Produk apa ini? Adakah yang mirip di database?"),
    image: UploadFile = File(...)
):
    """Analisis gambar produk dan cari yang mirip di database."""
    agent = get_agent()

    allowed = {"image/jpeg", "image/png", "image/webp", "image/jpg"}
    if image.content_type not in allowed:
        raise HTTPException(400, detail=f"Format tidak didukung: {image.content_type}")

    image_bytes = await image.read()
    image_base64 = base64.b64encode(image_bytes).decode("utf-8")

    result = agent.chat(question=question, image_base64=image_base64)
    return {
        "question": question,
        "answer": result["answer"],
        "route": result["route"],
        "filename": image.filename
    }


@app.get("/sample-questions", tags=["Info"])
def sample_questions():
    return {
        "sql_questions": [
            "Kategori produk apa yang paling sering mengalami keterlambatan?",
            "Seller mana yang memiliki rating review terbaik?",
            "Seller mana yang tingkat keterlambatannya tertinggi?",
            "10 kota dengan order terbanyak?",
            "Berapa total revenue per kategori produk?",
            "Apa metode pembayaran yang paling populer?",
            "Berapa rata-rata waktu pengiriman dalam hari?",
        ],
        "rag_questions": [
            "Apa keluhan terbanyak dari pelanggan?",
            "Bagaimana pendapat pelanggan tentang produk elektronik?",
            "Apa yang membuat pelanggan memberikan bintang 1?",
            "Apakah pelanggan puas dengan kecepatan pengiriman?",
        ],
        "image_questions": [
            "Produk apa ini dan adakah yang mirip di database?",
            "Cari produk serupa dengan gambar ini",
        ]
    }
