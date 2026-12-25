"""Décors du bandeau d'accueil : saisons et fêtes, dessinés à la main par-dessus le ciel de l'heure. Discrets : à droite et au premier plan, jamais sur le texte.
Chaque décor reçoit le peintre, le cadre, l'heure de l'animation `t` (secondes) et `dark` (soir ou nuit)."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QPolygonF, QRadialGradient


def _c(hex_, a=255):
    c = QColor(hex_)
    c.setAlpha(a)
    return c


def _seeds(n, seed):
    """Tirages stables : les mêmes flocons d'une image à l'autre, donc un mouvement continu."""
    r = random.Random(seed)
    return [tuple(r.random() for _ in range(5)) for _ in range(n)]


def _veil(x, box):
    """Transparence selon la position : rien sous le texte (à gauche), tout à droite."""
    return max(0.0, min(1.0, (x - box.left() - box.width() * 0.30) / (box.width() * 0.22)))


def _ground(p, box, color, amp=16, base=20, seed=0.0):
    path = QPainterPath(QPointF(box.left(), box.bottom() + 2))
    steps = 40
    for i in range(steps + 1):
        x = box.left() + box.width() * i / steps
        # le sol descend et disparaît vers la gauche : jamais derrière le texte
        path.lineTo(x, box.bottom() + 2 - (2 + base + amp * 0.5 * (math.sin(i * 0.33 + seed) + math.sin(i * 0.13 + seed * 2))) * _veil(x, box) ** 0.7)
    path.lineTo(box.right() + 2, box.bottom() + 2)
    path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPath(path)


def _fall(p, box, t, n, seed, speed, draw):
    """Particules qui tombent en se balançant ; draw(x, y, taille 0..1, transparence 0..1, phase)."""
    h = box.height() + 24
    for a, b, c, d, e in _seeds(n, seed):
        y = box.top() - 12 + (b * h + t * speed * (0.5 + c)) % h
        x = box.left() + a * box.width() + math.sin(t * (0.4 + d) + e * 6.28) * (6 + 10 * d)
        v = _veil(x, box)
        if v > 0:
            draw(x, y, c, v, e * 6.28 + t * (0.5 + d))


def snow(p, box, t, n=95):
    p.setPen(Qt.NoPen)

    def flake(x, y, s, v, _ph):
        p.setBrush(QColor(255, 255, 255, int(235 * v * (0.45 + 0.55 * s))))
        p.drawEllipse(QPointF(x, y), 1.1 + 1.9 * s, 1.1 + 1.9 * s)
    _fall(p, box, t, n, 7, 13, flake)


def fir(p, x, base, h, snowy=True, color="#14532d"):
    for k in range(3):                                      # trois étages
        w, top, bot = h * (0.24 + 0.11 * k), base - h + h * 0.22 * k, base - h + h * (0.42 + 0.25 * k)
        tri = QPolygonF([QPointF(x, top), QPointF(x + w, bot), QPointF(x - w, bot)])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color).lighter(100 + 14 * k))
        p.drawPolygon(tri)
        if snowy:
            p.setBrush(QColor(255, 255, 255, 215))
            p.drawPolygon(QPolygonF([QPointF(x, top), QPointF(x + w * 0.42, top + (bot - top) * 0.42), QPointF(x + w * 0.12, top + (bot - top) * 0.33),
                                     QPointF(x - w * 0.10, top + (bot - top) * 0.46), QPointF(x - w * 0.42, top + (bot - top) * 0.42)]))
    p.setBrush(QColor("#5b3a1e"))
    p.drawRect(QRectF(x - h * 0.05, base - h * 0.09, h * 0.10, h * 0.11))


def _star(p, c, r, color, points=5, inner=0.45, turn=-90):
    pts = []
    for i in range(points * 2):
        a, q = math.radians(turn + i * 180 / points), r if i % 2 == 0 else r * inner
        pts.append(QPointF(c.x() + q * math.cos(a), c.y() + q * math.sin(a)))
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPolygon(QPolygonF(pts))


def _house(p, x, base, s, t, seed):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#3b2a4d"))
    p.drawRect(QRectF(x, base - s * 0.62, s, s * 0.66))
    p.setBrush(QColor(255, 255, 255, 235))                  # toit enneigé
    p.drawPolygon(QPolygonF([QPointF(x - s * 0.12, base - s * 0.60), QPointF(x + s / 2, base - s * 1.06), QPointF(x + s * 1.12, base - s * 0.60)]))
    glow = 200 + int(40 * math.sin(t * 1.3 + seed))
    p.setBrush(QColor(255, 206, 110, glow))
    for k in (0.18, 0.58):
        p.drawRoundedRect(QRectF(x + s * k, base - s * 0.42, s * 0.24, s * 0.24), 1.5, 1.5)


def christmas(p, box, t, dark):
    _ground(p, box, QColor(255, 255, 255, 120), 14, 24, 1.2)
    r, g = box.right(), box.bottom() - 13
    for dx, h in ((330, 34), (292, 46), (62, 44), (28, 58)):
        fir(p, r - dx, g + 3, h)
    _house(p, r - 252, g + 2, 30, t, 0)
    _house(p, r - 212, g + 3, 24, t, 2)
    x, h = r - 142, 72                                      # le sapin décoré
    fir(p, x, g + 5, h, color="#166534")
    for i, (dx, dy) in enumerate(((-9, .30), (7, .36), (-14, .52), (2, .50), (15, .56), (-20, .76), (-6, .72), (9, .78), (23, .76))):
        on = 0.55 + 0.45 * math.sin(t * 2.1 + i * 1.7)
        col = QColor(("#fbbf24", "#f87171", "#60a5fa")[i % 3])
        c = QPointF(x + dx, g + 5 - h + h * dy)
        halo = QRadialGradient(c, 7)
        halo.setColorAt(0, _c(col.name(), int(150 * on)))
        halo.setColorAt(1, _c(col.name(), 0))
        p.setBrush(halo)
        p.drawEllipse(c, 7, 7)
        p.setBrush(_c(col.name(), int(140 + 115 * on)))
        p.drawEllipse(c, 2.1, 2.1)
    _star(p, QPointF(x, g + 4 - h), 6.5, QColor("#fde047"))
    _ground(p, box, QColor(255, 255, 255, 225), 8, 8, 3.1)
    snow(p, box, t)


def nicolas(p, box, t, dark):
    christmas_ground = QColor(255, 255, 255, 215)
    r, g = box.right(), box.bottom() - 12
    for dx, h in ((240, 40), (205, 54), (40, 50)):
        fir(p, r - dx, g + 3, h)
    x = r - 128                                             # souliers et cadeaux
    for dx, w, h, col, rib in ((0, 30, 24, "#dc2626", "#fde68a"), (34, 24, 32, "#2563eb", "#ffffff"), (-28, 22, 18, "#16a34a", "#fecaca")):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(x + dx, g + 4 - h, w, h), 2, 2)
        p.setBrush(QColor(rib))
        p.drawRect(QRectF(x + dx + w / 2 - 2, g + 4 - h, 4, h))
        p.drawEllipse(QPointF(x + dx + w / 2 - 4, g + 2 - h), 4, 2.6)
        p.drawEllipse(QPointF(x + dx + w / 2 + 4, g + 2 - h), 4, 2.6)
    _ground(p, box, christmas_ground, 8, 8, 3.1)
    snow(p, box, t, 60)


def newyear(p, box, t, dark):
    """Feux d'artifice : chaque fusée monte, éclate, retombe, puis recommence ailleurs."""
    for i, (a, b, c, d, e) in enumerate(_seeds(9, 26)):
        cycle = 4.6 + 1.5 * d
        n, u = divmod(t + e * cycle, cycle)
        q = random.Random(int(n) * 31 + i)
        x, y = box.right() - 40 - q.random() * min(430, box.width() * 0.45), box.top() + 16 + q.random() * 34
        col = QColor(("#fde047", "#f472b6", "#67e8f9", "#a7f3d0", "#fca5a5")[int(n + i) % 5])
        if u < 0.9:                                         # montée
            k = u / 0.9
            p.setPen(QPen(_c("#ffffff", 190), 1.6))
            yy = box.bottom() + (y - box.bottom()) * k
            p.drawLine(QPointF(x, yy), QPointF(x, min(box.bottom(), yy + 9)))
            continue
        k = (u - 0.9) / 1.9
        if k >= 1:
            continue
        rad, fade = 34 * (1 - (1 - k) ** 3), int(255 * (1 - k) ** 1.2)
        for ring, count in ((1.0, 16), (0.58, 10)):
            for j in range(count):
                an = 2 * math.pi * (j + 0.5 * (ring < 1)) / count
                pt = QPointF(x + rad * ring * math.cos(an), y + rad * ring * math.sin(an) + 13 * k * k)
                p.setPen(Qt.NoPen)
                p.setBrush(_c(col.name() if ring == 1 else "#ffffff", fade))
                p.drawEllipse(pt, 1.8 - 0.7 * k, 1.8 - 0.7 * k)
    p.setPen(Qt.NoPen)                                      # toits de la ville
    x, r = box.right() - min(520, box.width() * 0.5), random.Random(3)
    while x < box.right():
        w, h = 16 + r.random() * 26, 10 + r.random() * 24
        v = _veil(x, box)
        p.setBrush(QColor(12, 14, 40, int(170 * v)))
        p.drawRect(QRectF(x, box.bottom() - h, w, h + 2))
        p.setBrush(QColor(255, 214, 120, int(210 * v)))
        for wx in range(int(w // 9)):
            if r.random() < 0.6:
                p.drawRect(QRectF(x + 4 + wx * 9, box.bottom() - h + 5, 2.6, 3.4))
        x += w + 1


def _heart(c, s):
    h = QPainterPath(QPointF(c.x(), c.y() + s * 0.9))
    h.cubicTo(c.x() - s * 1.7, c.y() - s * 0.2, c.x() - s * 0.8, c.y() - s * 1.3, c.x(), c.y() - s * 0.4)
    h.cubicTo(c.x() + s * 0.8, c.y() - s * 1.3, c.x() + s * 1.7, c.y() - s * 0.2, c.x(), c.y() + s * 0.9)
    return h


def valentine(p, box, t, dark):
    h = box.height() + 30
    for a, b, c, d, e in _seeds(44, 14):
        y = box.bottom() + 14 - (b * h + t * 9 * (0.5 + c)) % h
        x = box.left() + a * box.width() + math.sin(t * 0.6 + e * 6.28) * 9
        v = _veil(x, box)
        p.setPen(Qt.NoPen)
        p.setBrush(_c(("#fecdd3", "#fb7185", "#ffffff")[int(e * 3)], int(235 * v * (0.5 + 0.5 * c))))
        p.drawPath(_heart(QPointF(x, y), 4 + 8 * c))


def _flower(p, x, base, h, col, sway):
    top = QPointF(x + sway, base - h)
    p.setPen(QPen(QColor("#15803d"), 1.8))
    stem = QPainterPath(QPointF(x, base))
    stem.quadTo(QPointF(x, base - h * 0.5), top)
    p.setBrush(Qt.NoBrush)
    p.drawPath(stem)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(col))
    for k in range(5):
        a = math.radians(72 * k - 90)
        p.drawEllipse(QPointF(top.x() + 3.6 * math.cos(a), top.y() + 3.6 * math.sin(a)), 2.9, 2.9)
    p.setBrush(QColor("#fde047"))
    p.drawEllipse(top, 2.2, 2.2)


def _meadow(p, box, t, flowers=14):
    _ground(p, box, QColor(34, 139, 74, 150), 12, 17, 0.6)
    _ground(p, box, QColor(74, 175, 92, 235), 9, 9, 2.2)
    for i, (a, b, c, d, e) in enumerate(_seeds(flowers, 5)):
        x = box.right() - 20 - a * min(420, box.width() * 0.42)
        _flower(p, x, box.bottom() - 4, 14 + 12 * b, ("#fda4af", "#ffffff", "#c4b5fd", "#fdba74")[i % 4], 2.2 * math.sin(t * 0.9 + e * 6))


def easter(p, box, t, dark):
    _meadow(p, box, t, 7)
    g = box.bottom() - 6
    for dx, s, col, band in ((236, 11, "#f9a8d4", "#ffffff"), (206, 13, "#93c5fd", "#fde68a"), (150, 12, "#fde68a", "#fb923c"), (44, 12, "#c4b5fd", "#ffffff")):
        c = QPointF(box.right() - dx, g - s)
        egg = QPainterPath()
        egg.addEllipse(c, s * 0.78, s)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col))
        p.drawPath(egg)
        p.save()
        p.setClipPath(egg, Qt.IntersectClip)
        p.setBrush(QColor(band))
        p.drawRect(QRectF(c.x() - s, c.y() - 1.8, 2 * s, 3.6))
        for k in range(-2, 3):
            p.drawEllipse(QPointF(c.x() + k * 4.6, c.y() - s * 0.5), 1.2, 1.2)
            p.drawEllipse(QPointF(c.x() + k * 4.6, c.y() + s * 0.5), 1.2, 1.2)
        p.restore()
    x, hop = box.right() - 96, 3 * abs(math.sin(t * 1.6))   # le lapin
    y = g - hop
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#fdf6ee"))
    p.drawEllipse(QPointF(x, y - 9), 12, 9.5)
    p.drawEllipse(QPointF(x + 11, y - 19), 7.2, 6.8)
    for dx, tilt in ((8, -14), (13, 8)):
        p.save()
        p.translate(x + dx, y - 24)
        p.rotate(tilt)
        p.setBrush(QColor("#fdf6ee"))
        p.drawEllipse(QPointF(0, -8), 2.7, 9)
        p.setBrush(QColor("#fbcfe8"))
        p.drawEllipse(QPointF(0, -8), 1.2, 6.2)
        p.restore()
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(x - 12, y - 9), 4, 4)
    p.setBrush(QColor("#3f2d23"))
    p.drawEllipse(QPointF(x + 13.5, y - 20), 1.2, 1.2)


def mayday(p, box, t, dark):
    """Brins de muguet."""
    _ground(p, box, QColor(34, 139, 74, 190), 9, 9, 1.0)
    for i, dx in enumerate((210, 168, 120, 78, 40)):
        x, base, s = box.right() - dx, box.bottom() - 3, 2.5 * math.sin(t * 0.8 + i)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#15803d"))
        leaf = QPainterPath(QPointF(x, base))
        leaf.cubicTo(x - 24, base - 22, x - 16, base - 48, x - 7, base - 58)
        leaf.cubicTo(x + 4, base - 40, x + 6, base - 18, x, base)
        p.drawPath(leaf)
        p.setPen(QPen(QColor("#4ade80"), 1.6))
        p.setBrush(Qt.NoBrush)
        stem = QPainterPath(QPointF(x + 2, base))
        stem.cubicTo(x + 6, base - 26, x + 10, base - 48, x + 24 + s, base - 54)
        p.drawPath(stem)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        for k in range(5):
            q = stem.pointAtPercent(0.5 + 0.12 * k)
            p.drawEllipse(QPointF(q.x() + 2.5, q.y() + 5), 3.1, 3.4)


def halloween(p, box, t, dark):
    _ground(p, box, QColor(30, 16, 40, 200), 10, 10, 0.4)
    p.setPen(Qt.NoPen)
    for i, (dx, dy, s) in enumerate(((290, 24, 1.0), (232, 42, 0.7), (60, 20, 0.85))):       # chauves-souris
        x, y, f = box.right() - dx + 10 * math.sin(t * 0.5 + i * 2), box.top() + dy + 4 * math.sin(t * 0.9 + i), 5 * s * math.sin(t * 7 + i)
        bat = QPainterPath(QPointF(x, y))
        for m in (1, -1):
            bat.moveTo(x, y - 2 * s)
            bat.cubicTo(x + m * 6 * s, y - 8 * s - f, x + m * 13 * s, y - 7 * s - f, x + m * 17 * s, y - 1 * s - f)
            bat.cubicTo(x + m * 12 * s, y - 2 * s, x + m * 8 * s, y + 1 * s, x, y + 4 * s)
        p.setBrush(QColor(24, 12, 34, 225))
        p.drawPath(bat)
    for i, (dx, s) in enumerate(((196, 14), (156, 20), (112, 12))):                          # citrouilles éclairées
        c = QPointF(box.right() - dx, box.bottom() - 3 - s * 0.78)
        for k in (-0.55, 0.55, 0):
            p.setBrush(QColor("#ea580c") if k else QColor("#fb923c"))
            p.drawEllipse(QPointF(c.x() + k * s, c.y()), s * 0.62, s * 0.8)
        p.setBrush(QColor("#3f6212"))
        p.drawRoundedRect(QRectF(c.x() - 2, c.y() - s * 1.06, 4, s * 0.32), 1.5, 1.5)
        p.setBrush(QColor(255, 224, 102, 205 + int(45 * math.sin(t * 5 + i * 2))))
        for m in (-1, 1):
            p.drawPolygon(QPolygonF([QPointF(c.x() + m * s * 0.36, c.y() - s * 0.34), QPointF(c.x() + m * s * 0.56, c.y() - s * 0.02), QPointF(c.x() + m * s * 0.16, c.y() - s * 0.02)]))
        mouth = QPainterPath(QPointF(c.x() - s * 0.55, c.y() + s * 0.2))
        mouth.quadTo(QPointF(c.x(), c.y() + s * 0.9), QPointF(c.x() + s * 0.55, c.y() + s * 0.2))
        mouth.quadTo(QPointF(c.x(), c.y() + s * 0.45), QPointF(c.x() - s * 0.55, c.y() + s * 0.2))
        p.drawPath(mouth)


def winter(p, box, t, dark):
    _ground(p, box, QColor(255, 255, 255, 110), 14, 22, 1.2)
    for dx, h in ((250, 34), (214, 46), (58, 42), (26, 56)):
        fir(p, box.right() - dx, box.bottom() - 9, h)
    _ground(p, box, QColor(255, 255, 255, 215), 8, 8, 3.1)
    snow(p, box, t, 70)


def spring(p, box, t, dark):
    _meadow(p, box, t)

    def petal(x, y, s, v, ph):
        p.save()
        p.translate(x, y)
        p.rotate(math.degrees(ph))
        p.setPen(Qt.NoPen)
        p.setBrush(_c("#fbcfe8", int(220 * v)))
        p.drawEllipse(QPointF(0, 0), 3.4 + s, 1.9 + s * 0.6)
        p.restore()
    _fall(p, box, t, 34, 11, 8, petal)


def summer(p, box, t, dark):
    """Mer calme et voiliers."""
    r = box.right()
    for k, (base, col) in enumerate(((26, "#7dd3fc"), (17, "#38bdf8"), (9, "#0ea5e9"))):
        if k == 1:
            for i, (dx, s) in enumerate(((250, 1.0), (52, 0.7))):
                x, y = r - dx + 5 * math.sin(t * 0.25 + i), box.bottom() - 18 + 1.6 * math.sin(t * 1.1 + i)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#ffffff"))
                p.drawPolygon(QPolygonF([QPointF(x, y - 30 * s), QPointF(x + 17 * s, y - 5 * s), QPointF(x, y - 5 * s)]))
                p.setBrush(QColor("#fecaca"))
                p.drawPolygon(QPolygonF([QPointF(x - 2, y - 26 * s), QPointF(x - 13 * s, y - 5 * s), QPointF(x - 2, y - 5 * s)]))
                p.setBrush(QColor("#7c2d12"))
                p.drawPolygon(QPolygonF([QPointF(x - 16 * s, y - 3 * s), QPointF(x + 19 * s, y - 3 * s), QPointF(x + 12 * s, y + 4 * s), QPointF(x - 10 * s, y + 4 * s)]))
        wave = QPainterPath(QPointF(box.left(), box.bottom() + 2))
        for i in range(61):
            x = box.left() + box.width() * i / 60
            wave.lineTo(x, box.bottom() - base * _veil(x, box) - 2.4 * math.sin(i * 0.8 + t * (0.7 + 0.3 * k) + k * 2))
        wave.lineTo(r + 2, box.bottom() + 2)
        wave.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(_c(col, 150 + 35 * k))
        p.drawPath(wave)


def autumn(p, box, t, dark):
    _ground(p, box, QColor(146, 64, 14, 130), 12, 17, 0.6)
    p.setPen(Qt.NoPen)
    for i, (dx, s) in enumerate(((262, 17), (222, 23), (52, 21), (20, 27))):
        x, g = box.right() - dx, box.bottom() - 9
        p.setBrush(QColor("#5b3a1e"))
        p.drawRect(QRectF(x - 2, g - s * 1.1, 4, s * 1.1))
        for ox, oy, q in ((-0.45, 1.3, 0.62), (0.45, 1.35, 0.62), (0, 1.75, 0.72)):
            p.setBrush(QColor(("#d97706", "#ea580c", "#b45309", "#f59e0b")[(i + int(oy * 10)) % 4]))
            p.drawEllipse(QPointF(x + ox * s, g - oy * s), q * s, q * s)
    _ground(p, box, QColor(180, 83, 9, 225), 8, 8, 2.2)

    def leaf(x, y, s, v, ph):
        p.save()
        p.translate(x, y)
        p.rotate(math.degrees(ph))
        path = QPainterPath(QPointF(-5 - 2 * s, 0))
        path.quadTo(QPointF(0, -4 - 2 * s), QPointF(5 + 2 * s, 0))
        path.quadTo(QPointF(0, 4 + 2 * s), QPointF(-5 - 2 * s, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(_c(("#fbbf24", "#f97316", "#dc2626")[int(s * 3) % 3], int(230 * v)))
        p.drawPath(path)
        p.restore()
    _fall(p, box, t, 34, 21, 11, leaf)


DECORS = {f.__name__: f for f in (christmas, nicolas, newyear, valentine, easter, mayday, halloween, winter, spring, summer, autumn)}
# ciel remplacé quand le décor l'exige, sinon celui de l'heure : (couleurs, astre) selon la clé puis le moment
FEAST_SKY = {"valentine": ("#831843", "#db2777", "#fb7185")}      # à toute heure
NIGHT_SKY = {"newyear": ("#0b1033", "#241a5e", "#4a2a7a"), "halloween": ("#1f1147", "#5b2270", "#c2530f")}


def paint(p, key, box, t, dark):
    fn = DECORS.get(key)
    if fn is not None:
        p.save()
        fn(p, box, t, dark)
        p.restore()
