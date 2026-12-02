"""KAREN CORE: a small character n-gram model trained from scratch.
It is an educational prototype, not a modern general-purpose LLM.
"""
from collections import defaultdict, Counter
from pathlib import Path
import random
import re

class TinyLanguageModel:
    name = "KAREN-CORE-NGRAM-0.2"

    def __init__(self, corpus_path, order=4):
        self.path = Path(corpus_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.order = order
        if not self.path.exists():
            self.path.write_text(
                "سلام! من کارن ای‌آی هستم. من یک مدل آزمایشی مستقل هستم. "
                "برای بهتر شدن به داده آموزشی باکیفیت نیاز دارم.\n",
                encoding="utf-8"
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

    def generate(self, prompt, context=None, max_chars=700):
        if not self.transitions:
            return "هنوز داده آموزشی ندارم. مدیر می‌تواند از بخش آموزش به من متن اضافه کند."
        # Prompt/context seed generation; this prototype imitates character patterns.
        seed = " ".join((context or [])[-2:] + [prompt])
        window = (" " * self.order + seed)[-self.order:]
        out = []
        for _ in range(max_chars):
            choices = self.transitions.get(window)
            if not choices:
                window = " " * self.order
                choices = self.transitions.get(window)
                if not choices:
                    break
            chars, weights = zip(*choices.items())
            nxt = random.choices(chars, weights=weights, k=1)[0]
            out.append(nxt)
            window = (window + nxt)[-self.order:]
            if len(out) > 100 and nxt in "؟.!\\n":
                break
        answer = "".join(out).strip()
        if len(answer) < 3:
            return "هنوز برای این سؤال داده آموزشی کافی ندارم. لطفاً دانش مرتبطی به من آموزش بده."
        return answer
