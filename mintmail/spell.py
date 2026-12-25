"""Correcteur orthographique, sans Qt : parle au correcteur déjà installé (enchant-2, hunspell ou aspell) par son mode « -a ». Rien n'est envoyé sur Internet.
Sans correcteur ou sans dictionnaire pour la langue : available() est faux et le rédacteur n'affiche rien."""
import re
import shutil
import subprocess
import threading
from typing import Dict, List, Optional

TOOLS = ("enchant-2", "hunspell", "aspell")
DICTS = {"fr": ("fr_FR", "fr"), "en": ("en_US", "en_GB", "en"), "nl": ("nl_NL", "nl_BE", "nl"), "de": ("de_DE", "de"), "es": ("es_ES", "es")}
WORD = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*")
SKIP = re.compile(r"\S*(?:@|://|www\.)\S*", re.I)
MAX_WORD = 40


def words(text: str) -> List[tuple]:
    """[(position, longueur, mot)] à vérifier : ni adresses, ni liens, ni sigles, ni mots d'une ou deux lettres."""
    holes = [m.span() for m in SKIP.finditer(text or "")]
    return [(m.start(), len(m.group()), m.group()) for m in WORD.finditer(text or "")
            if 2 < len(m.group()) <= MAX_WORD and not m.group().isupper() and not any(a <= m.start() < b for a, b in holes)]


class Speller:
    """Un correcteur par langue, gardé ouvert. check() est bloquant : à appeler hors du fil de l'interface."""

    def __init__(self, lang: str):
        self.lang, self.known = lang, {}                         # mot → None (juste) ou suggestions (faux)
        self._lock, self._proc = threading.Lock(), None
        self._dead = lang not in DICTS

    def available(self) -> bool:
        with self._lock:
            return self._open()

    def _open(self) -> bool:
        if self._proc is not None and self._proc.poll() is None:
            return True
        if self._dead:
            return False
        for tool in TOOLS:
            exe = shutil.which(tool)
            for d in DICTS[self.lang] if exe else ():
                p = None
                try:
                    args = [exe, "-a", "-d", d] + (["-i", "utf-8"] if tool == "hunspell" else ["--encoding=utf-8"] if tool == "aspell" else [])
                    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace")
                    if p.stdout.readline().startswith("@(#)"):
                        self._proc = p
                        return True
                except OSError:
                    pass
                if p is not None:
                    p.kill()
                    p.wait()
        self._dead = True
        return False

    def check(self, todo) -> Dict[str, Optional[List[str]]]:
        """{mot: None si juste, sinon suggestions}. Un correcteur qui s'arrête ne déclare jamais un mot faux."""
        out = {}
        with self._lock:
            for w in dict.fromkeys(todo):
                if w not in self.known:
                    if not self._open():
                        break
                    try:
                        self.known[w] = self._ask(w)
                    except (OSError, ValueError):
                        self._proc, self._dead = None, True
                        break
                out[w] = self.known[w]
        return out

    def _ask(self, word):
        self._proc.stdin.write("^" + word.replace("’", "'") + "\n")          # « ^ » : le mot n'est jamais pris pour une commande
        self._proc.stdin.flush()
        bad, sugg = False, []
        while True:
            line = self._proc.stdout.readline()
            if not line:
                raise OSError("speller stopped")
            line = line.rstrip("\n")
            if not line:
                break
            if line[0] in "&?#":
                bad = True
                if line[0] == "&" and ":" in line:
                    sugg += [x.strip() for x in line.split(":", 1)[1].split(",")]
        return sugg[:6] if bad else None

    def close(self):
        with self._lock:
            p, self._proc, self._dead = self._proc, None, True
        if p is not None:
            p.kill()
            p.wait()
