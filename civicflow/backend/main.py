import sys
import asyncio
import time
import logging

# Windows fix: Playwright requires ProactorEventLoop for subprocess support
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import os
from pathlib import Path
from dotenv import load_dotenv

from fastapi import FastAPI, WebSocket, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

# Load environment variables from backend/.env regardless of CWD
_BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(_BACKEND_DIR / ".env")

# ── Logging setup ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("civicflow")

# ── Configuration diagnostics ──────────────────────────────────────────────
from config import settings
logger.info("=" * 60)
logger.info("CivicFlow Configuration")
logger.info("Python executable: %s", sys.executable)
logger.info("OpenRouter API Key: %s", "[OK] configured" if settings.openrouter_api_key else "[FAIL] missing")
logger.info("OpenRouter Model: %s", settings.openrouter_model)
logger.info("=" * 60)

# ── Directory setup ────────────────────────────────────────────────────────
upload_dir = os.getenv("UPLOAD_DIR", "./uploads")
if not os.path.isabs(upload_dir):
    upload_dir = str((_BACKEND_DIR / upload_dir).resolve())
for subdir in ["docs", "scripts", "screenshots", "user_docs", "temp_sessions"]:
    Path(upload_dir, subdir).mkdir(parents=True, exist_ok=True)

# ── Router imports ─────────────────────────────────────────────────────────
from api.routes import router as api_router
from api.websocket import websocket_endpoint
from api.auth import router as auth_router
from api.documents import router as documents_router
from api.chat import router as chat_router
from api.search import router as search_router
from api.telegram import router as telegram_router

# ── App factory ────────────────────────────────────────────────────────────
app = FastAPI(
    title="CivicFlow API",
    description="Multi-agent system for automated government form filling",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# ── CORS ───────────────────────────────────────────────────────────────────
ALLOWED_ORIGINS = [
    "http://localhost",
    "http://localhost:3000",
    "http://localhost:5000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "http://127.0.0.1:3000",
    "null",  # file:// origin for local HTML
]

# Add production frontend origin(s) from environment
_frontend_url = os.getenv("FRONTEND_URL", "").strip()
if _frontend_url:
    ALLOWED_ORIGINS.append(_frontend_url.rstrip("/"))
for _extra_origin in os.getenv("ALLOWED_ORIGINS", "").split(","):
    _extra_origin = _extra_origin.strip().rstrip("/")
    if _extra_origin and _extra_origin not in ALLOWED_ORIGINS:
        ALLOWED_ORIGINS.append(_extra_origin)

_origin_regex = os.getenv("CORS_ORIGIN_REGEX", r"http://localhost(:\d+)?")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Request logging middleware ─────────────────────────────────────────────
@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = (time.time() - start) * 1000
    logger.info(
        "%s %s → %d (%.1fms)",
        request.method,
        request.url.path,
        response.status_code,
        duration,
    )
    return response

# ── Global exception handlers ──────────────────────────────────────────────
@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    from fastapi.encoders import jsonable_encoder
    errors = exc.errors()
    logger.error(f"[422 Validation Error] {request.method} {request.url.path}")
    for e in errors:
        logger.error(f"  - Field: {e['loc']}, Error: {e['msg']}, Type: {e['type']}")

    safe_errors = jsonable_encoder(
        errors,
        custom_encoder={Exception: lambda ex: str(ex)},
    )
    msg = "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in errors)
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "message": f"Validation error: {msg}",
            "data": {},
            "errors": safe_errors,
        },
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"success": False, "message": "Internal server error", "data": {}},
    )

# ── Static file mount (uploads) ────────────────────────────────────────────
if Path(upload_dir).exists():
    app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")

# ── Routers ────────────────────────────────────────────────────────────────
app.include_router(api_router, tags=["Sessions"])
app.include_router(auth_router)         # /auth
app.include_router(documents_router)   # /documents
app.include_router(chat_router)        # /chat
app.include_router(search_router)      # /search
app.include_router(telegram_router)    # /telegram

# ── WebSockets ─────────────────────────────────────────────────────────────
@app.websocket("/ws/{session_id}")
async def websocket_route(websocket: WebSocket, session_id: str):
    await websocket_endpoint(websocket, session_id)

# ── Health endpoints ───────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
async def root():
    return {"service": "CivicFlow API", "version": "1.0.0", "status": "running", "docs": "/api/docs"}

@app.get("/health", tags=["Health"])
async def health():
    from db.mongo import is_connected as mongo_ok
    return {
        "status": "healthy",
        "openrouter_api": "configured" if os.getenv("OPENROUTER_API_KEY") else "not_configured",
        "telegram":    "configured" if os.getenv("TELEGRAM_BOT_TOKEN") else "not_configured",
        "mongo":       "connected" if mongo_ok() else "disconnected",
        "redis_url":   os.getenv("REDIS_URL", "redis://localhost:6379"),
        "upload_dir":  upload_dir,
    }

@app.get("/health/runtime", tags=["Health"])
async def health_runtime():
    """Comprehensive runtime diagnostics for troubleshooting."""
    from db.mongo import is_connected as mongo_ok
    from config import settings
    
    diagnostics = {
        "python_executable": sys.executable,
        "openrouter": {
            "api_key_configured": bool(settings.openrouter_api_key),
            "api_key_masked": settings.openrouter_api_key[:10] + "..." if settings.openrouter_api_key else None,
            "site_url": settings.openrouter_site_url,
            "site_name": settings.openrouter_site_name,
        },
        "imports": {
            "paddle": "ok",
            "paddleocr": "ok",
        },
        "databases": {
            "mongodb": "connected" if mongo_ok() else "disconnected",
            "redis": settings.redis_url,
        }
    }
    
    # Test paddle import
    try:
        import paddle
    except Exception as e:
        diagnostics["imports"]["paddle"] = f"error: {type(e).__name__}: {str(e)}"
    
    # Test paddleocr import
    try:
        import paddleocr
    except Exception as e:
        diagnostics["imports"]["paddleocr"] = f"error: {type(e).__name__}: {str(e)}"
    
    return diagnostics

# ── Lifecycle events ───────────────────────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("CivicFlow API v1.0.0 starting...")
    logger.info("Upload dir  : %s", upload_dir)
    logger.info("OpenRouter  : %s", "OK" if os.getenv("OPENROUTER_API_KEY") else "NOT SET")
    logger.info("Telegram    : %s", "OK" if os.getenv("TELEGRAM_BOT_TOKEN") else "NOT SET")

    mongo_uri = os.getenv("MONGO_URI", os.getenv("MONGODB_URI", ""))
    if mongo_uri:
        try:
            from db.mongo import connect_mongo
            from config import settings
            await connect_mongo(mongo_uri, settings.mongo_db_name)
            logger.info("MongoDB     : connected")
            # Ensure vault indexes
            try:
                from db.vault_db import ensure_vault_indexes
                await ensure_vault_indexes()
            except Exception as e:
                logger.warning("Vault index creation warning: %s", e)
        except Exception as e:
            logger.warning("MongoDB connection failed: %s — using in-memory fallback", e)
    else:
        logger.warning("MONGO_URI not set — using Redis/in-memory storage")

    logger.info("=" * 60)

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("CivicFlow API shutting down...")
    try:
        from db.mongo import close_mongo
        await close_mongo()
    except Exception:
        pass

# ── Entry point ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=False,   # Must be False on Windows with Playwright
        loop="asyncio",
    )
