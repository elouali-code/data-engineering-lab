"""Text normalisation applied before vectorisation.

Kept deliberately small: TF-IDF handles lowercasing/tokenising, but support
tickets contain URLs, emails, order numbers and long digit strings that carry
no category signal and blow up the vocabulary. We replace them by placeholder
tokens so the model can still use "there was a number here".
"""
from __future__ import annotations

import re

_URL = re.compile(r"https?://\S+|www\.\S+")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_NUMBER = re.compile(r"\b\d[\d,./-]*\b")
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lowercase and mask URLs, emails and numbers."""
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = _URL.sub(" urltoken ", text)
    text = _EMAIL.sub(" emailtoken ", text)
    text = _NUMBER.sub(" numtoken ", text)
    return _SPACES.sub(" ", text).strip()
