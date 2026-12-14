import re

MOTIFS = [
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}"), "[TELEPHONE]"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "[IP]"),
    (re.compile(r"(?i)\b(token|api[_-]?key|password|mot de passe)\s*[:=]\s*\S+"), r"\1=[SECRET]"),
]


def anonymiser(texte):
    for motif, remplacement in MOTIFS:
        texte = motif.sub(remplacement, texte)
    return texte
