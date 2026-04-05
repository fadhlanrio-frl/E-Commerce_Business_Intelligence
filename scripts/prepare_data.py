"""
scripts/prepare_data.py
-----------------------
Menggabungkan semua file CSV dataset Olist e-commerce menjadi satu
dataframe yang bersih dan siap diproses.

Jalankan: python scripts/prepare_data.py
"""

import pandas as pd
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import settings

DATA_DIR = settings.DATA_DIR


def load_csv(filename: str) -> pd.DataFrame:
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"File tidak ditemukan: {path}\n"
            f"Pastikan dataset CSV ada di folder '{DATA_DIR}/'"
        )
    df = pd.read_csv(path)
    print(f"  ✅ {filename}: {len(df):,} baris, {len(df.columns)} kolom")
    return df


def load_and_merge() -> pd.DataFrame:
    print("\n📂 Loading dataset...")
    customers      = load_csv("customers.csv")
    orders         = load_csv("orders.csv")
    items          = load_csv("order_items.csv")
    payments       = load_csv("order_payments.csv")
    reviews        = load_csv("order_reviews.csv")
    products       = load_csv("products.csv")
    sellers        = load_csv("sellers.csv")
    category_trans = load_csv("category_name_translation.csv")

    print("\n🔗 Menggabungkan tabel...")

    # Terjemahkan kategori produk Portugis → Inggris
    products = products.merge(category_trans, on="product_category_name", how="left")

    # Satu payment per order (ada yang cicilan, ambil total)
    payments_agg = payments.groupby("order_id").agg(
        payment_value=("payment_value", "sum"),
        payment_type=("payment_type", "first"),
        payment_installments=("payment_installments", "max")
    ).reset_index()

    # Rata-rata review per order
    reviews_agg = reviews.groupby("order_id").agg(
        review_score=("review_score", "mean"),
        review_comment_message=("review_comment_message", "first")
    ).reset_index()

    # Merge semua
    df = orders.merge(customers, on="customer_id", how="left")
    df = df.merge(items, on="order_id", how="left")
    df = df.merge(products, on="product_id", how="left")
    df = df.merge(sellers, on="seller_id", how="left")
    df = df.merge(payments_agg, on="order_id", how="left")
    df = df.merge(reviews_agg, on="order_id", how="left")

    print("\n🧹 Membersihkan data...")

    df["product_category_name_english"] = (
        df["product_category_name_english"]
        .fillna(df["product_category_name"])
        .fillna("unknown")
    )
    df["review_score"] = df["review_score"].fillna(df["review_score"].median())
    df["review_comment_message"] = df["review_comment_message"].fillna("")

    date_cols = [
        "order_purchase_timestamp", "order_approved_at",
        "order_delivered_carrier_date", "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for col in date_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    df["delivery_days"] = (
        df["order_delivered_customer_date"] - df["order_purchase_timestamp"]
    ).dt.days

    df["is_late"] = (
        df["order_delivered_customer_date"] > df["order_estimated_delivery_date"]
    ).astype(int)

    df["delivery_days"] = df["delivery_days"].fillna(-1)
    df["is_late"] = df["is_late"].fillna(0).astype(int)
    df["price"] = df["price"].fillna(0)
    df["payment_value"] = df["payment_value"].fillna(0)
    df["freight_value"] = df["freight_value"].fillna(0)

    return df


def main():
    df = load_and_merge()
    output_path = os.path.join(DATA_DIR, "merged_data.csv")
    df.to_csv(output_path, index=False)

    print(f"\n✅ Selesai!")
    print(f"   Total baris          : {len(df):,}")
    print(f"   Total kolom          : {len(df.columns)}")
    print(f"   Output               : {output_path}")
    print(f"\n📊 Statistik cepat:")
    print(f"   Total orders         : {df['order_id'].nunique():,}")
    print(f"   Total pelanggan      : {df['customer_id'].nunique():,}")
    print(f"   Total seller         : {df['seller_id'].nunique():,}")
    print(f"   Total produk         : {df['product_id'].nunique():,}")
    print(f"   Rata-rata review     : {df['review_score'].mean():.2f}/5.0")
    print(f"   Pesanan terlambat    : {df['is_late'].sum():,} ({df['is_late'].mean()*100:.1f}%)")


if __name__ == "__main__":
    main()
