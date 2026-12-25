"""Rangées de groupes en haut de la boîte unifiée, comme dans Spark : sous le titre de période, une rangée par groupe (Épinglés, Notifications,
Newsletters, Invitations…) avec son icône, le nombre de messages, un point bleu s'il y a des non lus, et SEULEMENT les expéditeurs (avatar + nom).
Un clic ouvre le groupe."""
from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .. import groups as G
from . import ui_icons as UI
from .ui_widgets import draw_avatar

ICONS = {"pinned": "📌", "notif": "🔔", "news": "📰", "invite": "📅", "reply": "↩", "mine": "👤"}
DRAWN = {"pinned": ("pin", "#f97316"), "notif": ("bell", "#4f8cff"), "news": ("news", "#a78bfa"), "invite": ("calendar", "#14b8a6"), "reply": ("reply", "#22c55e"),
         "mine": ("user", "#ec4899")}
TILE_MIN = 330                                   # largeur d'une tuile : une à trois par rangée selon la place


class _Who(QWidget):
    """Expéditeurs d'un groupe : avatar + nom, côte à côte, tronqués à la largeur disponible."""

    def __init__(self, theme_fn):
        super().__init__()
        self.theme_fn, self.people = theme_fn, []
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setMinimumWidth(10)
        self.setFixedHeight(26)

    def sizeHint(self):
        return QSize(200, 26)

    def paintEvent(self, _e):
        t = self.theme_fn()
        p = QPainter(self)
        f = QFont(self.font())
        f.setPixelSize(12)
        p.setFont(f)
        x, fm = 0, p.fontMetrics()
        for name, key in self.people:
            w = fm.horizontalAdvance(name) + 24 + 14
            if x + 60 > self.width():
                break
            draw_avatar(p, QRect(x, 4, 18, 18), name, key, t)
            room = min(fm.horizontalAdvance(name), self.width() - x - 26)
            p.setPen(QColor(t["dim"]))
            p.drawText(QRect(x + 26, 0, room, 26), Qt.AlignVCenter | Qt.AlignLeft, fm.elidedText(name, Qt.ElideRight, room))
            x += w
        p.end()


class GroupRows(QWidget):
    opened = Signal(str)

    def __init__(self, theme_fn):
        super().__init__()
        self.theme_fn = theme_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 0, 14, 4)
        lay.setSpacing(4)
        self.heading = QLabel()
        self.heading.setObjectName("caption")
        self.heading.setContentsMargins(8, 8, 0, 2)
        lay.addWidget(self.heading)
        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        lay.addLayout(self.grid)
        self.rows, self.shown, self.icons, self._cols = {}, [], {}, 0
        for key in G.ROW_ORDER:
            b = QPushButton()
            b.setObjectName("grouprow")
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setMinimumHeight(62)
            row = QHBoxLayout(b)
            row.setContentsMargins(12, 8, 14, 8)
            row.setSpacing(12)
            icon, name, count, dot, who = QLabel(ICONS[key]), QLabel(), QLabel(), QLabel("●"), _Who(theme_fn)
            for w in (dot, icon, name, count):
                w.setAttribute(Qt.WA_TransparentForMouseEvents)
            icon.setFixedSize(38, 38)
            icon.setAlignment(Qt.AlignCenter)
            name.setStyleSheet("font-weight: 700;")
            count.setObjectName("dim")
            head = QHBoxLayout()
            head.setSpacing(8)
            for w in (name, count, dot):
                head.addWidget(w)
            head.addStretch(1)
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addLayout(head)
            col.addWidget(who)
            row.addWidget(icon)
            row.addLayout(col, 1)
            b.clicked.connect(lambda _c=False, k=key: self.opened.emit(k))
            self.rows[key] = (b, dot, name, count, who)
            self.icons[key] = icon
            b.hide()
        self.retint()
        self.hide()

    def retint(self):
        """Icônes et point « non lu » aux couleurs du thème courant."""
        t = self.theme_fn()
        for key, icon in self.icons.items():
            name, color = DRAWN[key]
            pm = UI.pixmap(name, color, 19)
            if pm is not None:
                icon.setPixmap(pm)
            icon.setStyleSheet("background: rgba(%d,%d,%d,0.18); border-radius: %dpx; font-size: 17px;" % (*(int(color[i:i + 2], 16) for i in (1, 3, 5)), min(t["rs"] + 1, 12)))
            self.rows[key][1].setStyleSheet("color: %s; font-size: 9px;" % t["accent"])

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._arrange()

    def _arrange(self):
        """Une à trois tuiles par rangée ; la dernière rangée occupe toute la largeur."""
        cols = max(1, min(3, len(self.shown) or 1, (self.width() - 28) // TILE_MIN or 1))
        if (cols, tuple(self.shown)) == self._cols:
            return
        self._cols = (cols, tuple(self.shown))
        while self.grid.count():
            self.grid.takeAt(0)
        for i, key in enumerate(self.shown):
            self.grid.addWidget(self.rows[key][0], i // cols, i % cols)
        for c in range(3):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)

    def update_rows(self, digest, heading=""):
        """digest : sortie de groups.digest ; seuls les groupes qui ont des messages sont montrés ; `heading` : titre de période au-dessus."""
        labels, any_, shown = G.labels(), False, []
        for key, (b, dot, name, count, who) in self.rows.items():
            d = (digest or {}).get(key)
            b.setVisible(bool(d))
            if not d:
                continue
            any_ = True
            shown.append(key)
            name.setText(labels[key])
            count.setText(str(d["n"]))
            dot.setText("●" if d["unread"] else "")
            who.people = list(zip(d["senders"], d["keys"]))
            who.update()
        self.shown = shown
        self._arrange()
        self.heading.setText(heading.upper())
        self.heading.setVisible(bool(heading))
        self.setVisible(any_)
