"""Pré-filtre gratuit (sans IA) : garde les avis plausibles pour limiter le coût."""

from __future__ import annotations

import re
import unicodedata

from .boamp import Notice
from .profile import ClientProfile


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _pattern(keyword: str) -> re.Pattern:
    """Racine longue (« photovolta ») : sous-chaîne. Sigle court (« PAC ») : mot entier,
    sinon « PAC » correspondrait à « espace » ou « capacité »."""
    k = re.escape(normalize(keyword.strip()))
    return re.compile(rf"(?<![a-z0-9]){k}(?![a-z0-9])" if len(keyword.strip()) <= 4 else k)


def keyword_hits(notice: Notice, keywords: list[str]) -> list[str]:
    haystack = normalize(" ".join([notice.objet, *notice.descripteurs]))
    return [k for k in keywords if k.strip() and _pattern(k).search(haystack)]


def prefilter(notices: list[Notice], profile: ClientProfile) -> list[tuple[Notice, list[str]]]:
    """Avis du bon département, sans mot exclu, avec au moins un mot-clé ; triés par nb de mots-clés."""
    kept: list[tuple[Notice, list[str]]] = []
    for n in notices:
        if profile.departements and not set(n.departements) & set(profile.departements):
            continue
        if keyword_hits(n, profile.exclusions):
            continue
        hits = keyword_hits(n, profile.mots_cles)
        if hits:
            kept.append((n, hits))
    kept.sort(key=lambda x: len(x[1]), reverse=True)
    return kept[: profile.max_avis_ia]
