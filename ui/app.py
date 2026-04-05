"""
ui/app.py — Streamlit UI untuk Olist AI Business Analyst.
Memanggil agent LANGSUNG tanpa FastAPI — cocok untuk Streamlit Cloud.
"""
import streamlit as st
import os, sys, base64

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

st.set_page_config(page_title="Olist AI Analyst", page_icon="📊", layout="wide")

st.markdown("""
<style>
.route-badge { display:inline-block; padding:2px 10px; border-radius:12px; font-size:12px; font-weight:bold; margin-bottom:8px; }
.badge-sql   { background:#e3f2fd; color:#1565c0; }
.badge-rag   { background:#e8f5e9; color:#2e7d32; }
.badge-image { background:#fce4ec; color:#880e4f; }
.sql-box { background:#f5f5f5; border-left:3px solid #1565c0; padding:8px 12px; border-radius:4px; font-family:monospace; font-size:13px; overflow-x:auto; white-space:pre; }
</style>
""", unsafe_allow_html=True)


@st.cache_resource(show_spinner="Menginisialisasi AI Agent...")
def load_agent():
    from agents.main_agent import MainAgent
    return MainAgent()


def get_agent():
    try:
        return load_agent()
    except Exception as e:
        st.error(f"❌ Gagal menginisialisasi agent: {e}")
        st.info("Pastikan semua API key sudah diisi di Streamlit Secrets (Settings → Secrets).")
        st.stop()


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("📊 Olist AI Analyst")
    st.caption("E-Commerce Business Intelligence")
    st.divider()

    try:
        from config import settings
        st.markdown("**Status Konfigurasi**")
        st.markdown(f"{'🟢' if settings.OPENAI_API_KEY else '🔴'} OpenAI API Key")
        st.markdown(f"{'🟢' if settings.QDRANT_URL else '🔴'} Qdrant Cloud")
        st.markdown(f"{'🟢' if settings.QDRANT_API_KEY else '🔴'} Qdrant API Key")
        st.markdown(f"{'🟢' if settings.LANGFUSE_ENABLED else '⬜'} Langfuse")
        st.caption(f"Model: `{settings.LLM_MODEL}`")
    except Exception as e:
        st.error(f"Config error: {e}")

    st.divider()
    mode = st.radio("Mode", ["💬 Chat", "🖼️ Analisis Gambar"], key="mode")
    st.divider()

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


# ── Mode: Chat ────────────────────────────────────────────────────────────────
if mode == "💬 Chat":
    quick_q = st.session_state.pop("quick_q", None)
    prompt = st.chat_input("Tanyakan sesuatu tentang bisnis e-commerce...") or quick_q

    if prompt:
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Menganalisis data..."):
                result = get_agent().chat(question=prompt)

            route  = result.get("route", "")
            answer = result.get("answer", "")
            sql    = result.get("sql", "")

            if route == "sql":
                st.markdown('<span class="route-badge badge-sql">🗃️ SQL Agent</span>', unsafe_allow_html=True)
            elif route == "rag":
                st.markdown('<span class="route-badge badge-rag">🔍 RAG Agent</span>', unsafe_allow_html=True)

            st.write(answer)
            if sql:
                with st.expander("🔍 Lihat Query SQL"):
                    st.markdown(f'<div class="sql-box">{sql}</div>', unsafe_allow_html=True)

            st.session_state["messages"].append({"role": "assistant", "content": answer, "route": route, "sql": sql})


# ── Mode: Analisis Gambar ─────────────────────────────────────────────────────
elif mode == "🖼️ Analisis Gambar":
    st.subheader("🖼️ Analisis Produk dari Gambar")
    st.info("Upload gambar produk untuk dianalisis dan dicari produk serupa di database.")

    col1, col2 = st.columns([1, 1])
    with col1:
        uploaded = st.file_uploader("Upload gambar", type=["jpg","jpeg","png","webp"])
        if uploaded:
            st.image(uploaded, caption="Preview", width=350)

    with col2:
        question = st.text_area("Pertanyaan (opsional)",
                                value="Produk apa ini? Adakah yang mirip di database?",
                                height=100)
        if uploaded and st.button("🔍 Analisis", type="primary", use_container_width=True):
            with st.spinner("Menganalisis gambar dengan GPT-4o Vision..."):
                img_b64 = base64.b64encode(uploaded.read()).decode("utf-8")
                result = get_agent().chat(question=question, image_base64=img_b64)

            answer = result.get("answer", "")
            st.markdown('<span class="route-badge badge-image">🖼️ Image Agent</span>', unsafe_allow_html=True)
            st.markdown("### 📋 Hasil Analisis")
            st.write(answer)

            st.session_state["messages"].append({"role": "user", "content": f"[Gambar: {uploaded.name}] {question}"})
            st.session_state["messages"].append({"role": "assistant", "content": answer, "route": "image"})
