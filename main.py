"""
Application entry point.
Run with:  python main.py
Or:        uvicorn main:app --reload --host 0.0.0.0 --port 8000
"""
# Corporate proxy SSL bypass — must be patched before any network library imports
import os
import ssl
os.environ.setdefault("HF_HUB_DISABLE_SSL_VERIFICATION", "1")
ssl._create_default_https_context = ssl._create_unverified_context  # noqa

import httpx  # noqa: E402

_orig_client = httpx.Client.__init__
_orig_async_client = httpx.AsyncClient.__init__

def _no_verify_client(self, *args, **kwargs):
    kwargs.setdefault("verify", False)
    _orig_client(self, *args, **kwargs)

def _no_verify_async_client(self, *args, **kwargs):
    kwargs.setdefault("verify", False)
    _orig_async_client(self, *args, **kwargs)

httpx.Client.__init__ = _no_verify_client
httpx.AsyncClient.__init__ = _no_verify_async_client

import logging
import uvicorn

from config.settings import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

if __name__ == "__main__":
    cfg = get_settings()

    host_display = "localhost" if cfg.api_host in ("0.0.0.0", "") else cfg.api_host
    port = cfg.api_port

    print()
    print("=" * 64)
    print("  NorthRiver Bank — Compliance RAG  (starting up…)")
    print("=" * 64)
    print(f"  Compliance Chat UI   : http://{host_display}:{port}/")
    print(f"  Evaluation Dashboard : http://{host_display}:{port}/ui/dashboard.html")
    print(f"  API Health Check     : http://{host_display}:{port}/health")
    print(f"  API Docs (Swagger)   : http://{host_display}:{port}/docs")
    print("=" * 64)
    print()

    uvicorn.run(
        "src.api.main:app",
        host=cfg.api_host,
        port=port,
        reload=False,
        log_level=cfg.log_level,
    )

# Allow `uvicorn main:app`
from src.api.main import app  # noqa: E402, F401
