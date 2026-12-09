"""
Tradução da interface. Os textos do código da interface e das verificações estão em inglês e `T()` os
traduz para português; as mensagens do núcleo (planejador, pegada), escritas em português, são
traduzidas para inglês quando o idioma é inglês. Os dicionários ficam em `i18n_pt.py`.
"""
import re

_lang = "en"


def set_language(lang):
    global _lang
    _lang = lang if lang in ("en", "pt") else "en"


def language():
    return _lang


def T(text):
    from . import i18n_pt as d
    if not isinstance(text, str):
        return text
    if _lang == "pt":
        if text in d.PT:
            return d.PT[text]
        for rx, fn in d.PT_RE:
            m = rx.fullmatch(text)
            if m:
                return fn(*m.groups())
        return text
    if text in d.EN:
        return d.EN[text]
    for rx, rep in d.EN_RE:
        if rx.search(text):
            text = rx.sub(rep, text)
    return text
