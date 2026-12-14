"""Honest fallback: this is not a general-purpose language model."""
class TinyLanguageModel:
    name = "KAREN-RETRIEVAL-FALLBACK"

    def generate(self, prompt, context=None, max_chars=500):
        return (
            "این موضوع هنوز در حافظهٔ من پاسخ تأییدشده‌ای ندارد. "
            "می‌توانم در وب جست‌وجو کنم یا مدیر می‌تواند پاسخ معتبری آموزش دهد."
        )
