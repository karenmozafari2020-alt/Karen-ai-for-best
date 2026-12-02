"""Small character n-gram fallback model. Not a general-purpose LLM."""
from collections import defaultdict, Counter
from pathlib import Path
import random
import re


class TinyLanguageModel:
    name = "KAREN-CORE-NGRAM-0.3"

    def __init__(self, corpus_path, order=4):
        self.path = Path(corpus_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.order = order
        if not self.path.exists():
            self.path.write_text(
                "سلام! من کارن هستم. برای پاسخ بهتر باید مهارت‌های مرتبط به من آموزش داده شود.\n",
                encoding="utf-8",
            )
        self.transitions = defaultdict(Counter)
        self.character_count = 0
        self.train()

    def train(self):
        text = self.path.read_text(encoding="utf-8")
        self.character_count = len(text)
        self.transitions.clear()
        padded = (" " * self.order) + text
        for i in range(self.order, len(padded)):
            self.transitions[padded[i-self.order:i]][padded[i]] += 1

    def learn(self, text):
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return 0
        with self.path.open("a", encoding="utf-8") as f:
            f.write("\n" + cleaned + "\n")
        self.train()
        return len(cleaned)

    def generate(self, prompt, context=None, max_chars=500):
        return (
            "برای این درخواست هنوز مهارت مشخصی به من آموزش داده نشده است. "
            "مدیر می‌تواند نمونه سؤال و پاسخ درست را در بخش آموزش ثبت کند."
        )
