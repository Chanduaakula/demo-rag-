import mimetypes
import os
import re
import urllib.request
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from google.genai import types

from routes.upload import IMAGE_DIR, IMAGE_TYPES
from services.embeddings import get_embedding, get_image_embedding, _get_client
from services.vector_store import search_chunks

router = APIRouter()

CHAT_MODEL = "gemini-3.5-flash-lite"

TOP_K = 20                  # fetch plenty so several matching images can all show up
IMAGE_MIN_SCORE = 0.68      # images scoring below this are never shown
IMAGE_SCORE_MARGIN = 0.04   # ...nor are images this far below the best image match
AUDIO_MIN_SCORE = 0.70      # songs below this are never shown (only checked when the question is about music)
AUDIO_SCORE_MARGIN = 0.05
TEXT_MAX_PASSAGES = 6       # most text passages given to the model
TEXT_SCORE_MARGIN = 0.12    # ...and only those this close to the best passage
MAX_IMAGES_TO_MODEL = 6     # how many matched images Gemini gets to look at

# Image-to-image similarity runs much higher than text-to-image (unrelated pictures
# still score ~0.77), so searching by an attached image uses its own thresholds.
IMG_QUERY_MIN_SCORE = 0.75
IMG_QUERY_MARGIN = 0.06
DUPLICATE_SCORE = 0.98      # the attached image itself, if it is already indexed

SYSTEM_INSTRUCTION = (
    "You are a precise, professional assistant for a private library of uploaded documents, "
    "images and songs. Answer the user's question using ONLY the retrieved material you are given "
    "(text passages, images, matching songs) and the earlier conversation.\n\n"
    "Rules:\n"
    "1. Accuracy first. Never invent facts, numbers, names or quotes. If the retrieved material does not "
    "contain the answer, say so plainly in one sentence (for example: \"I could not find that in the "
    "uploaded documents.\") and, if useful, say what the documents do cover.\n"
    "2. Retrieval is approximate, so some passages are unrelated: silently ignore anything irrelevant.\n"
    "3. Be direct. Start with the answer, then add only the supporting detail that helps. Keep it concise.\n"
    "4. Use Markdown: short paragraphs, bullet lists for several items, **bold** for key terms, and a table "
    "when comparing values. Keep numbers and units exactly as in the source.\n"
    "5. When you use a document, mention its file name once, in plain words (for example: \"According to "
    "Telangana_Chilli_Farming.pdf, ...\"). Do not add a sources list; the app shows sources itself.\n"
    "6. When images are provided, they are the matches the user will see: say in a sentence what each shows "
    "and how it relates to the question. If the user attached their own image, they want related results.\n"
    "7. When songs are listed, they are shown to the user as players: mention them by file name.\n"
    "8. For follow-up questions such as \"tell me more\" or \"and the second one?\", use the earlier "
    "conversation to understand what is meant.\n"
    "9. Reply in the language the user wrote in."
)


MUSIC_WORDS = re.compile(
    r"\b(songs?|music|musical|melod(?:y|ies|ic)|tunes?|tracks?|audio|ringtones?|sounds?|"
    r"playlist|listen|play|singer|lyrics?|instrumental|beats?)\b", re.I)


def _keep_matching_audio(results: list[dict], question: str = "") -> list[dict]:
    """Text-to-audio scores barely vary (even "hi" scores like a real match), so a score
    cutoff alone cannot tell them apart. Only show songs when the question is about music."""
    if not MUSIC_WORDS.search(question or ""):
        return [r for r in results if r["type"] != "audio"]
    scores = [r["score"] for r in results if r["type"] == "audio"]
    best = max(scores, default=0)
    return [
        r for r in results
        if r["type"] != "audio" or (r["score"] >= AUDIO_MIN_SCORE and r["score"] >= best - AUDIO_SCORE_MARGIN)
    ]


def _keep_matching_images(results: list[dict], by_image: bool = False) -> list[dict]:
    """Search always returns the top-k nearest vectors, relevant or not. Keep only images
    that clearly match: above a floor AND close to the best-matching image."""
    if by_image:
        min_score, margin = IMG_QUERY_MIN_SCORE, IMG_QUERY_MARGIN
        # Judge "close to the best" against the best *other* image, not the identical copy.
        ref = [r["score"] for r in results if r["type"] == "image" and r["score"] < DUPLICATE_SCORE]
    else:
        min_score, margin = IMAGE_MIN_SCORE, IMAGE_SCORE_MARGIN
        ref = [r["score"] for r in results if r["type"] == "image"]
    best_image = max(ref, default=0)
    return [
        r for r in results
        if r["type"] != "image"
        or (by_image and r["score"] >= DUPLICATE_SCORE)
        or (r["score"] >= min_score and r["score"] >= best_image - margin)
    ]


def _load_stored_image(image_url: str) -> Optional[types.Part]:
    """Read a stored image back (from S3 or disk) so Gemini can look at it."""
    if (image_url or "").startswith(("http://", "https://")):
        try:
            with urllib.request.urlopen(image_url, timeout=10) as resp:
                data = resp.read(8 * 1024 * 1024)
                mime = resp.headers.get_content_type() or "image/jpeg"
            return types.Part.from_bytes(data=data, mime_type=mime)
        except Exception:
            return None
    name = os.path.basename(image_url or "")
    path = os.path.join(IMAGE_DIR, name)
    if not name or not os.path.isfile(path):
        return None
    mime = mimetypes.guess_type(name)[0] or "image/jpeg"
    with open(path, "rb") as f:
        return types.Part.from_bytes(data=f.read(), mime_type=mime)


def _answer(question: str, results: list[dict], query_image: Optional[types.Part] = None,
            history: Optional[list] = None) -> dict:
    results = _keep_matching_audio(_keep_matching_images(results, by_image=query_image is not None), question)
    audio_results = [r for r in results if r["type"] == "audio"]
    text_results = sorted((r for r in results if r["type"] == "text"), key=lambda r: -r["score"])
    if text_results:
        best_text = text_results[0]["score"]
        text_results = [r for r in text_results if r["score"] >= best_text - TEXT_SCORE_MARGIN][:TEXT_MAX_PASSAGES]
    shown = {id(r) for r in text_results}
    results = [r for r in results if r["type"] != "text" or id(r) in shown]
    image_results = [r for r in results if r["type"] == "image"]

    contents: list = []
    if history:
        convo = "\n".join(f"{'User' if h.role == 'user' else 'Assistant'}: {h.text}" for h in history if h.text)
        if convo:
            contents.append(f"Earlier conversation:\n{convo}")
    if text_results:
        context = "\n\n---\n\n".join(f"[{r['source']}]\n{r['text']}" for r in text_results)
        contents.append(f"Retrieved text passages (each starts with its file name):\n\n{context}")
    else:
        contents.append("Retrieved text passages: none.")
    if query_image is not None:
        contents.append("The user attached this image:")
        contents.append(query_image)
    loaded = [(r, _load_stored_image(r["image_url"])) for r in image_results[:MAX_IMAGES_TO_MODEL]]
    for r, part in loaded:
        if part is not None:
            contents.append(f"Retrieved image (file: {r['source']}):")
            contents.append(part)
    if audio_results:
        names = ", ".join(r["source"] for r in audio_results)
        contents.append(f"Matching songs (shown to the user as audio players): {names}")
    contents.append(f"Question: {question}")

    response = _get_client().models.generate_content(
        model=CHAT_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            max_output_tokens=2048,
            temperature=0.2,
        ),
    )
    return {"answer": response.text, "sources": results}


class ChatTurn(BaseModel):
    role: str
    text: str = ""


class QueryRequest(BaseModel):
    question: str
    history: list[ChatTurn] = []    # recent messages, so follow-up questions make sense


GREETING = re.compile(
    r"^\s*(hi+|hello+|hey+|helo|yo|hola|namaste|good (morning|afternoon|evening)|"
    r"how are you|what's up|sup)\s*[!.?]*\s*$", re.I)


@router.post("/query")
async def query_documents(req: QueryRequest):
    if GREETING.match(req.question):
        return {"answer": "How can I help you?", "sources": []}
    history = [h for h in req.history if h.text][-6:]
    # A short follow-up ("tell me more") has no keywords of its own: search with the previous question too.
    search_text = req.question
    if history and len(req.question.split()) < 6:
        previous = [h.text for h in history if h.role == "user"]
        if previous:
            search_text = f"{previous[-1]} {req.question}"
    results = search_chunks(get_embedding(search_text), top_k=TOP_K)
    if not results:
        return {
            "answer": "No relevant documents found. Please upload some documents first.",
            "sources": [],
        }
    return _answer(req.question, results, history=history)


@router.post("/query-with-image")
async def query_with_image(
    image: UploadFile = File(...),
    question: str = Form(""),
):
    """Search by an image the user attaches in chat (optionally with a question)."""
    if image.content_type not in IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Attach a PNG, JPG or WEBP image.")
    data = await image.read()

    results = search_chunks(get_image_embedding(data, image.content_type), top_k=TOP_K)
    if not results:
        return {
            "answer": "No images or documents are indexed yet. Please upload some first.",
            "sources": [],
        }
    question = question.strip() or "Show me images related to the one I attached."
    return _answer(
        question,
        results,
        query_image=types.Part.from_bytes(data=data, mime_type=image.content_type),
    )
