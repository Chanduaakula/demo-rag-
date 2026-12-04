import os
from fastapi import APIRouter, UploadFile, File, HTTPException
from services.document_processor import process_document
from services.vector_store import upsert_chunks, upsert_image, upsert_audio, list_documents
from services import storage
from services.embeddings import get_image_embedding, get_audio_embedding

router = APIRouter()

TEXT_TYPES = {"application/pdf", "text/plain"}
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
AUDIO_TYPES = {"audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/wave", "audio/ogg", "audio/flac", "audio/x-flac", "audio/aac", "audio/mp4", "audio/x-m4a"}
AUDIO_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "audio")
IMAGE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "images")

@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    content = await file.read()

    if file.content_type in IMAGE_TYPES:
        name = os.path.basename(file.filename)
        try:
            embedding = get_image_embedding(content, file.content_type)   # first: a bad image never reaches S3
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Could not index this image: {e}")
        url = None
        if storage.enabled():
            try:
                url = storage.upload(content, name, file.content_type)
            except Exception as e:
                raise HTTPException(status_code=502, detail=f"Could not store the image in S3: {e}")
        else:
            os.makedirs(IMAGE_DIR, exist_ok=True)
            with open(os.path.join(IMAGE_DIR, name), "wb") as f:
                f.write(content)
        upsert_image(content, file.content_type, name, url, embedding)
        return {"message": f"Uploaded image '{name}'", "chunks": 1}

    if file.content_type in AUDIO_TYPES:
        name = os.path.basename(file.filename)
        mime = "audio/mpeg" if file.content_type == "audio/mp3" else file.content_type
        try:
            embedding = get_audio_embedding(content, mime)   # first: a bad song never reaches S3
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Could not index this song (it may be too long, try a clip under ~80 seconds): {e}")
        url = None
        if storage.enabled():
            try:
                url = storage.upload(content, name, mime)
            except Exception as e:
                raise HTTPException(status_code=502, detail=f"Could not store the song in S3: {e}")
        else:
            os.makedirs(AUDIO_DIR, exist_ok=True)
            with open(os.path.join(AUDIO_DIR, name), "wb") as f:
                f.write(content)
        upsert_audio(content, mime, name, url, embedding)
        return {"message": f"Uploaded song '{name}'", "chunks": 1}

    if file.content_type not in TEXT_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF, TXT, images (PNG, JPG, WEBP) or audio (MP3, WAV, OGG, FLAC, M4A) files are supported.")

    chunks = process_document(content, file.filename, file.content_type)
    if not chunks:
        raise HTTPException(status_code=400, detail="Could not extract text from the document.")

    upsert_chunks(chunks, file.filename)
    return {"message": f"Uploaded '{file.filename}'", "chunks": len(chunks)}


@router.get("/documents")
async def get_documents():
    """Everything already indexed, so the sidebar can show it after a refresh."""
    return {"documents": list_documents()}
