(function () {
  const form = document.getElementById("form");
  const input = document.getElementById("input");
  const submit = document.getElementById("submit");
  const messages = document.getElementById("messages");
  const welcome = document.getElementById("welcome");
  const speechText = document.getElementById("speechText");

  const API_BASE = ""; // same origin; backend serves frontend at /
  const CHAT_SESSION_STORAGE_KEY = "qa_bot_session_id";

  function getApiUrl(path) {
    return `${API_BASE}${path}`;
  }

  function getOrCreateSessionId() {
    const existing = localStorage.getItem(CHAT_SESSION_STORAGE_KEY);
    if (existing && existing.trim()) return existing;
    const id = `sess_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(CHAT_SESSION_STORAGE_KEY, id);
    return id;
  }

  const sessionId = getOrCreateSessionId();

  function isDenialMessage(text) {
    const t = (text || "").toLowerCase();
    if (!t) return false;
    const denialSignals = [
      "i can't assist",
      "i cant assist",
      "i can't help",
      "i cant help",
      "i can't provide",
      "i cant provide",
      "cannot assist",
      "harmful or unsafe",
      "ask a different question",
      "safe and appropriate question",
      "explicit or harmful",
      "refuse",
    ];
    return denialSignals.some((s) => t.includes(s));
  }

  function addMessage(role, content, meta = null) {
    const wrap = document.createElement("div");
    wrap.className = `msg ${role}`;
    wrap.setAttribute("role", "listitem");

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.textContent = content;

    wrap.appendChild(bubble);
    if (meta && role === "assistant" && !isDenialMessage(content)) {
      const metaEl = document.createElement("div");
      metaEl.className = "msg-meta";
      const sourceLabel = meta.source === "knowledge_base" ? "Knowledge base" : "Web search";
      metaEl.innerHTML = `<span class="source ${meta.source === "web_search" ? "web" : ""}">${sourceLabel}</span>`;
      if (meta.similarity_score != null) {
        metaEl.appendChild(document.createTextNode(` · score ${meta.similarity_score}`));
      }
      wrap.appendChild(metaEl);
    }
    messages.appendChild(wrap);
    wrap.scrollIntoView({ behavior: "smooth", block: "end" });
  }

  function setLoading(loading) {
    submit.disabled = loading;
    submit.classList.toggle("loading", loading);
  }

  function autoResize(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = Math.min(textarea.scrollHeight, 160) + "px";
  }

  input.addEventListener("input", function () {
    autoResize(input);
  });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;

    input.value = "";
    autoResize(input);
    addMessage("user", text);
    setLoading(true);

    try {
      const history = [];
      const items = messages.querySelectorAll(".msg");
      for (let i = 0; i < items.length - 1; i++) {
        const msg = items[i];
        const bubble = msg.querySelector(".msg-bubble");
        if (!bubble) continue;
        const role = msg.classList.contains("user") ? "user" : "assistant";
        history.push({ role, content: bubble.textContent });
      }

      const res = await fetch(getApiUrl("/chat"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: sessionId, history }),
      });

      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        addMessage("assistant", data.detail || `Error ${res.status}`, null);
        return;
      }

      addMessage("assistant", data.answer || "No response.", {
        source: data.source,
        similarity_score: data.similarity_score,
      });
    } catch (err) {
      addMessage("assistant", "Network error. Is the backend running?", null);
    } finally {
      setLoading(false);
    }
  });

  // --- Poll latest speech transcription ---
  async function refreshSpeech() {
    if (!speechText) return;
    try {
      const res = await fetch(getApiUrl("/speech/latest"), { cache: "no-store" });
      const data = await res.json().catch(() => ({}));
      if (res.ok && typeof data.text === "string") {
        speechText.textContent = data.text.trim() ? data.text : "—";
      }
    } catch (e) {
      // ignore transient network errors
    }
  }

  refreshSpeech();
  setInterval(refreshSpeech, 1000);
})();
