# 📊 Olist AI Business Analyst

Sistem AI multi-agent untuk menganalisis data e-commerce Olist Brazil dan menjawab pertanyaan bisnis secara otomatis.

## 🔑 Stack Teknologi

| Komponen | Tools |
|----------|-------|
| LLM | GPT-4o-mini |
| Embedding | text-embedding-3-small |
| Vector DB | Qdrant Cloud |
| SQL DB | SQLite |
| Observability | Langfuse |
| API | FastAPI |
| UI | Streamlit |
| Deploy | Docker + Google Cloud Run |

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone <repo-url>
cd ecommerce-ai
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Konfigurasi .env

```bash
cp .env.example .env
# Edit .env — isi semua nilai (sudah ada template lengkap)
```

Nilai yang WAJIB diisi:
- `OPENAI_API_KEY`
- `QDRANT_URL`
- `QDRANT_API_KEY`

Langfuse opsional tapi sangat direkomendasikan untuk monitoring.

### 3. Taruh Dataset CSV di folder `data/`

```
data/
├── customers.csv
├── orders.csv
├── order_items.csv
├── order_payments.csv
├── order_reviews.csv
├── products.csv
├── sellers.csv
└── category_name_translation.csv
```

Dataset: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

### 4. Persiapkan Data (jalankan sekali)

```bash
# Gabungkan semua CSV
python scripts/prepare_data.py

# Buat SQLite database (disimpan ke ./database/olist.db)
python scripts/build_sqlite.py

# Buat embeddings & upload ke Qdrant Cloud
python scripts/build_qdrant.py
```

### 5. Jalankan

**Terminal 1:**
```bash
uvicorn api.main:app --reload --port 8000
```

**Terminal 2:**
```bash
streamlit run ui/app.py
```

Buka: http://localhost:8501

---

## 🐳 Docker

```bash
# Pastikan data sudah disiapkan (langkah 4 di atas)
docker-compose up --build

# Akses:
# API       → http://localhost:8000
# API Docs  → http://localhost:8000/docs
# UI        → http://localhost:8501
```

---

## ☁️ Deploy ke Google Cloud Run

```bash
# 1. Setup
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com containerregistry.googleapis.com

# 2. Build & push
docker build -t gcr.io/YOUR_PROJECT_ID/olist-ai .
docker push gcr.io/YOUR_PROJECT_ID/olist-ai

# 3. Deploy
gcloud run deploy olist-ai \
  --image gcr.io/YOUR_PROJECT_ID/olist-ai \
  --platform managed \
  --region asia-southeast1 \
  --allow-unauthenticated \
  --memory 2Gi --cpu 2 --timeout 120 \
  --set-env-vars OPENAI_API_KEY=...,QDRANT_URL=...,QDRANT_API_KEY=...,...
```

---

## 📡 API Endpoints

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/` | Info service |
| `GET` | `/health` | Status semua komponen |
| `POST` | `/chat` | Chat teks |
| `POST` | `/chat-with-image` | Chat + gambar |
| `GET` | `/sample-questions` | Contoh pertanyaan |
| `GET` | `/docs` | Swagger UI otomatis |

---

## 💡 Contoh Pertanyaan

**SQL Agent (data terstruktur):**
- "Kategori apa yang paling sering terlambat?"
- "Seller mana dengan revenue tertinggi?"
- "10 kota dengan order terbanyak?"
- "Metode pembayaran paling populer?"

**RAG Agent (review pelanggan):**
- "Apa keluhan terbanyak pelanggan?"
- "Bagaimana kepuasan pelanggan terhadap elektronik?"
- "Apa yang membuat pelanggan beri bintang 1?"

---

## 📁 Struktur Project

```
ecommerce-ai/
├── config.py               ← Konfigurasi terpusat (baca dari .env)
├── observability.py         ← Integrasi Langfuse
├── data/                   ← CSV dataset (taruh di sini)
├── database/               ← SQLite database (auto-generated)
├── scripts/
│   ├── prepare_data.py     ← Gabungkan CSV
│   ├── build_sqlite.py     ← Buat SQLite DB
│   └── build_qdrant.py     ← Buat vector embeddings → Qdrant Cloud
├── agents/
│   ├── main_agent.py       ← Orchestrator
│   ├── router_agent.py     ← Klasifikasi pertanyaan
│   ├── sql_agent.py        ← Natural language → SQL
│   ├── rag_agent.py        ← Pencarian review semantik
│   └── image_agent.py      ← Analisis gambar (Vision)
├── api/main.py             ← FastAPI app
├── ui/app.py               ← Streamlit UI
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## ⚠️ Catatan Penting

1. **Jangan commit .env** ke Git — sudah ada di `.gitignore`
2. **Langfuse gratis** di cloud.langfuse.com — sangat berguna untuk debug LLM calls
3. **Qdrant Cloud** ada free tier 1GB — cukup untuk dataset ini
4. **SAMPLE_SIZE** di `build_qdrant.py` — set `None` untuk proses semua data, angka untuk dev
5. **Model Vision** — ImageAgent menggunakan `gpt-4o-mini` (bukan gpt-4.5-nano) karena butuh dukungan image
