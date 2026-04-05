"""
observability.py
----------------
Integrasi Langfuse untuk monitoring dan tracing semua LLM call.
Langfuse memungkinkan kamu melihat:
  - Setiap panggilan ke OpenAI (prompt, response, token usage, latency)
  - Alur kerja multi-agent (routing, SQL generation, RAG retrieval)
  - Cost estimation per query
  - Error tracking

Dashboard: https://cloud.langfuse.com

Jika LANGFUSE_PUBLIC_KEY tidak diset di .env, semua fungsi
di sini menjadi no-op (tidak error, hanya tidak mencatat).
"""

import logging
from functools import wraps
from typing import Optional, Any
from config import settings

logger = logging.getLogger(__name__)

# ── Inisialisasi Langfuse ────────────────────────────────────────────────────

_langfuse = None

def get_langfuse():
    """Lazy initialization Langfuse client."""
    global _langfuse
    if _langfuse is not None:
        return _langfuse

    if not settings.LANGFUSE_ENABLED:
        return None

    try:
        from langfuse import Langfuse
        _langfuse = Langfuse(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            host=settings.LANGFUSE_HOST,
        )
        logger.info("✅ Langfuse observability aktif")
        return _langfuse
    except ImportError:
        logger.warning("⚠️  Package 'langfuse' tidak terinstall. Jalankan: pip install langfuse")
        return None
    except Exception as e:
        logger.warning(f"⚠️  Langfuse gagal diinisialisasi: {e}")
        return None


# ── Trace Context Manager ────────────────────────────────────────────────────

class Trace:
    """
    Context manager untuk membuat trace di Langfuse.

    Contoh penggunaan:
        with Trace("sql-agent", input={"question": q}) as trace:
            result = sql_agent.answer(q)
            trace.set_output(result)
    """

    def __init__(self, name: str, input: dict = None, metadata: dict = None):
        self.name = name
        self.input = input or {}
        self.metadata = metadata or {}
        self._trace = None
        self._output = None

    def __enter__(self):
        lf = get_langfuse()
        if lf:
            try:
                self._trace = lf.trace(
                    name=self.name,
                    input=self.input,
                    metadata=self.metadata
                )
            except Exception as e:
                logger.debug(f"Langfuse trace error: {e}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._trace:
            try:
                if exc_type:
                    self._trace.update(
                        output={"error": str(exc_val)},
                        level="ERROR"
                    )
                elif self._output is not None:
                    self._trace.update(output=self._output)
                lf = get_langfuse()
                if lf:
                    lf.flush()
            except Exception as e:
                logger.debug(f"Langfuse flush error: {e}")

    def set_output(self, output: Any):
        """Set output untuk trace ini."""
        self._output = output

    def span(self, name: str, input: dict = None):
        """Buat span (sub-langkah) dalam trace ini."""
        if self._trace:
            try:
                return self._trace.span(name=name, input=input or {})
            except Exception:
                pass
        return _NoOpSpan()


class _NoOpSpan:
    """Dummy span saat Langfuse tidak aktif."""
    def end(self, output=None, **kwargs): pass
    def update(self, **kwargs): pass


# ── Decorator untuk LLM Calls ────────────────────────────────────────────────

def observe(name: str = None, capture_input: bool = True):
    """
    Decorator untuk otomatis mencatat LLM call ke Langfuse.

    Contoh:
        @observe(name="generate-sql")
        def generate_sql(self, question: str) -> str:
            ...
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            trace_name = name or func.__name__
            lf = get_langfuse()

            if not lf:
                return func(*args, **kwargs)

            try:
                generation = lf.generation(
                    name=trace_name,
                    input={"args": str(args[1:])[:200]} if capture_input else {},
                    model=settings.LLM_MODEL,
                )
                result = func(*args, **kwargs)
                generation.end(output=str(result)[:500] if result else "")
                return result
            except Exception:
                # Jangan sampai observability crash aplikasi utama
                return func(*args, **kwargs)

        return wrapper
    return decorator


# ── Utility Functions ────────────────────────────────────────────────────────

def log_routing(question: str, route: str, trace: Trace = None):
    """Catat keputusan routing ke Langfuse."""
    if trace and trace._trace:
        try:
            span = trace._trace.span(
                name="router",
                input={"question": question},
            )
            span.end(output={"route": route})
        except Exception:
            pass


def flush():
    """Pastikan semua event terkirim ke Langfuse sebelum shutdown."""
    lf = get_langfuse()
    if lf:
        try:
            lf.flush()
        except Exception:
            pass
