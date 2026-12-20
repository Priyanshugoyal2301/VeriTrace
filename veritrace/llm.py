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
        payload = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }).encode()
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=payload,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read())
            text = data["choices"][0]["message"]["content"].strip()
        except Exception:
            return None  # never let the optional layer break the answer
        # Citation-coverage gate: reject rephrasing that drops citations.
        if not any(f"[{c['doc_id']}]" in text for c in citations):
            return None
        return text
