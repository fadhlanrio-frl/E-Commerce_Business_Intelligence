"""
scripts/build_sqlite.py
-----------------------
Membuat database SQLite dari merged_data.csv.
Path database diambil dari SQLITE_DB_PATH di .env
(default: ./database/olist.db)

Jalankan: python scripts/build_sqlite.py
"""

import pandas as pd
import sqlite3
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import settings

DATA_DIR = settings.DATA_DIR
DB_PATH = settings.SQLITE_DB_PATH


def ensure_db_dir():
    """Buat folder database jika belum ada."""
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)


def build_orders_table(df, conn):
    orders_df = df[[
        "order_id", "customer_id", "order_status",
        "order_purchase_timestamp", "order_delivered_customer_date",
        "order_estimated_delivery_date", "delivery_days", "is_late",
        "customer_city", "customer_state",
        "payment_value", "payment_type", "review_score",
    ]].drop_duplicates(subset=["order_id"])
    orders_df.to_sql("orders", conn, if_exists="replace", index=False)
    print(f"  ✅ Tabel 'orders'         : {len(orders_df):,} baris")


def build_order_items_table(df, conn):
    items_df = df[[
        "order_id", "order_item_id", "product_id", "seller_id",
        "price", "freight_value", "product_category_name_english",
    ]].dropna(subset=["order_item_id"])
    items_df.to_sql("order_items", conn, if_exists="replace", index=False)
    print(f"  ✅ Tabel 'order_items'    : {len(items_df):,} baris")


def build_products_table(df, conn):
    products_df = df[[
        "product_id", "product_category_name_english",
        "product_weight_g", "product_length_cm",
        "product_height_cm", "product_width_cm", "price",
    ]].drop_duplicates(subset=["product_id"])
    products_df.to_sql("products", conn, if_exists="replace", index=False)
    print(f"  ✅ Tabel 'products'       : {len(products_df):,} baris")


def build_sellers_table(df, conn):
    sellers_df = df.groupby("seller_id").agg(
        total_orders=("order_id", "nunique"),
        total_items=("order_item_id", "count"),
        avg_review_score=("review_score", "mean"),
        total_revenue=("price", "sum"),
        seller_city=("seller_city", "first"),
        seller_state=("seller_state", "first"),
        late_delivery_rate=("is_late", "mean"),
        avg_delivery_days=("delivery_days", "mean"),
    ).reset_index()
    for col in ["avg_review_score", "late_delivery_rate", "avg_delivery_days", "total_revenue"]:
        sellers_df[col] = sellers_df[col].round(2)
    sellers_df.to_sql("sellers", conn, if_exists="replace", index=False)
    print(f"  ✅ Tabel 'sellers'        : {len(sellers_df):,} baris")


def build_category_stats_table(df, conn):
    cat_df = df.groupby("product_category_name_english").agg(
        total_orders=("order_id", "nunique"),
        total_revenue=("price", "sum"),
        avg_price=("price", "mean"),
        avg_review_score=("review_score", "mean"),
        late_delivery_rate=("is_late", "mean"),
        avg_delivery_days=("delivery_days", "mean"),
    ).reset_index()
    cat_df.columns = [
        "category", "total_orders", "total_revenue",
        "avg_price", "avg_review_score", "late_delivery_rate", "avg_delivery_days"
    ]
    cat_df = cat_df.sort_values("total_orders", ascending=False)
    cat_df.to_sql("category_stats", conn, if_exists="replace", index=False)
    print(f"  ✅ Tabel 'category_stats' : {len(cat_df):,} baris")


def build_city_stats_table(df, conn):
    city_df = df.groupby(["customer_city", "customer_state"]).agg(
        total_orders=("order_id", "nunique"),
        total_customers=("customer_id", "nunique"),
        total_revenue=("payment_value", "sum"),
        avg_review_score=("review_score", "mean"),
    ).reset_index()
    city_df = city_df.sort_values("total_orders", ascending=False)
    city_df.to_sql("city_stats", conn, if_exists="replace", index=False)
    print(f"  ✅ Tabel 'city_stats'     : {len(city_df):,} baris")


def create_indexes(conn):
    cursor = conn.cursor()
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_orders_status   ON orders(order_status)",
        "CREATE INDEX IF NOT EXISTS idx_orders_city     ON orders(customer_city)",
        "CREATE INDEX IF NOT EXISTS idx_items_seller    ON order_items(seller_id)",
        "CREATE INDEX IF NOT EXISTS idx_items_product   ON order_items(product_id)",
        "CREATE INDEX IF NOT EXISTS idx_items_category  ON order_items(product_category_name_english)",
    ]
    for sql in indexes:
        cursor.execute(sql)
    conn.commit()
    print("  ✅ Index database dibuat")


def main():
    merged_path = os.path.join(DATA_DIR, "merged_data.csv")
    if not os.path.exists(merged_path):
        raise FileNotFoundError(
            f"File '{merged_path}' tidak ditemukan!\n"
            "Jalankan dulu: python scripts/prepare_data.py"
        )

    ensure_db_dir()

    print(f"\n📖 Loading merged data...")
    df = pd.read_csv(merged_path)
    print(f"   {len(df):,} baris dimuat")

    print(f"\n🏗️  Membangun SQLite database: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)

    build_orders_table(df, conn)
    build_order_items_table(df, conn)
    build_products_table(df, conn)
    build_sellers_table(df, conn)
    build_category_stats_table(df, conn)
    build_city_stats_table(df, conn)
    create_indexes(conn)

    conn.close()
    db_size = os.path.getsize(DB_PATH) / (1024 * 1024)
    print(f"\n✅ Database siap: {DB_PATH} ({db_size:.1f} MB)")


if __name__ == "__main__":
    main()
