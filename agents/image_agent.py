"""
agents/image_agent.py
---------------------
Image Agent: analisis gambar produk dengan GPT-4o Vision,
lalu cari produk mirip di Qdrant Cloud (collection olist_products).
"""

import logging
from openai import OpenAI
from qdrant_client import QdrantClient
from config import settings
from agents.rag_agent import RAGAgent
from observability import Trace

logger = logging.getLogger(__name__)

VISION_PROMPT = """Kamu adalah asisten pencarian produk e-commerce.
Analisis gambar produk yang diberikan dan buat deskripsi detail untuk pencarian.

Fokus pada:
1. Jenis/tipe produk
2. Kategori (elektronik, fashion, furnitur, mainan, dll)
3. Warna, bahan, atau karakteristik visual utama
4. Fungsi atau kegunaan produk
5. Estimasi segmen harga

Berikan deskripsi dalam 2–3 kalimat yang kaya kata kunci untuk pencarian.
"""


class ImageAgent:
    def __init__(self, qdrant_client: QdrantClient):
        self.openai = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.rag_agent = RAGAgent(qdrant_client)
        # Vision memerlukan model yang support image, bukan gpt-4.5-nano
        self.vision_model = "gpt-4o-mini"

    def describe_image(self, image_base64: str, mime_type: str = "image/jpeg") -> str:
        try:
            response = self.openai.chat.completions.create(
                model=self.vision_model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_base64}"}},
                        {"type": "text", "text": VISION_PROMPT}
                    ]
                }],
                max_tokens=300
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"Vision API error: {e}")
            return "Produk tidak dapat dianalisis dari gambar"

    def answer(self, question: str, image_base64: str = None) -> dict:
        with Trace("image-agent", input={"question": question, "has_image": bool(image_base64)}) as trace:
            if image_base64:
                description = self.describe_image(image_base64)
                logger.info(f"Image description: {description}")

                search_query = f"{question} {description}"
                rag_result = self.rag_agent.answer(search_query, top_k=5)

                answer = (
                    f"**Analisis Gambar:**\n{description}\n\n"
                    f"**Produk Serupa di Database:**\n{rag_result['answer']}"
                )
                trace.set_output({"answer": answer})
                return {"answer": answer, "description": description, "sources": rag_result.get("sources", [])}
            else:
                rag_result = self.rag_agent.answer(question, top_k=5)
                trace.set_output({"answer": rag_result["answer"]})
                return {"answer": rag_result["answer"], "description": "", "sources": rag_result.get("sources", [])}
