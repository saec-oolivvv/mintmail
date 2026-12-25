"""Tuiles communes : fichier joint (rédaction et lecture), adresse e-mail avec son état, aperçu d'un style, pastilles de couleur d'accent."""
import os
import time

from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QListWidget, QPushButton, QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget

from .. import pollplan as PP
from ..i18n import tr
from . import theme as T
from . import ui_icons as UI
from .ui_widgets import draw_avatar, draw_icon

KINDS = {"pdf": ("#ef4444", "PDF"), "sheet": ("#16a34a", "XLS"), "doc": ("#3b82f6", "DOC"), "slides": ("#f97316", "PPT"), "archive": ("#d97706", "ZIP"),
         "image": ("#8b5cf6", "IMG"), "audio": ("#ec4899", "AUD"), "video": ("#db2777", "VID"), "mail": ("#0ea5e9", "@"), "text": ("#64748b", "TXT")}
EXTS = {"pdf": "pdf", "xls": "sheet", "xlsx": "sheet", "ods": "sheet", "csv": "sheet", "doc": "doc", "docx": "doc", "odt": "doc", "rtf": "doc", "ppt": "slides",
        "pptx": "slides", "odp": "slides", "zip": "archive", "gz": "archive", "7z": "archive", "rar": "archive", "tar": "archive", "png": "image", "jpg": "image",
        "jpeg": "image", "gif": "image", "webp": "image", "bmp": "image", "svg": "image", "heic": "image", "mp3": "audio", "wav": "audio", "ogg": "audio", "m4a": "audio",
        "mp4": "video", "mov": "video", "avi": "video", "mkv": "video", "eml": "mail", "txt": "text", "md": "text", "log": "text"}
THUMB_MAX = 15_000_000                           # au-delà, pas de vignette : l'ouverture figerait la fenêtre


def file_look(name: str):
    """(couleur, étiquette courte, genre) d'un fichier d'après son extension."""
    ext = os.path.splitext(name or "")[1].lstrip(".").lower()
    kind = EXTS.get(ext, "")
    color, label = KINDS.get(kind, ("#64748b", ext.upper()[:4] or "?"))
    return color, label, kind


def app_palette(t) -> QPalette:
    """Couleurs du thème pour tout ce que Qt dessine lui-même (zones défilantes, texte indicatif, titres grisés…) : sinon il prend celles du bureau."""
    p = QPalette()
    for role, key in ((QPalette.Window, "bg"), (QPalette.Base, "field"), (QPalette.AlternateBase, "card"), (QPalette.Button, "card"), (QPalette.ToolTipBase, "card"),
                      (QPalette.WindowText, "text"), (QPalette.Text, "text"), (QPalette.ButtonText, "text"), (QPalette.ToolTipText, "text"), (QPalette.PlaceholderText, "dim"),
                      (QPalette.Highlight, "accent"), (QPalette.HighlightedText, "on"), (QPalette.Link, "ink"), (QPalette.Mid, "line")):
        p.setColor(role, QColor(t[key]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(t["dim"]))
    return p


class FileTile(QFrame):
    """Fichier : vignette ou pastille de son type, nom, taille. Clic : ouvrir ; ✕ (rédaction) : retirer."""
    clicked = Signal()
    removed = Signal()

    def __init__(self, t, name, size, path="", removable=False, tip="", width=0):
        super().__init__()
        self.t, self.name = t, name
        self.setObjectName("filetile")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(54)
        if width:
            self.setFixedWidth(width)
        else:
            self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setToolTip(name + ("\n" + tip if tip else ""))
        self.setAccessibleName("%s, %s" % (name, size))
        color, label, kind = file_look(name)
        badge = QLabel(label)
        badge.setFixedSize(38, 38)
        badge.setAlignment(Qt.AlignCenter)
        badge.setAttribute(Qt.WA_TransparentForMouseEvents)
        badge.setStyleSheet("background: %s; color: #ffffff; border-radius: 9px; font-size: 11px; font-weight: 800; min-width: 38px; max-width: 38px;" % color)
        pm = self._thumb(path) if kind == "image" else None
        if pm is not None:
            badge.setPixmap(pm)
            badge.setStyleSheet("background: transparent; min-width: 38px; max-width: 38px;")
        self.lab, sub = QLabel(name), QLabel(size)
        self.lab.setStyleSheet("font-weight: 600; font-size: 13px;")
        self.lab.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sub.setObjectName("dim")
        sub.setStyleSheet("font-size: 12px;")
        for w in (self.lab, sub):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(self.lab)
        col.addWidget(sub)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 6, 6)
        lay.setSpacing(10)
        lay.addWidget(badge)
        lay.addLayout(col, 1)
        self.close_btn = None
        if removable:
            x = self.close_btn = QPushButton("")
            x.setObjectName("flat")
            ic = UI.icon("x", t["dim"], size=14)
            x.setIcon(ic)
            x.setText("✕" if ic.isNull() else "")
            x.setFixedSize(28, 28)
            x.setStyleSheet("padding: 0;")
            x.setToolTip(tr("Retirer cette pièce jointe"))
            x.setAccessibleName(tr("Retirer cette pièce jointe") + " " + name)
            x.clicked.connect(self.removed.emit)
            lay.addWidget(x)

    @staticmethod
    def _thumb(path):
        try:
            if not path or os.path.getsize(path) > THUMB_MAX:
                return None
        except OSError:
            return None
        src = QPixmap(path)
        if src.isNull():
            return None
        src = src.scaled(76, 76, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        out = QPixmap(76, 76)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, 76, 76), 18, 18)
        p.setClipPath(clip)
        p.drawPixmap(-(src.width() - 76) // 2, -(src.height() - 76) // 2, src)
        p.end()
        out.setDevicePixelRatio(2)
        return out

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.lab.setText(self.lab.fontMetrics().elidedText(self.name, Qt.ElideMiddle, max(40, self.width() - (106 if self.close_btn else 72))))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


def account_state(engine, aid):
    """(état, texte) d'une boîte : ok, bad ou wait, d'après la dernière relève et la réception instantanée."""
    at, err = getattr(engine, "last_sync", {}).get(aid, (0, ""))
    push = getattr(engine, "push_state", {}).get(aid, "")
    if err:
        return "bad", err
    if push == PP.OTHER:
        return "ok", tr("Veillée par une autre de vos machines") + (" · " + time.strftime("%H:%M", time.localtime(at)) if at else "")
    if at:
        return "ok", tr("Relevée à %s") % time.strftime("%H:%M", time.localtime(at))
    if push and push != "ok":
        return "bad", push
    return ("ok", tr("Connectée")) if push == "ok" else ("wait", tr("Pas encore relevée"))


CARD_H = 86
STATE_COLORS = {"ok": "#22c55e", "bad": "#ef4444", "wait": "#94a3b8"}


class _AccountDelegate(QStyledItemDelegate):
    def __init__(self, theme_fn, state_fn, parent):
        super().__init__(parent)
        self.theme_fn, self.state_fn = theme_fn, state_fn

    def sizeHint(self, option, index):
        return index.data(Qt.SizeHintRole) or QSize(240, CARD_H)

    def paint(self, p, option, index):
        t, a = self.theme_fn(), index.data(Qt.UserRole) or {}
        state, text = self.state_fn(a.get("id", ""))
        sel, hover = bool(option.state & QStyle.State_Selected), bool(option.state & QStyle.State_MouseOver)
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        box = QRectF(option.rect).adjusted(4, 4, -4, -4)
        path = QPainterPath()
        path.addRoundedRect(box, min(t["r"], 12), min(t["r"], 12))
        p.fillPath(path, QColor(t["hover"] if hover or sel else t["field"]))
        p.setPen(QPen(QColor(t["accent"] if sel else t["line"]), 1.6 if sel else 1))
        p.drawPath(path)
        name, mail = a.get("name") or a.get("email", ""), a.get("email", "")
        draw_avatar(p, QRect(int(box.left()) + 12, int(box.center().y()) - 18, 36, 36), name, mail, t)
        x, w = int(box.left()) + 60, int(box.width()) - 72
        f = QFont(option.font)
        for y, px, bold, color, txt in ((6, 14, True, t["text"], name), (27, 12, None, t["dim"], mail), (47, 12, False, t["dim"], text)):
            f.setPixelSize(px)
            f.setBold(bool(bold))
            p.setFont(f)
            dx = 0
            if bold is False:                                   # ligne d'état : pastille de couleur devant le texte
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(STATE_COLORS[state]))
                p.drawEllipse(QRectF(x, box.top() + y + 7, 8, 8))
                dx = 15
                if state == "bad":
                    color = T.readable("#ef4444", t["field"])
            p.setPen(QColor(color))
            p.drawText(QRectF(x + dx, box.top() + y, w - dx, 22), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(txt, Qt.ElideRight, w - dx))
        p.restore()


class AccountList(QListWidget):
    """Adresses en cartes, sur une à trois colonnes ; la hauteur suit le nombre d'adresses (jamais de défilement dans le défilement)."""

    def __init__(self, theme_fn, state_fn):
        super().__init__()
        self.setViewMode(QListWidget.IconMode)
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setWrapping(True)
        self.setMouseTracking(True)
        self.setObjectName("accountcards")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setItemDelegate(_AccountDelegate(theme_fn, state_fn, self))
        self.fit()

    def fit(self):
        n, w = self.count(), max(240, self.viewport().width() - 2)
        cols = max(1, min(3, w // 330, n or 1))
        self.setGridSize(QSize(w // cols, CARD_H))
        for i in range(n):
            self.item(i).setSizeHint(QSize(w // cols, CARD_H))
        self.setFixedHeight(CARD_H * max(1, -(-n // cols)) + 6)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()


class StylePicker(QWidget):
    """Styles visuels présentés par un aperçu miniature aux vraies couleurs, clair ou sombre selon le mode choisi."""
    picked = Signal(str)

    def __init__(self, config, styles, dark_fn):
        super().__init__()
        self.config, self.styles, self.dark_fn = config, list(styles.items()), dark_fn
        self.setMinimumWidth(320)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(tr("Style visuel"))
        self._fit()

    def sizeHint(self):
        return QSize(760, self.height())

    def _cols(self):
        return 4 if self.width() >= 620 else 2

    def _fit(self):
        self.setFixedHeight(128 * (-(-len(self.styles) // self._cols())))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _box(self, i):
        cols = self._cols()
        w = self.width() // cols
        return QRect(i % cols * w, i // cols * 128, w, 128).adjusted(0, 0, -10, -10)

    def pick(self, i):
        self.picked.emit(self.styles[i % len(self.styles)][0])
        self.update()

    def mouseReleaseEvent(self, e):
        for i in range(len(self.styles)):
            if self._box(i).contains(e.position().toPoint()):
                self.pick(i)

    def keyPressEvent(self, e):
        step = {Qt.Key_Right: 1, Qt.Key_Left: -1}.get(e.key())
        if step is None:
            return super().keyPressEvent(e)
        cur = next((i for i, (k, _v) in enumerate(self.styles) if k == self.config.get("style")), 0)
        self.pick(cur + step)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        now = T.resolve(self.config, self.dark_fn())
        for i, (key, meta) in enumerate(self.styles):
            on = key == (self.config.get("style") or now["style"])
            t = T.resolve({"style": key, "theme": "dark" if now["dark"] else "light", "accent": self.config.get("accent") if on else meta["accent"]})
            box = QRectF(self._box(i)).adjusted(2, 2, -2, -26)
            clip = QPainterPath()
            clip.addRoundedRect(box, 10, 10)
            p.fillPath(clip, QColor(t["bg"]))
            rad = 4 if t["r"] > 8 else 1
            bar = lambda x, y, w, h, c, a=255: (p.setPen(Qt.NoPen), p.setBrush(QColor(*QColor(c).getRgb()[:3], a)), p.drawRoundedRect(QRectF(box.left() + x, box.top() + y, w, h), rad, rad))
            side, x0 = box.width() * 0.26, box.width() * 0.26 + 12
            bar(8, 10, side - 6, 10, t["accent"])
            for k in range(4):
                bar(8, 28 + k * 12, (side - 6) * (0.9 - 0.13 * k), 5, t["dim"], 150)
            bar(x0, 10, box.width() - x0 - 8, 20, t["accent"], 200)
            for k in range(3):
                bar(x0, 36 + k * 18, box.width() - x0 - 8, 14, t["card"])
                p.setBrush(QColor(t["avatars"][(k * 3) % 8]))
                p.drawEllipse(QRectF(box.left() + x0 + 4, box.top() + 39 + k * 18, 8, 8))
                bar(x0 + 17, 41 + k * 18, (box.width() - x0) * (0.6 - 0.1 * k), 4, t["text"], 190)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(now["accent"] if on else now["line"]), 2.4 if on else 1))
            p.drawPath(clip)
            f = QFont(self.font())
            f.setPixelSize(13)
            f.setBold(on)
            p.setFont(f)
            p.setPen(QColor(now["text"] if on else now["dim"]))
            p.drawText(QRectF(box.left() + 2, box.bottom() + 5, box.width(), 18), Qt.AlignLeft | Qt.AlignVCenter, meta["label"].split(" — ")[0])
        p.end()


class AccentPicker(QWidget):
    """Couleur d'accent : une rangée de pastilles."""
    picked = Signal(str)

    def __init__(self, config, accents):
        super().__init__()
        self.config, self.accents = config, accents
        self.setFixedSize(36 * len(accents) + 4, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setAccessibleName(tr("Couleur d'accent"))

    def _at(self, e):
        i = int(e.position().x()) // 36
        return i if 0 <= i < len(self.accents) else -1

    def mouseMoveEvent(self, e):
        i = self._at(e)
        self.setToolTip(self.accents[i][0] if i >= 0 else "")

    def mouseReleaseEvent(self, e):
        i = self._at(e)
        if i >= 0:
            self.picked.emit(self.accents[i][1])
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        cur = (self.config.get("accent") or "").lower()
        for i, (_n, c) in enumerate(self.accents):
            r = QRectF(i * 36 + 6, 6, 24, 24)
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor(c).lighter(112))
            g.setColorAt(1, QColor(c))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(r)
            if c.lower() == cur:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(c), 2))
                p.drawEllipse(r.adjusted(-4, -4, 4, 4))
        p.end()


def nav_icon(name, color) -> QIcon:
    """Icône d'une ligne de navigation : trait de couleur sur un carré arrondi de la même teinte."""
    out = QPixmap(56, 56)
    out.fill(Qt.transparent)
    out.setDevicePixelRatio(2)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    c = QColor(color)
    c.setAlpha(44)
    p.setBrush(c)
    p.drawRoundedRect(QRectF(0, 0, 28, 28), 8, 8)
    draw_icon(p, name, color, 6, 6, 16)
    p.end()
    ic = QIcon()
    for mode in (QIcon.Normal, QIcon.Selected, QIcon.Active):
        ic.addPixmap(out, mode)
    return ic
