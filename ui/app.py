"""
ui/app.py
---------
Streamlit UI untuk Olist AI Business Analyst.
API_URL dibaca dari environment variable (default: http://localhost:8000)

Jalankan: streamlit run ui/app.py
"""

import streamlit as st
import requests
import os

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(
    page_title="Olist AI Analyst",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
.route-badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: bold;
    margin-bottom: 8px;
}
.badge-sql   { background: #e3f2fd; color: #1565c0; }
.badge-rag   { background: #e8f5e9; color: #2e7d32; }
.badge-image { background: #fce4ec; color: #880e4f; }
.sql-box {
    background: #f5f5f5;
    border-left: 3px solid #1565c0;
    padding: 8px 12px;
    border-radius: 4px;
    font-family: monospace;
    font-size: 13px;
    overflow-x: auto;
    white-space: pre;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("📊 Olist AI Analyst")
    st.caption("E-Commerce Business Intelligence")
    st.divider()

    # Status sistem
    try:
        health = requests.get(f"{API_URL}/health", timeout=3).json()
        agent_ok = health.get("agent") == "ok"
        db_ok    = "ok" in health.get("sqlite", "")
        qdrant_ok = "ok" in health.get("qdrant", "")
        lf_on    = health.get("langfuse") == "enabled"

        st.markdown("**Status Sistem**")
        st.markdown(f"{'🟢' if agent_ok else '🔴'} AI Agent")
        st.markdown(f"{'🟢' if db_ok else '🔴'} SQLite  —  {health.get('sqlite', '-')}")
        st.markdown(f"{'🟢' if qdrant_ok else '🔴'} Qdrant Cloud")
        st.markdown(f"{'🟢' if lf_on else '⬜'} Langfuse Observability")
    except Exception:
        st.error("⚠️ API tidak dapat dijangkau.\nPastikan server berjalan:\nuvicorn api.main:app --reload")

    st.divider()
    mode = st.radio("Mode", ["💬 Chat", "🖼️ Analisis Gambar"], key="mode")
    st.divider()

    # Contoh pertanyaan
    st.markdown("**💡 Contoh Pertanyaan**")
    examples = {
        "📦 Keterlambatan per kategori": "Kategori produk apa yang paling sering terlambat?",
        "⭐ Seller terbaik":             "Seller mana yang rating dan revenue-nya terbaik?",
        "🏙️ Kota paling aktif":          "10 kota dengan jumlah order terbanyak?",
        "💳 Metode pembayaran":          "Metode pembayaran apa yang paling populer?",
        "😤 Keluhan pelanggan":          "Apa keluhan terbanyak dari pelanggan?",
        "📱 Review elektronik":          "Bagaimana pendapat pelanggan tentang elektronik?",
    }
    for label, q in examples.items():
        if st.button(label, use_container_width=True, key=f"btn_{label}"):
            st.session_state["quick_q"] = q

    st.divider()
    if st.button("🗑️ Hapus Riwayat", use_container_width=True):
        st.session_state["messages"] = []
        st.rerun()

# ── Main ─────────────────────────────────────────────────────────────────────
st.title("📊 Olist AI Business Analyst")
st.caption("Powered by GPT-4o-mini · Qdrant Cloud · Langfuse")

if "messages" not in st.session_state:
    st.session_state["messages"] = []

# Tampilkan riwayat
for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        route = msg.get("route", "")
        if msg["role"] == "assistant":
            if route == "sql":
                st.markdown('<span class="route-badge badge-sql">🗃️ SQL Agent</span>', unsafe_allow_html=True)
            elif route == "rag":
                st.markdown('<span class="route-badge badge-rag">🔍 RAG Agent</span>', unsafe_allow_html=True)
            elif route == "image":
                st.markdown('<span class="route-badge badge-image">🖼️ Image Agent</span>', unsafe_allow_html=True)
        st.write(msg["content"])
        if msg.get("sql"):
            with st.expander("🔍 Lihat Query SQL"):
                st.markdown(f'<div class="sql-box">{msg["sql"]}</div>', unsafe_allow_html=True)

# ── Mode: Chat ───────────────────────────────────────────────────────────────
if mode == "💬 Chat":
    quick_q = st.session_state.pop("quick_q", None)
    prompt = st.chat_input("Tanyakan sesuatu tentang bisnis e-commerce...") or quick_q

    if prompt:
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Menganalisis data..."):
                try:
                    resp = requests.post(
                        f"{API_URL}/chat",
                        json={"question": prompt},
                        timeout=90
                    )
                    resp.raise_for_status()
                    data = resp.json()

                    route = data.get("route", "")
                    if route == "sql":
                        st.markdown('<span class="route-badge badge-sql">🗃️ SQL Agent</span>', unsafe_allow_html=True)
                    elif route == "rag":
                        st.markdown('<span class="route-badge badge-rag">🔍 RAG Agent</span>', unsafe_allow_html=True)

                    answer = data.get("answer", "")
                    sql    = data.get("sql", "")
                    st.write(answer)

                    if sql:
                        with st.expander("🔍 Lihat Query SQL"):
                            st.markdown(f'<div class="sql-box">{sql}</div>', unsafe_allow_html=True)

                    st.session_state["messages"].append({
                        "role": "assistant",
                        "content": answer,
                        "route": route,
                        "sql": sql
                    })

                except requests.exceptions.ConnectionError:
                    st.error("❌ Tidak bisa terhubung ke API.")
                except requests.exceptions.Timeout:
                    st.error("⏱️ Request timeout. Coba lagi.")
                except Exception as e:
                    st.error(f"❌ Error: {e}")

# ── Mode: Gambar ─────────────────────────────────────────────────────────────
elif mode == "🖼️ Analisis Gambar":
    st.subheader("🖼️ Analisis Produk dari Gambar")
    st.info("Upload gambar produk untuk dianalisis dan dicari produk serupa di database.")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        uploaded = st.file_uploader("Upload gambar", type=["jpg", "jpeg", "png", "webp"])
        if uploaded:
            # Reset pointer dulu sebelum st.image() membacanya
            uploaded.seek(0)
            image_bytes = uploaded.read()
            st.image(image_bytes, caption="Preview", width=400)
    
    with col2:
        question = st.text_area(
            "Pertanyaan (opsional)",
            value="Produk apa ini? Adakah yang mirip di database?",
            height=100
        )
    
    if uploaded and st.button("🔍 Analisis", type="primary", use_container_width=True):
        with st.spinner("Menganalisis gambar..."):
            try:
                # Reset pointer lagi sebelum dikirim ke API
                uploaded.seek(0)
                resp = requests.post(
                    f"{API_URL}/chat-with-image",
                    data={"question": question},
                    files={"image": (uploaded.name, uploaded.read(), uploaded.type)},
                    timeout=120
                )
                resp.raise_for_status()
                data = resp.json()
                answer = data.get("answer", "")
                
                st.markdown('<span class="route-badge badge-image">🖼️ Image Agent</span>', unsafe_allow_html=True)
                st.markdown("### 📋 Hasil Analisis")
                st.write(answer)
                
                st.session_state["messages"].append({"role": "user", "content": f"[Gambar: {uploaded.name}] {question}"})
                st.session_state["messages"].append({"role": "assistant", "content": answer, "route": "image"})
            
            except requests.exceptions.ConnectionError:
                st.error("❌ Tidak bisa terhubung ke API.")
            except Exception as e:
                st.error(f"❌ Error: {e}")
