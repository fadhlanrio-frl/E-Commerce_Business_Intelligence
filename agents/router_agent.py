"""
agents/router_agent.py
----------------------
Router Agent mengklasifikasikan pertanyaan dan menentukan
agent mana yang paling tepat menjawab.
"""

import logging
from openai import OpenAI
from config import settings

logger = logging.getLogger(__name__)

ROUTER_SYSTEM_PROMPT = """Kamu adalah router untuk sistem AI Business Analyst e-commerce Olist (Brazil).
Tugasmu HANYA menentukan jenis agent yang tepat untuk menjawab pertanyaan.

Jawab dengan SATU KATA saja (tanpa tanda baca, lowercase):

- "sql"   → pertanyaan tentang angka, jumlah, total, rata-rata, revenue,
             waktu pengiriman, performa seller, ranking, lokasi/kota,
             distribusi, tren, perbandingan data terstruktur
- "rag"   → pertanyaan tentang review pelanggan, keluhan, kepuasan,
             pendapat, komentar, kualitas produk, pengalaman berbelanja,
             sentimen, apa yang dikatakan pelanggan
- "image" → ada gambar, atau mencari produk berdasarkan foto/visual

Contoh:
Q: "Berapa total revenue bulan ini?"                          → sql
Q: "Seller mana yang paling banyak order?"                    → sql
Q: "Kategori apa yang paling sering terlambat?"               → sql
Q: "Apa keluhan terbanyak pelanggan?"                         → rag
Q: "Bagaimana pendapat pelanggan tentang elektronik?"         → rag
Q: "Cari produk yang mirip dengan gambar ini"                 → image
"""


class RouterAgent:
    def __init__(self):
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)

    def route(self, question: str, has_image: bool = False) -> str:
        if has_image:
            return "image"
        try:
            response = self.client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
                    {"role": "user", "content": question}
                ],
                max_tokens=10,
                temperature=0
            )
            result = response.choices[0].message.content.strip().lower()
            if result not in {"sql", "rag", "image"}:
                logger.warning(f"Router returned '{result}', defaulting to 'rag'")
                return "rag"
            return result
        except Exception as e:
            logger.error(f"Router error: {e}")
            return "rag"
