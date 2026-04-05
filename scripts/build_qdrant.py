"""
scripts/build_qdrant.py
-----------------------
Membuat embedding dari teks review & produk, lalu menyimpannya
ke Qdrant Cloud (URL & API key diambil dari .env).

Dua collection yang dibuat:
  - olist_reviews  : embedding dari teks review pelanggan
  - olist_products : embedding dari deskripsi produk

Jalankan: python scripts/build_qdrant.py

CATATAN BIAYA:
  text-embedding-3-small ≈ $0.02 per 1 juta token
  Dataset ~100K review ≈ $0.10–$0.30 USD
  Gunakan SAMPLE_SIZE untuk membatasi saat development.
"""

import pandas as pd
import os
import sys
import time
from typing import Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import settings

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from openai import OpenAI

# Jumlah dokumen per batch (jaga agar tidak kena rate limit)
BATCH_SIZE = 50

# Set None untuk proses semua data, angka untuk dev/testing
SAMPLE_SIZE: Optional[int] = 3000


def get_qdrant_client() -> QdrantClient:
    """Buat koneksi ke Qdrant Cloud."""
    print(f"\n🌐 Menghubungkan ke Qdrant Cloud: {settings.QDRANT_URL}")
    client = QdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY,
    )
    # Test koneksi
    client.get_collections()
    print("   ✅ Koneksi Qdrant Cloud berhasil")
    return client


def get_embeddings(texts: list[str], client: OpenAI) -> list[list[float]]:
    """Buat embedding dari list teks."""
    response = client.embeddings.create(
        input=texts,
        model=settings.EMBEDDING_MODEL
    )
    return [item.embedding for item in response.data]


def upsert_batch(
    qdrant: QdrantClient,
    collection_name: str,
    docs: list[dict],
    openai_client: OpenAI,
    id_offset: int = 0
):
    """Proses dokumen dalam batch dan upsert ke Qdrant."""
    total = len(docs)
    total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE

    for i in range(0, total, BATCH_SIZE):
        batch = docs[i:i + BATCH_SIZE]
        texts = [d["text"] for d in batch]

        try:
            embeddings = get_embeddings(texts, openai_client)
        except Exception as e:
            print(f"   ⚠️  Error embedding batch {i//BATCH_SIZE + 1}: {e}. Retry...")
            time.sleep(5)
            embeddings = get_embeddings(texts, openai_client)

        points = [
            PointStruct(
                id=id_offset + i + local_idx,
                vector=embedding,
                payload=doc["metadata"]
            )
            for local_idx, (doc, embedding) in enumerate(zip(batch, embeddings))
        ]

        qdrant.upsert(collection_name=collection_name, points=points)
        current = i // BATCH_SIZE + 1
        print(f"   Batch {current}/{total_batches} ✓  ({i + len(batch):,}/{total:,} dokumen)")

        if i + BATCH_SIZE < total:
            time.sleep(0.3)  # Rate limit protection


def ensure_collection(qdrant: QdrantClient, name: str, recreate: bool = False):
    """Buat collection jika belum ada, atau hapus & buat ulang."""
    existing = [c.name for c in qdrant.get_collections().collections]
    if name in existing:
        if recreate:
            qdrant.delete_collection(name)
            print(f"   🗑️  Collection '{name}' dihapus (recreate=True)")
        else:
            print(f"   ℹ️  Collection '{name}' sudah ada, skip pembuatan")
            return False  # Sudah ada, tidak perlu upsert ulang

    qdrant.create_collection(
        collection_name=name,
        vectors_config=VectorParams(
            size=settings.EMBEDDING_DIM,
            distance=Distance.COSINE
        )
    )
    print(f"   ✅ Collection '{name}' dibuat (dim={settings.EMBEDDING_DIM})")
    return True  # Baru dibuat, perlu diisi


def build_review_documents(df: pd.DataFrame) -> list[dict]:
    """Buat dokumen untuk collection olist_reviews."""
    print(f"\n📝 Membuat dokumen reviews...")
    reviews_raw = pd.read_csv(os.path.join(settings.DATA_DIR, "order_reviews.csv"))
    reviews_raw = reviews_raw.dropna(subset=["review_comment_message"])
    reviews_raw = reviews_raw[reviews_raw["review_comment_message"].str.strip() != ""]

    reviews_enriched = reviews_raw.merge(
        df[["order_id", "product_category_name_english", "seller_id",
            "customer_city", "delivery_days", "is_late"]].drop_duplicates("order_id"),
        on="order_id", how="left"
    )

    if SAMPLE_SIZE:
        reviews_enriched = reviews_enriched.head(SAMPLE_SIZE)
        print(f"   Mode dev: {SAMPLE_SIZE} review pertama")

    docs = []
    for _, row in reviews_enriched.iterrows():
        late_info = "terlambat" if row.get("is_late") == 1 else "tepat waktu"
        days = int(row["delivery_days"]) if pd.notna(row.get("delivery_days")) and row["delivery_days"] > 0 else -1
        delivery_str = f"{days} hari ({late_info})" if days > 0 else "tidak diketahui"

        text = (
            f"Kategori: {row.get('product_category_name_english', 'unknown')}\n"
            f"Skor review: {row['review_score']}/5\n"
            f"Pengiriman: {delivery_str}\n"
            f"Kota: {row.get('customer_city', 'unknown')}\n"
            f"Judul: {row.get('review_comment_title', '')}\n"
            f"Review: {row['review_comment_message']}"
        ).strip()

        docs.append({
            "text": text,
            "metadata": {
                "text": text,
                "order_id": str(row["order_id"]),
                "review_score": float(row["review_score"]),
                "category": str(row.get("product_category_name_english", "unknown")),
                "customer_city": str(row.get("customer_city", "unknown")),
                "is_late": int(row.get("is_late", 0)),
                "delivery_days": float(days),
            }
        })

    print(f"   ✅ {len(docs):,} dokumen review siap")
    return docs


def build_product_documents(df: pd.DataFrame) -> list[dict]:
    """Buat dokumen untuk collection olist_products."""
    print(f"\n📦 Membuat dokumen produk...")
    products_df = df[[
        "product_id", "product_category_name_english",
        "product_weight_g", "price", "review_score",
    ]].drop_duplicates(subset=["product_id"]).dropna(subset=["product_id"])

    if SAMPLE_SIZE:
        products_df = products_df.head(SAMPLE_SIZE)

    docs = []
    for _, row in products_df.iterrows():
        text = (
            f"Produk kategori: {row.get('product_category_name_english', 'unknown')}\n"
            f"Harga: R${row.get('price', 0):.2f}\n"
            f"Berat: {row.get('product_weight_g', 0):.0f} gram\n"
            f"Rating rata-rata: {row.get('review_score', 0):.1f}/5"
        )
        docs.append({
            "text": text,
            "metadata": {
                "text": text,
                "product_id": str(row["product_id"]),
                "category": str(row.get("product_category_name_english", "unknown")),
                "price": float(row.get("price", 0)),
                "weight_g": float(row.get("product_weight_g", 0)),
                "avg_review_score": float(row.get("review_score", 0)),
            }
        })

    print(f"   ✅ {len(docs):,} dokumen produk siap")
    return docs


def main(recreate: bool = False):
    """
    Build semua collection di Qdrant Cloud.
    
    Args:
        recreate: True = hapus collection lama & buat ulang
    """
    openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
    qdrant = get_qdrant_client()

    merged_path = os.path.join(settings.DATA_DIR, "merged_data.csv")
    if not os.path.exists(merged_path):
        raise FileNotFoundError(
            f"'{merged_path}' tidak ditemukan!\n"
            "Jalankan dulu: python scripts/prepare_data.py"
        )

    df = pd.read_csv(merged_path)

    # ── Collection: Reviews ──────────────────────────────────────
    print(f"\n{'='*50}")
    print(f"Collection: {settings.QDRANT_COLLECTION_REVIEWS}")
    print('='*50)
    created = ensure_collection(qdrant, settings.QDRANT_COLLECTION_REVIEWS, recreate=recreate)
    if created:
        review_docs = build_review_documents(df)
        print(f"\n⚡ Upload ke Qdrant Cloud...")
        upsert_batch(qdrant, settings.QDRANT_COLLECTION_REVIEWS, review_docs, openai_client)
    count = qdrant.get_collection(settings.QDRANT_COLLECTION_REVIEWS).points_count
    print(f"\n✅ {settings.QDRANT_COLLECTION_REVIEWS}: {count:,} vectors")

    # ── Collection: Products ─────────────────────────────────────
    print(f"\n{'='*50}")
    print(f"Collection: {settings.QDRANT_COLLECTION_PRODUCTS}")
    print('='*50)
    created = ensure_collection(qdrant, settings.QDRANT_COLLECTION_PRODUCTS, recreate=recreate)
    if created:
        product_docs = build_product_documents(df)
        print(f"\n⚡ Upload ke Qdrant Cloud...")
        upsert_batch(
            qdrant, settings.QDRANT_COLLECTION_PRODUCTS, product_docs, openai_client,
            id_offset=100_000  # Hindari ID collision dengan reviews
        )
    count = qdrant.get_collection(settings.QDRANT_COLLECTION_PRODUCTS).points_count
    print(f"\n✅ {settings.QDRANT_COLLECTION_PRODUCTS}: {count:,} vectors")

    print(f"\n🎉 Semua collection berhasil dibangun di Qdrant Cloud!")
    print(f"   Dashboard: https://cloud.qdrant.io")


if __name__ == "__main__":
    # Ganti recreate=True jika ingin rebuild dari awal
    main(recreate=False)
