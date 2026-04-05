"""
agents/rag_agent.py
-------------------
RAG Agent: cari review relevan dari Qdrant Cloud, lalu jawab
pertanyaan berdasarkan konteks tersebut.
Menggunakan QDRANT_COLLECTION_REVIEWS dari .env
"""

import logging
from openai import OpenAI
from qdrant_client import QdrantClient
from config import settings
from observability import Trace, observe

logger = logging.getLogger(__name__)

RAG_SYSTEM_PROMPT = """Kamu adalah AI Business Analyst untuk platform e-commerce Olist Brazil.
Tugasmu menganalisis review dan feedback pelanggan untuk memberikan insight bisnis yang berguna.

Panduan:
- Jawab HANYA berdasarkan konteks review yang diberikan
- Gunakan bahasa Indonesia yang profesional
- Identifikasi pola dan tema utama dari review
- Sebutkan contoh spesifik jika relevan
- Berikan insight yang actionable untuk bisnis
- Jika data tidak cukup, katakan dengan jelas
"""


class RAGAgent:
    def __init__(self, qdrant_client: QdrantClient):
        self.qdrant = qdrant_client
        self.openai = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.collection = settings.QDRANT_COLLECTION_REVIEWS

    @observe(name="rag-embed-query")
    def _get_embedding(self, query: str) -> list[float]:
        response = self.openai.embeddings.create(
            input=query,
            model=settings.EMBEDDING_MODEL
        )
        return response.data[0].embedding

    def search(self, query: str, top_k: int = 8) -> list[dict]:
        try:
            vector = self._get_embedding(query)
            results = self.qdrant.search(
                collection_name=self.collection,
                query_vector=vector,
                limit=top_k
            )
            return [
                {
                    "text": hit.payload.get("text", ""),
                    "score": round(hit.score, 3),
                    "category": hit.payload.get("category", ""),
                    "review_score": hit.payload.get("review_score", 0),
                    "customer_city": hit.payload.get("customer_city", ""),
                    "is_late": hit.payload.get("is_late", 0),
                }
                for hit in results
            ]
        except Exception as e:
            logger.error(f"Qdrant search error: {e}")
            return []

    @observe(name="rag-generate")
    def _generate_answer(self, question: str, context: str) -> str:
        response = self.openai.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": RAG_SYSTEM_PROMPT},
                {"role": "user", "content": f"Konteks review:\n\n{context}\n\nPertanyaan: {question}"}
            ],
            max_tokens=700
        )
        return response.choices[0].message.content

    def answer(self, question: str, top_k: int = 8) -> dict:
        with Trace("rag-agent", input={"question": question}) as trace:
            docs = self.search(question, top_k=top_k)

            if not docs:
                answer = "Maaf, tidak ditemukan review yang relevan untuk pertanyaan ini."
                trace.set_output({"answer": answer, "num_sources": 0})
                return {"answer": answer, "sources": [], "num_sources": 0}

            context_parts = [
                f"[Review {i} | Kategori: {d['category']} | Skor: {d['review_score']}/5]\n{d['text']}"
                for i, d in enumerate(docs, 1)
            ]
            context = "\n\n---\n\n".join(context_parts)

            answer = self._generate_answer(question, context)
            trace.set_output({"answer": answer, "num_sources": len(docs)})
            return {"answer": answer, "sources": docs, "num_sources": len(docs)}
