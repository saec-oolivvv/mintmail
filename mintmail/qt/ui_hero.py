"""Bandeau d'accueil de la boîte de réception : salutation, non lus, ciel de l'heure (matin, journée, soir, nuit) et décor de la saison
ou de la fête (voir seasons.py et ui_decor.py). Peint à la main, sans image."""
import datetime
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from .. import seasons as SE
from ..i18n import tr
from . import ui_decor as D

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
    FPS = 12                                                # assez pour un mouvement doux
    AWAKE = 40                                              # secondes d'animation après l'arrivée sur la fenêtre ou un survol ; ensuite le décor se fige (batterie)

    def __init__(self, theme_fn, now=None, options=None):
        """options() → (décor des saisons et des fêtes, décor animé)."""
        super().__init__()
        self.theme_fn, self._now, self._options = theme_fn, now or datetime.datetime.now, options or (lambda: (True, True))
        self.title, self.sub = "", ""
        self._sky, self._sky_key, self._t = None, None, 3.2
        self._until = 0.0
        self.setFixedHeight(112)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def set_state(self, title, unread, today):
        state = (title, summary(unread, today))
        if state != (self.title, self.sub):
            self.title, self.sub = state
            self.setAccessibleName("%s, %s" % state)
        self._pace()
        self.update()

    def _pace(self):
        """L'animation ne tourne que si le bandeau est visible, dans la fenêtre active, et si elle est voulue."""
        go = self.isVisible() and self.window().isActiveWindow() and all(self._options()) and time.monotonic() < self._until
        if go and not self._timer.isActive():
            self._timer.start(1000 // self.FPS)
        elif not go:
            self._timer.stop()

    def wake(self):
        self._until = time.monotonic() + self.AWAKE
        self._pace()

    def enterEvent(self, e):
        super().enterEvent(e)
        self.wake()

    def _tick(self):
        self._t += 1 / self.FPS
        self._pace()
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self.window().installEventFilter(self)
        self.wake()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._timer.stop()

    def eventFilter(self, obj, e):
        if e.type() == QEvent.WindowActivate:
            self.wake()
        elif e.type() == QEvent.WindowDeactivate:
            self._timer.stop()
        return False

    def period(self):
        return SE.period(self._now().date()) if self._options()[0] else SE.Period("", "")

    def _paint_sky(self, box, colors, star, key, hour, rad):
        """Ciel, astre et halo : peints une fois, puis réutilisés à chaque image de l'animation."""
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(box, rad, rad)
        p.setClipPath(clip)
        g = QLinearGradient(box.topLeft(), box.bottomRight())
        for i, c in enumerate(colors):
            g.setColorAt(i / 2, QColor(c))
        p.fillRect(box, g)
        c = QPointF(box.right() - (min(420, box.width() * 0.42) if key else 92), box.top() + (34 if key else 44))
        r = 17 if key else 22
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
        disc.addEllipse(c, r, r)
        if moment(hour) == "night" or (key in D.NIGHT_SKY and moment(hour) == "evening"):    # croissant et quelques étoiles
            bite = QPainterPath()
            bite.addEllipse(c + QPointF(r * 0.45, -r * 0.32), r * 0.86, r * 0.86)
            disc = disc.subtracted(bite)
            p.setBrush(QColor(255, 255, 255, 150))
            for dx, dy, q in ((-150, -20, 1.4), (-90, 14, 1.1), (-120, 26, 1.6), (62, -10, 1.3), (130, 6, 1.0), (54, -18, 1.3), (210, -14, 1.2), (290, 4, 1.1), (350, -16, 1.4)):
                p.drawEllipse(c + QPointF(dx, dy), q, q)
        p.setBrush(QColor(star))
        p.drawPath(disc)
        if not key:                                          # sans décor : collines douces au premier plan
            for dy, alpha in ((0, 26), (14, 34)):
                hill = QPainterPath(QPointF(box.left() + box.width() * 0.35, box.bottom() + 2))
                hill.cubicTo(box.left() + box.width() * 0.55, box.bottom() - 46 + dy, box.left() + box.width() * 0.72, box.bottom() - 4 + dy,
                             box.right() + 2, box.bottom() - 40 + dy)
                hill.lineTo(box.right() + 2, box.bottom() + 2)
                hill.closeSubpath()
                p.setBrush(QColor(255, 255, 255, alpha))
                p.drawPath(hill)
        p.end()
        return pm

    def paintEvent(self, _e):
        t, hour, per = self.theme_fn(), self._now().hour, self.period()
        colors, star = SKIES[moment(hour)]
        dark = moment(hour) in ("evening", "night")
        if t["style"] in ("papier", "terminal"):             # styles à palette stricte : un ciel dans leur propre teinte
            a = QColor(t["accent"])
            colors = (a.darker(230).name(), a.darker(165).name(), a.darker(115).name()) if t["style"] == "papier" else ("#06210f", "#0b3a1c", "#12603a")
        elif per.key in D.FEAST_SKY:
            colors = D.FEAST_SKY[per.key]
        elif per.key in D.NIGHT_SKY and dark:
            colors = D.NIGHT_SKY[per.key]
        box = QRectF(self.rect()).adjusted(14, 2, -14, -6)
        rad = min(t["r"], 18)
        key = (self.width(), self.height(), colors, star, per.key, moment(hour), rad, self.devicePixelRatioF())
        if key != self._sky_key:
            self._sky, self._sky_key = self._paint_sky(box, colors, star, per.key, hour, rad), key
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.drawPixmap(0, 0, self._sky)
        if per.key and box.width() >= 520:                   # trop étroit : le texte passe avant le décor
            clip = QPainterPath()
            clip.addRoundedRect(box, rad, rad)
            p.setClipPath(clip)
            D.paint(p, per.key, box, self._t, dark)
            shade = QLinearGradient(box.left(), 0, box.left() + box.width() * 0.5, 0)      # le texte garde un fond calme
            shade.setColorAt(0, QColor(0, 0, 0, 46))
            shade.setColorAt(1, QColor(0, 0, 0, 0))
            p.fillRect(QRectF(box.left(), box.top(), box.width() * 0.5, box.height()), shade)
            p.setClipping(False)
        # textes
        x, w = int(box.left()) + 24, int(min(box.width() - 48, max(240, box.width() * 0.5)))
        hello = greeting(hour) + (", " + per.text if per.text else "")
        f = QFont(self.font())
        for y, h, px, bold, alpha, text in ((16, 18, 13, True, 225, hello), (35, 32, 24, True, 255, self.title), (71, 18, 13, False, 235, self.sub)):
            f.setPixelSize(px)
            f.setBold(bold)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, alpha))
            p.drawText(QRectF(x, box.top() + y, w, h), Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(text, Qt.ElideRight, w))
        p.end()
