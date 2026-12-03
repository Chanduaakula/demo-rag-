from dotenv import load_dotenv
load_dotenv()

import os
import traceback
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from routes import upload, query

app = FastAPI(title="RAG Demo API")

# FRONTEND_URL may hold one or several comma-separated URLs; a trailing "/" or spaces are ignored.
DEFAULT_FRONTEND = "https://demo-rag01.onrender.com"  # the deployed site is always allowed
FRONTEND_URLS = [DEFAULT_FRONTEND] + [
    u.strip().strip('"\'').rstrip("/") for u in os.getenv("FRONTEND_URL", "").split(",") if u.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"] + FRONTEND_URLS,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
    )

os.makedirs(upload.IMAGE_DIR, exist_ok=True)
os.makedirs(upload.AUDIO_DIR, exist_ok=True)
app.mount("/audio", StaticFiles(directory=upload.AUDIO_DIR), name="audio")
app.mount("/images", StaticFiles(directory=upload.IMAGE_DIR), name="images")

app.include_router(upload.router, prefix="/api")
app.include_router(query.router, prefix="/api")

@app.get("/")
def health():
    return {"status": "ok"}
