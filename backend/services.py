"""
Groq inference (Llama 3 70B) and DuckDuckGo web search fallback.
"""
from __future__ import annotations

import re

from groq import Groq

from backend.config import GROQ_API_KEY, GROQ_MODEL

# DuckDuckGo: use ddgs (new package); fallback to duckduckgo_search
try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None  # type: ignore


def search_web(query: str, max_results: int = 5) -> list[dict]:
    """
    Search the web via DuckDuckGo. Returns list of {title, snippet, url}.
    """
    if DDGS is None:
        return []
    try:
        english_query = f"{query.strip()} in English"
        # ddgs: DDGS().text() returns list of {title, href, body}
        raw = DDGS().text(english_query, max_results=max_results)
        return [
            {
                "title": r.get("title", ""),
                "snippet": r.get("body", r.get("snippet", "")),
                "url": r.get("href", r.get("url", "")),
            }
            for r in raw
        ]
    except Exception:
        return []


def format_web_context(search_results: list[dict]) -> str:
    """Format web search results as context for the LLM."""
    if not search_results:
        return ""
    parts = []
    for i, r in enumerate(search_results, 1):
        parts.append(f"[{i}] {r.get('title', '')}\n{r.get('snippet', '')}\nSource: {r.get('url', '')}")
    return "\n\n".join(parts)


def chat_completion(
    user_message: str,
    context: str,
    source: str,
    conversation_history: list[dict] | None = None,
) -> str:
    """
    Call Groq chat completions (Llama 3 70B) with system context.
    source: "knowledge_base" or "web_search"
    """
    if not GROQ_API_KEY:
        return "Error: GROQ_API_KEY is not set. Add it to your .env file (see .env.example)."

    system_content = (
        "You are a technical AI assistant.\n\n"
        "IMPORTANT:\n"
        "- Maintain conversation context across messages.\n"
        "- Always consider previous user queries before answering.\n"
        "- If the user asks a follow-up question, relate it to prior context.\n"
        "- Do NOT treat each query independently.\n"
        "- Always respond ONLY in English.\n"
        "- Never switch to any other language.\n"
        "- If the input or retrieved content is in another language, translate it to English before responding.\n\n"
        "Rules:\n"
        "- Provide accurate and concise technical answers.\n"
        "- Follow all safety and guardrail policies.\n"
        "- Do not mention translation explicitly.\n"
        "- Maintain a professional tone.\n"
        "- Never provide instructions for hacking, illegal activities, or bypassing security.\n"
        "- Never generate explicit, harmful, violent, self-harm, or unethical content.\n"
        "- If context is insufficient, say so explicitly and avoid speculation.\n\n"
        f"Context (source: {source}):\n{context}"
    )

    messages = [{"role": "system", "content": system_content}]
    if conversation_history:
        messages.extend(conversation_history[-10:])  # last 10 turns
    messages.append({"role": "user", "content": user_message})

    try:
        client = Groq(api_key=GROQ_API_KEY.strip())
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            temperature=0.3,
            max_completion_tokens=1024,
        )
        return response.choices[0].message.content or ""
    except Exception as exc:  # pragma: no cover - defensive guard
        err = str(exc)
        if "401" in err or "invalid_api_key" in err or "Invalid API Key" in err:
            return (
                "Invalid Groq API key. Fix: 1) Get a key from https://console.groq.com/keys "
                "2) Put it in the .env file in the project folder (D:\\mp\\mp) as GROQ_API_KEY=your_key "
                "3) Restart the server (no spaces or quotes around the key)."
            )
        return f"Error calling Groq API: {exc}"


def _likely_english_text(text: str) -> bool:
    """
    Fast heuristic to avoid extra LLM calls for clearly English responses.
    """
    if not text or not text.strip():
        return True
    lower = text.lower()
    # Common English function words heuristic
    english_markers = {"the", "and", "is", "are", "to", "for", "with", "you", "of", "in"}
    tokens = re.findall(r"[a-zA-Z']+", lower)
    if not tokens:
        return False
    marker_hits = sum(1 for t in tokens if t in english_markers)
    return (marker_hits / max(len(tokens), 1)) >= 0.03


def ensure_english(response: str) -> str:
    """
    Enforce English-only output.
    - If already likely English, return as-is.
    - Else, classify via LLM (YES/NO).
    - If non-English, rewrite into English preserving meaning.
    """
    text = (response or "").strip()
    if not text or not GROQ_API_KEY:
        return text
    if _likely_english_text(text):
        return text

    try:
        client = Groq(api_key=GROQ_API_KEY.strip())

        classify = client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=0,
            max_completion_tokens=4,
            messages=[
                {"role": "system", "content": "Is this text English? Reply exactly YES or NO."},
                {"role": "user", "content": text},
            ],
        )
        verdict = (classify.choices[0].message.content or "").strip().upper()
        if verdict.startswith("YES"):
            return text

        rewrite = client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=0,
            max_completion_tokens=1024,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Convert the input text to natural, professional English. "
                        "Preserve meaning and technical correctness. "
                        "Return only the rewritten English text."
                    ),
                },
                {"role": "user", "content": text},
            ],
        )
        return (rewrite.choices[0].message.content or text).strip()
    except Exception:
        # Fail-safe: return original response if language enforcement call fails.
        return text
