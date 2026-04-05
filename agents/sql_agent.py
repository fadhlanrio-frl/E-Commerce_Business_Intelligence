"""
agents/sql_agent.py
-------------------
SQL Agent mengubah pertanyaan natural language → SQL → hasil → ringkasan.
Database path diambil dari SQLITE_DB_PATH di .env
"""

import sqlite3
import logging
from openai import OpenAI
from config import settings
from observability import Trace, observe

logger = logging.getLogger(__name__)

SCHEMA_DESCRIPTION = """
SQLite Database: Olist Brazilian E-Commerce

TABLE orders:
  order_id, customer_id, order_status, order_purchase_timestamp,
  order_delivered_customer_date, order_estimated_delivery_date,
  delivery_days REAL, is_late INTEGER (1=terlambat, 0=tepat waktu),
  customer_city, customer_state,
  payment_value REAL, payment_type TEXT, review_score REAL (1.0–5.0)

TABLE order_items:
  order_id, order_item_id, product_id, seller_id,
  price REAL, freight_value REAL, product_category_name_english TEXT

TABLE products:
  product_id, product_category_name_english,
  product_weight_g, product_length_cm, product_height_cm, product_width_cm, price REAL

TABLE sellers:
  seller_id, total_orders INTEGER, total_items INTEGER,
  avg_review_score REAL, total_revenue REAL,
  seller_city, seller_state,
  late_delivery_rate REAL (0.0–1.0), avg_delivery_days REAL

TABLE category_stats:
  category, total_orders INTEGER, total_revenue REAL,
  avg_price REAL, avg_review_score REAL,
  late_delivery_rate REAL, avg_delivery_days REAL

TABLE city_stats:
  customer_city, customer_state,
  total_orders INTEGER, total_customers INTEGER,
  total_revenue REAL, avg_review_score REAL
"""

SQL_SYSTEM_PROMPT = f"""Kamu adalah SQL expert untuk database e-commerce Olist Brazil.
Buat query SQLite yang tepat untuk menjawab pertanyaan bisnis.

{SCHEMA_DESCRIPTION}

Rules:
1. Kembalikan HANYA query SQL, tanpa penjelasan, tanpa backticks
2. Gunakan LIMIT 20 untuk query yang menghasilkan banyak baris
3. Gunakan ROUND(nilai, 2) untuk angka desimal
4. Gunakan ORDER BY untuk hasil yang bermakna
5. Untuk late_delivery_rate: sudah 0.0–1.0 (0.15 = 15%)
6. "Terbaik" → ORDER BY ... DESC; "Terburuk" → ORDER BY ... ASC
"""

SUMMARY_SYSTEM_PROMPT = """Kamu adalah AI Business Analyst e-commerce profesional.
Rangkum hasil query SQL menjadi insight bisnis yang jelas dalam bahasa Indonesia.
Sorot temuan penting, gunakan angka spesifik, dan berikan konteks bisnis yang relevan.
Maksimal 5–7 kalimat atau bullet points.
"""


class SQLAgent:
    def __init__(self):
        self.db_path = settings.SQLITE_DB_PATH
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)

    @observe(name="sql-generate")
    def generate_sql(self, question: str) -> str:
        response = self.client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": SQL_SYSTEM_PROMPT},
                {"role": "user", "content": question}
            ],
            temperature=0,
            max_tokens=500
        )
        sql = response.choices[0].message.content.strip()
        return sql.replace("```sql", "").replace("```", "").strip()

    def execute_query(self, sql: str) -> tuple[list[dict], str]:
        import os
        if not os.path.exists(self.db_path):
            return [], f"Database tidak ditemukan: {self.db_path}. Jalankan scripts/build_sqlite.py"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            cursor = conn.cursor()
            cursor.execute(sql)
            return [dict(row) for row in cursor.fetchall()], ""
        except sqlite3.Error as e:
            logger.error(f"SQL Error: {e}\nQuery: {sql}")
            return [], str(e)
        finally:
            conn.close()

    @observe(name="sql-summarize")
    def summarize_results(self, question: str, sql: str, results: list[dict]) -> str:
        response = self.client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                {"role": "user", "content": (
                    f"Pertanyaan: {question}\n\n"
                    f"Query SQL:\n{sql}\n\n"
                    f"Hasil ({len(results)} baris):\n{str(results[:20])}"
                )}
            ],
            max_tokens=600
        )
        return response.choices[0].message.content

    def answer(self, question: str) -> dict:
        with Trace("sql-agent", input={"question": question}) as trace:
            try:
                sql = self.generate_sql(question)
                logger.info(f"Generated SQL: {sql}")

                results, error = self.execute_query(sql)
                if error:
                    answer = f"Maaf, terjadi kesalahan saat menjalankan query: {error}"
                    trace.set_output({"answer": answer, "error": error})
                    return {"answer": answer, "sql": sql, "results": [], "error": error}

                if not results:
                    answer = "Tidak ada data yang ditemukan untuk pertanyaan ini."
                    trace.set_output({"answer": answer})
                    return {"answer": answer, "sql": sql, "results": [], "error": ""}

                answer = self.summarize_results(question, sql, results)
                trace.set_output({"answer": answer, "row_count": len(results)})
                return {"answer": answer, "sql": sql, "results": results, "error": ""}

            except Exception as e:
                logger.error(f"SQLAgent error: {e}")
                return {"answer": f"Kesalahan internal: {e}", "sql": "", "results": [], "error": str(e)}
