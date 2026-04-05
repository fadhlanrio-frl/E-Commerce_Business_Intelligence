"""
agents/main_agent.py
--------------------
Main Agent: orchestrator yang menggabungkan semua agent.
Menerima pertanyaan, routing, dan dispatch ke agent yang tepat.
"""

import logging
from qdrant_client import QdrantClient
from config import settings
from agents.router_agent import RouterAgent
from agents.sql_agent import SQLAgent
from agents.rag_agent import RAGAgent
from agents.image_agent import ImageAgent
from observability import Trace, log_routing

logger = logging.getLogger(__name__)


def get_qdrant_client() -> QdrantClient:
    """Buat koneksi ke Qdrant Cloud menggunakan konfigurasi dari .env"""
    return QdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY,
    )


class MainAgent:
    def __init__(self, qdrant_client: QdrantClient = None):
        if qdrant_client is None:
            qdrant_client = get_qdrant_client()

        self.router = RouterAgent()
        self.sql_agent = SQLAgent()
        self.rag_agent = RAGAgent(qdrant_client=qdrant_client)
        self.image_agent = ImageAgent(qdrant_client=qdrant_client)
        logger.info(
            f"MainAgent ready | LLM: {settings.LLM_MODEL} | "
            f"Embedding: {settings.EMBEDDING_MODEL} | "
            f"Langfuse: {'on' if settings.LANGFUSE_ENABLED else 'off'}"
        )

    def chat(self, question: str, image_base64: str = None) -> dict:
        """
        Proses pertanyaan end-to-end.

        Returns dict:
          answer  : jawaban final (str)
          route   : agent yang digunakan ("sql"/"rag"/"image")
          sql     : query SQL jika route=sql, kosong jika tidak
          sources : list dokumen jika route=rag/image
          error   : pesan error jika ada
        """
        has_image = bool(image_base64)

        with Trace("main-agent", input={"question": question, "has_image": has_image}) as trace:
            # Step 1: Routing
            route = self.router.route(question, has_image=has_image)
            logger.info(f"Route → '{route}' | Q: {question[:80]}")
            log_routing(question, route, trace)

            # Step 2: Dispatch
            try:
                if route == "sql":
                    result = self.sql_agent.answer(question)
                    out = {
                        "answer": result["answer"],
                        "route": "sql",
                        "sql": result.get("sql", ""),
                        "sources": [],
                        "error": result.get("error", "")
                    }

                elif route == "image":
                    result = self.image_agent.answer(question, image_base64=image_base64)
                    out = {
                        "answer": result["answer"],
                        "route": "image",
                        "sql": "",
                        "sources": result.get("sources", []),
                        "error": ""
                    }

                else:  # rag (default)
                    result = self.rag_agent.answer(question)
                    out = {
                        "answer": result["answer"],
                        "route": "rag",
                        "sql": "",
                        "sources": result.get("sources", []),
                        "error": ""
                    }

                trace.set_output({"answer": out["answer"], "route": route})
                return out

            except Exception as e:
                logger.error(f"MainAgent dispatch error: {e}")
                return {
                    "answer": f"Maaf, terjadi kesalahan: {str(e)}",
                    "route": route,
                    "sql": "",
                    "sources": [],
                    "error": str(e)
                }
