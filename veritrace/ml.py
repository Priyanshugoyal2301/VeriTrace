"""Document classifier: multinomial Naive Bayes, trained from scratch.

Routes incoming project documents (submittals, RFIs, test reports) to a
discipline category so they land with the right reviewer. Implemented
with the standard library only: token counts, Laplace smoothing,
log-space scoring, softmax probabilities.

Training data: data/training.json — a curated seed set of labelled
snippets across six categories. Evaluation: leave-one-out
cross-validation, reported by `evaluate()` and in the README. This is
a small-data baseline by design; the roadmap replaces it with a
fine-tuned transformer once labelled project data exists.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class NaiveBayesClassifier:
    def __init__(self, alpha: float = 0.1) -> None:
        self.alpha = alpha  # Laplace smoothing
        self.class_counts: Counter = Counter()
        self.word_counts: dict[str, Counter] = defaultdict(Counter)
        self.vocab: set[str] = set()
        self.total_docs = 0

    def fit(self, examples: list[dict]) -> "NaiveBayesClassifier":
        for ex in examples:
            label = ex["label"]
            self.class_counts[label] += 1
            self.total_docs += 1
            for tok in tokenize(ex["text"]):
                self.word_counts[label][tok] += 1
                self.vocab.add(tok)
        return self

    def predict(self, text: str) -> dict:
        tokens = [t for t in tokenize(text) if t in self.vocab]
        scores: dict[str, float] = {}
        vocab_size = len(self.vocab)
        for label, doc_count in self.class_counts.items():
            score = math.log(doc_count / self.total_docs)
            total_words = sum(self.word_counts[label].values())
            denom = total_words + self.alpha * vocab_size
            for tok in tokens:
                score += math.log(
                    (self.word_counts[label][tok] + self.alpha) / denom)
            scores[label] = score
        # Softmax over log-scores for calibrated-looking probabilities.
        peak = max(scores.values())
        exp_scores = {k: math.exp(v - peak) for k, v in scores.items()}
        total = sum(exp_scores.values())
        probabilities = {k: round(v / total, 4)
                         for k, v in sorted(exp_scores.items(),
                                            key=lambda kv: -kv[1])}
        best = next(iter(probabilities))
        return {"category": best, "confidence": probabilities[best],
                "probabilities": probabilities,
                "tokens_used": len(tokens)}


def load_training(data_dir: Path) -> list[dict]:
    payload = json.loads((data_dir / "training.json").read_text())
    return payload["examples"]


def evaluate(examples: list[dict]) -> dict:
    """Leave-one-out cross-validation accuracy."""
    correct = 0
    for i, held in enumerate(examples):
        train = examples[:i] + examples[i + 1:]
        model = NaiveBayesClassifier().fit(train)
        if model.predict(held["text"])["category"] == held["label"]:
            correct += 1
    return {"examples": len(examples), "correct": correct,
            "accuracy": round(correct / len(examples), 4) if examples else 0.0,
            "method": "leave-one-out cross-validation"}
