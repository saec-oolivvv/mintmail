"""Zone de texte du rédacteur : fichiers et images déposés ou collés joints au message, orthographe soulignée pendant la frappe, suggestions au clic droit."""
import os
import tempfile
import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QTextEdit

from .. import langdetect as LD
from .. import spell as SP
from ..i18n import tr
from .composing import QUOTE_MARK, SIG_MARK

_SPELLERS = {}                                              # un correcteur par langue, partagé par toutes les fenêtres


def speller(lang):
    if lang not in _SPELLERS:
        _SPELLERS[lang] = SP.Speller(lang)
    return _SPELLERS[lang]


def local_files(mime):
    return [u.toLocalFile() for u in mime.urls() if u.isLocalFile() and os.path.isfile(u.toLocalFile())] if mime.hasUrls() else []


class _Bridge(QObject):
    done = Signal(object, object)                           # (langue, {mot: suggestions})


class SpellHighlighter(QSyntaxHighlighter):
    """Souligne les mots faux. La vérification se fait en fond ; la citation et la signature ne sont pas vérifiées."""
    OWN, SIGNATURE, QUOTE = 0, 1, 2

    def __init__(self, doc, ignored, fallback="fr", enabled=True):
        super().__init__(doc)
        self.ignored, self.fallback, self.enabled = ignored, fallback, enabled
        self.lang, self.results, self.todo, self.busy = fallback, {}, set(), False
        self.fmt = QTextCharFormat()
        self.fmt.setUnderlineStyle(QTextCharFormat.SpellCheckUnderline)
        self.fmt.setUnderlineColor(QColor("#ef4444"))
        self.bridge = _Bridge()
        self.bridge.done.connect(self._done)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._run)
        self.lang_timer = QTimer(self)
        self.lang_timer.setSingleShot(True)
        self.lang_timer.timeout.connect(self._detect)
        doc.contentsChanged.connect(lambda: self.lang_timer.start(900))

    def own_text(self):
        """Texte écrit par la personne : ni citation ni signature."""
        t = self.document().toPlainText().split(QUOTE_MARK)[0].split(SIG_MARK)
        return "".join(t[::2])

    def _detect(self):
        found = LD.detect(self.own_text(), 6)
        lang = found[0] if found and found[0] in SP.DICTS else self.lang
        if lang != self.lang:
            self.lang, self.results, self.todo = lang, {}, set()
            self.rehighlight()

    def set_enabled(self, on):
        self.enabled = on
        self.rehighlight()

    def highlightBlock(self, text):
        state = max(0, self.previousBlockState())
        own, i = [], 0
        for i, ch in enumerate(text):                      # découpe la ligne : à la personne, signature, citation
            if ch == QUOTE_MARK:
                state = self.QUOTE
            elif ch == SIG_MARK and state != self.QUOTE:
                state = self.OWN if state == self.SIGNATURE else self.SIGNATURE
            own.append(state == self.OWN and ch != SIG_MARK)
        self.setCurrentBlockState(state)
        if not self.enabled:
            return
        for pos, n, w in SP.words(text):
            if not all(own[pos:pos + n]) or w.lower() in self.ignored:
                continue
            if w not in self.results:
                self.todo.add(w)
                self.timer.start(350)
            elif self.results[w] is not None:
                self.setFormat(pos, n, self.fmt)

    def _run(self):
        if self.busy or not self.todo:
            return
        self.busy, todo, lang = True, sorted(self.todo), self.lang
        self.todo = set()
        bridge = self.bridge

        def work():
            res = speller(lang).check(todo)
            try:
                bridge.done.emit(lang, {w: res.get(w) for w in todo})
            except RuntimeError:                            # fenêtre fermée entre-temps
                pass
        threading.Thread(target=work, daemon=True).start()

    def _done(self, lang, res):
        self.busy = False
        if lang == self.lang:
            self.results.update(res)
            if any(v is not None for v in res.values()):
                self.rehighlight()
        if self.todo:
            self.timer.start(50)


class Editor(QTextEdit):
    files = Signal(list)                                    # fichiers déposés ou collés : à joindre

    def __init__(self, config, fallback="fr"):
        super().__init__()
        self.config = config
        self.ignored = {str(w).lower() for w in config.get("spell_words") or []}
        self.spell = SpellHighlighter(self.document(), self.ignored, fallback, config.get("spellcheck") is not False)

    # -- fichiers et images
    def canInsertFromMimeData(self, mime):
        return bool(local_files(mime)) or mime.hasImage() or super().canInsertFromMimeData(mime)

    def insertFromMimeData(self, mime):
        paths = local_files(mime)
        if paths:
            self.files.emit(paths)
        elif mime.hasImage() and not mime.hasText() and not mime.hasHtml():      # capture d'écran collée
            path = os.path.join(tempfile.mkdtemp(prefix="mintmail-"), time.strftime("image-%Y%m%d-%H%M%S.png"))
            image = mime.imageData()
            if image is not None and image.save(path, "PNG"):
                self.files.emit([path])
        else:
            super().insertFromMimeData(mime)

    # -- orthographe
    def word_at(self, pos):
        """(curseur sur le mot, mot) à cet endroit s'il est souligné, sinon (None, "")."""
        c = self.cursorForPosition(pos)
        at, block = c.positionInBlock(), c.block()
        for start, n, w in SP.words(block.text()):
            if start <= at <= start + n and self.spell.enabled and w.lower() not in self.ignored and self.spell.results.get(w) is not None:
                c.setPosition(block.position() + start)
                c.setPosition(block.position() + start + n, QTextCursor.KeepAnchor)
                return c, w
        return None, ""

    def learn(self, word):
        self.ignored.add(word.lower())
        self.config["spell_words"] = sorted(self.ignored)[:5000]
        self.config.save()
        self.spell.rehighlight()

    def toggle_spell(self, on):
        self.config["spellcheck"] = bool(on)
        self.config.save()
        self.spell.set_enabled(bool(on))

    def build_menu(self, pos):
        menu = self.createStandardContextMenu(pos)
        first = menu.actions()[0] if menu.actions() else None
        cursor, word = self.word_at(pos)
        if word:
            items = [(s, lambda s=s: cursor.insertText(s)) for s in self.spell.results[word]]
            items.append((tr("Ajouter « %s » au dictionnaire") % word, lambda: self.learn(word)))
            for label, fn in items:
                a = menu.addAction(label, fn)
                menu.removeAction(a)
                menu.insertAction(first, a)
            menu.insertSeparator(first)
        menu.addSeparator()
        act = menu.addAction(tr("Vérifier l'orthographe"))
        act.setCheckable(True)
        act.setChecked(self.spell.enabled)
        act.toggled.connect(self.toggle_spell)
        return menu

    def contextMenuEvent(self, ev):
        self.build_menu(ev.pos()).exec(ev.globalPos())
