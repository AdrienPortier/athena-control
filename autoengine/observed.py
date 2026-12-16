"""Ce qu'on lit hors de la sauvegarde : les constantes des fichiers et les totaux de modificateurs journalisés par le mod."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gamedata  # noqa: E402

_LOG = re.compile(r"\[(\d{4})\.(\d\d)\.(\d\d)\.\d\d\]: ATHENA\|(\w+)\|(\w+)=(-?[\d.]+)")


def defines(*words):
    """{NOM: valeur} des constantes des fichiers dont le nom contient un des mots."""
    out = {}
    with open(os.path.join(gamedata.path(), "common", "defines", "00_defines.lua"), encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r"\s*([A-Z][A-Z0-9_]+)\s*=\s*(-?\d+(?:\.\d+)?)\s*,", line)
            if m and any(w in m[1] for w in words):
                out[m[1]] = float(m[2])
    return out


def modifiers(log):
    """{(pays, « AAAA.M.J »): {jeton: valeur}}."""
    out = {}
    with open(log, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = _LOG.search(line)
            if m:
                out.setdefault((m[4], "%s.%d.%d" % (m[1], int(m[2]), int(m[3]))), {})[m[5]] = float(m[6])
    return out
