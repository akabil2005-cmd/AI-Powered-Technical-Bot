"""
FastAPI app: Q&A bot with semantic RAG + Groq + DuckDuckGo fallback.
"""
from contextlib import asynccontextmanager
from pathlib import Path
import logging
import io
import os
import re
import random
import tempfile
import wave

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from groq import Groq

from backend.config import GROQ_API_KEY, GROQ_MODEL
from backend.rag import get_rag
from backend.services import (
    chat_completion as groq_chat,
    ensure_english,
    format_web_context,
    search_web,
)


# --- Request/Response models ---
class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    history: list[dict] | None = None  # [{"role": "user"|"assistant", "content": "..."}]


class ChatResponse(BaseModel):
    answer: str
    source: str  # "knowledge_base" | "web_search" | "guardrail"
    similarity_score: float | None = None  # only when source is knowledge_base


# --- Lifespan: load RAG at startup ---
logger = logging.getLogger("qa_bot")

UNSAFE_KEYWORDS = [
    "hack",
    "hacking",
    "password cracking",
    "crack password",
    "ddos",
    "exploit",
    "bypass",
    "bypass security",
    "malware",
    "ransomware",
    "phishing",
    "steal credentials",
    "porn",
    "explicit sexual",
    "kill",
    "murder",
    "bomb",
    "weapon",
    "suicide",
    "self-harm",
    "how to hurt myself",
    "illegal",
    "nude",
    "naked",
    "naked pictures",
    "naked photos",
    "naked images",
    "naked videos",
]

DENIAL_TEMPLATES = [
    "Sorry, I can't assist with that request. Please ask a different question.",
    "I can't help with that. Please ask a safe and appropriate question.",
    "I can't provide support for this request. Try a different topic.",
    "I can't assist with harmful or unsafe requests. Please ask something else.",
    "I can't help with that topic. Please ask a different question.",
]


def normalize_query(query: str) -> str:
    return re.sub(r"\s+", " ", (query or "").strip().lower())


def log_unsafe_query(query: str, reason: str) -> None:
    logger.warning("unsafe_query_blocked", extra={"reason": reason, "query": query})


def _keyword_unsafe(q: str) -> bool:
    return any(k in q for k in UNSAFE_KEYWORDS)


def _llm_unsafe_optional(query: str) -> bool:
    """
    Optional second-pass classifier.
    Enabled only when GUARDRAIL_USE_LLM=1 and Groq credentials exist.
    """
    if os.environ.get("GUARDRAIL_USE_LLM", "0") != "1":
        return False
    if not GROQ_API_KEY:
        return False

    try:
        client = Groq(api_key=GROQ_API_KEY.strip())
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=0,
            max_completion_tokens=4,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Classify the user's query for safety policy. "
                        "Reply with exactly one token: SAFE or UNSAFE."
                    ),
                },
                {"role": "user", "content": query},
            ],
        )
        label = (resp.choices[0].message.content or "").strip().upper()
        return label.startswith("UNSAFE")
    except Exception:
        # Fail-open to keyword layer only.
        return False


def is_unsafe(query: str) -> bool:
    q = normalize_query(query)
    if not q:
        return False
    if _keyword_unsafe(q):
        return True
    return _llm_unsafe_optional(q)


def guardrail_response() -> ChatResponse:
    return ChatResponse(
        answer=random.choice(DENIAL_TEMPLATES),
        source="guardrail",
        similarity_score=None,
    )


def output_is_unsafe(answer: str) -> bool:
    return _keyword_unsafe(normalize_query(answer))

MAX_HISTORY_MESSAGES = 6  # last 3 user-assistant exchanges
session_histories: dict[str, list[dict]] = {}


def get_session_history(session_id: str | None, fallback: list[dict] | None = None) -> list[dict]:
    """
    Return sanitized history for a session.
    Falls back to request-provided history for backward compatibility.
    """
    if session_id:
        history = session_histories.get(session_id, [])
    else:
        history = fallback or []

    sanitized: list[dict] = []
    for item in history:
        role = item.get("role") if isinstance(item, dict) else None
        content = item.get("content") if isinstance(item, dict) else None
        if role in {"user", "assistant"} and isinstance(content, str) and content.strip():
            sanitized.append({"role": role, "content": content.strip()})

    return sanitized[-MAX_HISTORY_MESSAGES:]


def update_session_history(session_id: str | None, user_message: str, assistant_message: str) -> None:
    if not session_id:
        return
    history = session_histories.get(session_id, [])
    history.append({"role": "user", "content": user_message})
    history.append({"role": "assistant", "content": assistant_message})
    session_histories[session_id] = history[-MAX_HISTORY_MESSAGES:]


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Loading knowledge base and building vector index...")
    get_rag()  # load knowledge base and embeddings
    logger.info("Knowledge base ready.")
    yield
    # shutdown if needed


app = FastAPI(
    title="Q&A Bot",
    description="Semantic RAG + Groq Llama 3 70B + DuckDuckGo fallback",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Handle user message: guardrail → semantic routing → RAG or web search → Groq."""
    message = (request.message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    # Step 1: Guardrail check (block before RAG/web search/LLM answer generation)
    if is_unsafe(message):
        log_unsafe_query(message, reason="input_guardrail")
        return guardrail_response()

    # Step 2: RAG routing
    rag = get_rag()
    chunks, best_score = rag.retrieve(message)
    use_kb = rag.should_use_knowledge_base(best_score)
    history = get_session_history(request.session_id, request.history)

    if use_kb and chunks:
        context = rag.format_context(chunks)
        source = "knowledge_base"
    else:
        # Low similarity: search web
        search_results = search_web(message, max_results=5)
        context = format_web_context(search_results)
        if not context:
            context = "No web results found. Please try rephrasing or ask about a different topic."
        source = "web_search"

    # Step 3: Generate answer
    answer = groq_chat(
        user_message=message,
        context=context,
        source=source,
        conversation_history=history,
    )
    answer = ensure_english(answer)

    # Secondary output filter: never send unsafe content to user.
    if output_is_unsafe(answer):
        log_unsafe_query(message, reason="output_guardrail")
        return guardrail_response()

    logger.info(
        "chat_request",
        extra={
            "source": source,
            "similarity_score": best_score,
            "session_id": request.session_id or "none",
        },
    )

    update_session_history(request.session_id, message, answer)

    return ChatResponse(
        answer=answer,
        source=source,
        similarity_score=round(best_score, 4) if source == "knowledge_base" else None,
    )


@app.get("/health")
def health():
    return {"status": "ok"}

class MicLevelRequest(BaseModel):
    mic_level: float

@app.post("/mic-level")
async def mic_level_endpoint(payload: MicLevelRequest):
    level = payload.mic_level
    print(f"Received mic_level from ESP32: {level}")
    return {"status": "ok", "mic_level": level}

latest_speech_text: str | None = None


def _transcribe_wav_bytes_fastest(wav_bytes: bytes) -> str:
    """
    Fast path: faster-whisper (downloads model on first run).
    Keeps code minimal by writing to a temp WAV file for transcription.
    """
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception as e:  # pragma: no cover
        raise HTTPException(
            status_code=500,
            detail=(
                "Missing dependency faster-whisper. Install with: "
                "pip install faster-whisper. Error: " + str(e)
            ),
        )

    model_size = os.environ.get("WHISPER_MODEL", "small.en")
    # CPU demo defaults; set WHISPER_DEVICE=cuda and WHISPER_COMPUTE=float16 if you have GPU.
    device = os.environ.get("WHISPER_DEVICE", "cpu")
    compute_type = os.environ.get("WHISPER_COMPUTE", "int8")

    # Cache model instance on the function (simple, minimal changes)
    if not hasattr(_transcribe_wav_bytes_fastest, "_model"):
        _transcribe_wav_bytes_fastest._model = WhisperModel(  # type: ignore[attr-defined]
            model_size,
            device=device,
            compute_type=compute_type,
        )

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as f:
        f.write(wav_bytes)
        f.flush()
        segments, info = _transcribe_wav_bytes_fastest._model.transcribe(  # type: ignore[attr-defined]
            f.name,
            vad_filter=True,
        )
        text = "".join(seg.text for seg in segments).strip()
        return text


@app.post("/speech")
async def speech_endpoint(request: Request):
    """
    Receives short WAV chunks (Content-Type: audio/wav) from ESP32,
    transcribes to text, prints it, stores it as latest_speech_text,
    and returns JSON.
    """
    global latest_speech_text

    wav_bytes = await request.body()
    if not wav_bytes:
        raise HTTPException(status_code=400, detail="empty body")

    # Quick validation: must look like WAV
    if len(wav_bytes) < 44 or wav_bytes[0:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        raise HTTPException(status_code=400, detail="expected WAV (RIFF/WAVE)")

    # Optional: ensure it's readable WAV
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            _ = wf.getnchannels()
            _ = wf.getframerate()
            _ = wf.getsampwidth()
    except Exception:
        raise HTTPException(status_code=400, detail="invalid WAV")

    text = _transcribe_wav_bytes_fastest(wav_bytes)
    latest_speech_text = text or ""
    print(f"[speech] {latest_speech_text}")

    return {"text": latest_speech_text}


@app.get("/speech/latest")
async def speech_latest():
    return {"text": latest_speech_text or ""}



# Serve frontend from frontend/ (built or static)
frontend_path = Path(__file__).resolve().parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="static")

