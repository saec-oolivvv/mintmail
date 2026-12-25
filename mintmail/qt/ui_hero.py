"""Bandeau d'accueil de la boîte de réception : salutation, non lus et ciel de l'heure (matin, journée, soir, nuit). Peint à la main, sans image."""
import datetime

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..i18n import tr

# moment → (couleurs du ciel de gauche à droite, astre)
SKIES = {"morning": (("#3b5bdb", "#7c6cf0", "#f59f7a"), "#ffd8a8"), "day": (("#2563eb", "#3b82f6", "#38bdf8"), "#fff3bf"),
         "evening": (("#4c2a85", "#a0438f", "#f0815a"), "#ffc078"), "night": (("#151a3d", "#2a2468", "#4a3a9c"), "#e9ecff")}


def moment(hour: int) -> str:
    return "night" if hour < 6 or hour >= 22 else "morning" if hour < 11 else "day" if hour < 18 else "evening"


def greeting(hour: int) -> str:
    return tr("Bonjour") if 5 <= hour < 12 else tr("Bon après-midi") if 12 <= hour < 18 else tr("Bonsoir")


def summary(unread: int, today: int) -> str:
    first = tr("Tout est lu") if not unread else tr("1 message non lu") if unread == 1 else tr("%d messages non lus") % unread
    return first + ("  ·  " + (tr("1 reçu aujourd'hui") if today == 1 else tr("%d reçus aujourd'hui") % today) if today else "")


class Hero(QWidget):
    def __init__(self, theme_fn, now=None):
        super().__init__()
        self.theme_fn, self._now = theme_fn, now or datetime.datetime.now
        self.title, self.sub = "", ""
        self.setFixedHeight(104)

    def set_state(self, title, unread, today):
        state = (title, summary(unread, today))
        if state != (self.title, self.sub):
            self.title, self.sub = state
            self.setAccessibleName("%s, %s" % state)
        self.update()

    def paintEvent(self, _e):
        t, hour = self.theme_fn(), self._now().hour
        colors, star = SKIES[moment(hour)]
        if t["style"] in ("papier", "terminal"):             # styles à palette stricte : un ciel dans leur propre teinte
            a = QColor(t["accent"])
            colors = (a.darker(230).name(), a.darker(165).name(), a.darker(115).name()) if t["style"] == "papier" else ("#06210f", "#0b3a1c", "#12603a")
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        box = QRectF(self.rect()).adjusted(14, 2, -14, -6)
        rad = min(t["r"], 18)
        clip = QPainterPath()
        clip.addRoundedRect(box, rad, rad)
        p.setClipPath(clip)
        g = QLinearGradient(box.topLeft(), box.bottomRight())
        for i, c in enumerate(colors):
            g.setColorAt(i / 2, QColor(c))
        p.fillRect(box, g)
        # astre et halo, à droite
        c = QPointF(box.right() - 92, box.top() + 44)
        glow = QRadialGradient(c, 120)
        near, far = QColor(star), QColor(star)
        near.setAlpha(120)
        far.setAlpha(0)
        glow.setColorAt(0, near)
        glow.setColorAt(1, far)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, 120, 120)
        disc = QPainterPath()
        disc.addEllipse(c, 22, 22)
        if moment(hour) == "night":                          # croissant et quelques étoiles
            bite = QPainterPath()
            bite.addEllipse(c + QPointF(10, -7), 19, 19)
            disc = disc.subtracted(bite)
            p.setBrush(QColor(255, 255, 255, 150))
            for dx, dy, r in ((-150, -20, 1.4), (-210, 14, 1.1), (-120, 26, 1.6), (-262, -10, 1.3), (-330, 22, 1.0), (54, -18, 1.3), (46, 28, 1.1)):
                p.drawEllipse(c + QPointF(dx, dy), r, r)
        p.setBrush(QColor(star))
        p.drawPath(disc)
        # collines douces au premier plan
        for dy, alpha in ((0, 26), (14, 34)):
            hill = QPainterPath(QPointF(box.left() + box.width() * 0.35, box.bottom() + 2))
            hill.cubicTo(box.left() + box.width() * 0.55, box.bottom() - 46 + dy, box.left() + box.width() * 0.72, box.bottom() - 4 + dy,
                         box.right() + 2, box.bottom() - 40 + dy)
            hill.lineTo(box.right() + 2, box.bottom() + 2)
            hill.closeSubpath()
            p.setBrush(QColor(255, 255, 255, alpha))
            p.drawPath(hill)
        # textes
        x, w = int(box.left()) + 24, int(box.width()) - 230
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 215))
        p.drawText(QRectF(x, box.top() + 14, w, 18), Qt.AlignVCenter | Qt.AlignLeft, greeting(hour))
        f.setPixelSize(24)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(x, box.top() + 32, w, 32), Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(self.title, Qt.ElideRight, w))
        f.setPixelSize(13)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 230))
        p.drawText(QRectF(x, box.top() + 66, w, 18), Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(self.sub, Qt.ElideRight, w))
        p.end()
