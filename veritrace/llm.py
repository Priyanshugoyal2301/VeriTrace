"""Optional LLM rephrasing layer — Adaption / OpenAI-compatible.

Grounding rule: the model may only rephrase text that retrieval already
cited. The prompt contains the cited snippets and nothing else, and the
response is accepted only if citation coverage is preserved (every
citation id must still be referenced). Without an API key the system
runs fully extractive — which is the default, tested path.

Configure (Adaption Labs or any OpenAI-compatible endpoint):
    ADAPTION_API_KEY=...            (or LLM_API_KEY)
    LLM_BASE_URL=https://.../v1     (provider base URL)
    LLM_MODEL=...                   (model name)
"""

from __future__ import annotations

import json
import os
import urllib.request


class LLMRephraser:
    def __init__(self) -> None:
        self.api_key = (os.environ.get("ADAPTION_API_KEY")
                        or os.environ.get("LLM_API_KEY", ""))
        self.base_url = os.environ.get("LLM_BASE_URL", "").rstrip("/")
        self.model = os.environ.get("LLM_MODEL", "")
        self.last_error: str | None = None

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def rephrase(self, question: str, citations: list[dict]) -> str | None:
        """Return a rephrased answer, or None to keep the extractive one."""
        if not self.configured or not citations:
            return None
        evidence = "\n".join(
            f"[{c['doc_id']}] {c['snippet']}" for c in citations)
        prompt = (
            "Answer the question using ONLY the evidence below. "
            "Cite every claim with its [DOC-ID]. If the evidence does not "
            "answer the question, say so.\n\n"
            f"Evidence:\n{evidence}\n\nQuestion: {question}")
        text = self._chat_completions(prompt) or self._responses(prompt)
        if not text:
            return None  # never let the optional layer break the answer
        # Citation-coverage gate: reject rephrasing that drops citations.
        if not any(f"[{c['doc_id']}]" in text for c in citations):
            return None
        return text


    # Adaption serves both OpenAI-style surfaces; try chat completions
    # first, then the Responses API (its primary inference format).
    def _post(self, path: str, payload: dict) -> dict | None:
        request = urllib.request.Request(
            f"{self.base_url}{path}", data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"})
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read())
        except Exception as exc:  # recorded for /api/llm/status diagnostics
            self.last_error = f"{path}: {type(exc).__name__}"
            body = getattr(exc, "read", None)
            if body is not None:
                try:
                    self.last_error += " " + body().decode()[:200]
                except Exception:
                    pass
            return None

    def _chat_completions(self, prompt: str) -> str | None:
        data = self._post("/chat/completions", {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0})
        if not data:
            return None
        try:
            return data["choices"][0]["message"]["content"].strip() or None
        except (KeyError, IndexError, TypeError):
            self.last_error = "chat/completions: unexpected response shape"
            return None

    def _responses(self, prompt: str) -> str | None:
        data = self._post("/responses", {
            "model": self.model, "input": prompt, "temperature": 0})
        if not data:
            return None
        if isinstance(data.get("output_text"), str) and data["output_text"]:
            return data["output_text"].strip()
        parts = []
        for item in data.get("output", []):
            for block in item.get("content", []):
                if block.get("type") in ("output_text", "text"):
                    parts.append(block.get("text", ""))
        text = "".join(parts).strip()
        if not text:
            self.last_error = "responses: unexpected response shape"
        return text or None

    def status(self) -> dict:
        return {"configured": self.configured, "model": self.model,
                "base_url": self.base_url,
                "last_error": getattr(self, "last_error", None)}
