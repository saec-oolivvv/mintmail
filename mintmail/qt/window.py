"""Fenêtre Qt (PySide6) : dossiers · liste des messages · lecteur. Module principal de l'interface Qt.
Le travail réseau tourne dans un fil de fond ; l'interface ne touche jamais le réseau."""
import datetime
import html as html_lib
import os
import re
import sys
import threading
import time

from PySide6.QtCore import QAbstractListModel, QModelIndex, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence, QTextDocument
from PySide6.QtWidgets import (QSystemTrayIcon, QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QInputDialog, QMessageBox, QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__
from ..htmlsafe import safe_to_open
from ..i18n import tr
from .. import notifyrules as NR
from .. import receipts as RC
from .. import shortcuts as SC
from .. import sections as SEC
from ..groups import label as G_label
from ..store import Cache, Config
from .. import updater
from . import ui_icons as UI
from .. import suspect as SU
from . import assistant as AS
from . import automation as AU
from . import composing as C
from . import readerai as RA
from . import theme as T
from . import viewmodel as vm
from .compose_window import ComposeWindow
from .settings_window import SettingsDialog
from .help_window import HelpDialog
from .updating import UpdateState, restart_command
from .ui_updates import UpdateBanner
from .ui_assistant import AssistantPanel
from .ui_grouprows import GroupRows
from .ui_hero import Hero
from . import ui_tiles as TL
from .ui_readercard import QuickReply, ReaderCard
from . import navtree as NT
from . import gestures as GS
from . import menus as MN
from . import ui_appicon as AI
from . import ui_infocol as IC
from . import savedsearch as SS
from . import imagetrust as IT
from . import aiwork as AW
from . import organizer as O
from . import syncing as SY
from .ai_window import AIMixin
from .organizer_window import OrganizerMixin
from .extras_window import ExtrasMixin
from .ui_organizer import MessageExtras
from . import organizer_window as OW
from .. import priority as PR
from .. import pollplan as PP
from ..store import CONFIG_DIR
from . import ui_activity as UA
from . import ui_badge as UB
from .. import qtdeps as QD
from ..store import DATA_DIR
from .ui_palette import Palette
from .ui_widgets import (QUICK, AccountRole, AvatarWidget, CountRole, DepthRole, FoldedRole, InfoRole, KeyRole, KindRole, LabelRole, MessageDelegate, MessageList, NameRole,
                         NavDelegate, NavList, ToggleRole)

IdRole = Qt.UserRole + 1


# symbole d'un bouton d'action → icône vectorielle (le symbole reste si QtSvg manque)
GLYPHS = {"↩": "reply", "↩↩": "replyall", "→": "forward", "🗄": "archive", "🗑": "trash", "⚠": "spam", "✔": "check", "⛔": "ban", "☆": "star", "📌": "pin",
          "✉": "mail", "📁": "folder", "⋯": "more", "✨": "sparkles"}


class MessageModel(QAbstractListModel):
    """Liste des messages d'une vue (versions allégées du cache)."""

    def __init__(self):
        super().__init__()
        self.msgs, self.infos, self.lead = [], [], ""

    def set_messages(self, msgs, meta=None, reads=None, lead=False, sections=True, levels=None):
        self.beginResetModel()
        self.msgs = list(msgs)
        self.infos = [vm.row_info(m) for m in self.msgs]
        if meta:
            AW.decorate(self.infos, self.msgs, meta)                       # résumé IA, « Important », « Suspect »
        for info, head in zip(self.infos, SEC.headings([m.date or 0 for m in self.msgs])):
            info["section"] = head if sections else ""                    # titre de période (Aujourd'hui, Hier, mois…) au-dessus de la première ligne de chaque période
        self.lead = ""
        if lead and self.infos:                                           # rangées de groupes au-dessus : elles portent le titre de la 1re période
            self.lead, self.infos[0]["section"] = self.infos[0]["section"], ""
        for info, m in zip(self.infos, self.msgs):
            r = (reads or {}).get(m.id)
            info["read_by"] = RC.eye_title(r) if r else ""                 # accusé de lecture reçu : œil dans la liste
            info["imp"] = (levels or {}).get(m.id, 0)                      # priorité (la vôtre, sinon celle de l'expéditeur)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.msgs)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self.msgs):
            return None
        if role == IdRole:
            return self.msgs[index.row()].id
        if role == InfoRole:
            return self.infos[index.row()]
        if role == Qt.DisplayRole:
            i = self.infos[index.row()]
            return "%s — %s" % (i["sender"], i["subject"])
        return None

    def row_of(self, mid):
        return next((r for r, m in enumerate(self.msgs) if m.id == mid), -1)

    def remove_ids(self, ids):
        """Retire tout de suite ces messages de la liste affichée (action instantanée : le serveur suit en fond)."""
        ids = set(ids)
        for r in range(len(self.msgs) - 1, -1, -1):
            if self.msgs[r].id in ids:
                self.beginRemoveRows(QModelIndex(), r, r)
                del self.msgs[r], self.infos[r]
                self.endRemoveRows()


NO_WEBENGINE_MARK = os.path.join(CONFIG_DIR, "no-webengine")          # posé quand le lecteur complet a échoué : lecteur simple tant que ce fichier existe


def _visible_text_len(html):
    import re
    return len(re.sub(r"\s+", " ", re.sub(r"<(style|script|head)[^>]*>.*?</\1>|<[^>]+>", " ", html or "", flags=re.S | re.I)).strip())


def _marker_active():
    """Le fichier « no-webengine » ne compte que s'il a été posé après un vrai échec (préfixe « v2: ») : ceux de la 1.55.1 venaient d'un faux « page vide » (JavaScript coupé) et sont effacés."""
    try:
        if not os.path.exists(NO_WEBENGINE_MARK):
            return False
        if open(NO_WEBENGINE_MARK).read().startswith("v2:"):
            return True
        os.remove(NO_WEBENGINE_MARK)
    except OSError:
        pass
    return False


class _TextReader(QTextBrowser):
    """Lecteur simple : comme QTextBrowser, mais les images distantes que le message a le droit de charger (le HTML assaini n'en contient pas sinon)
    sont téléchargées en fond (taille limitée) puis affichées, car QTextBrowser ne sait pas aller les chercher lui-même."""
    _got = Signal(str, bytes)

    def __init__(self):
        super().__init__()
        self._html, self._img, self._asked = "", {}, set()
        self._got.connect(self._arrived)

    def show_html(self, html):
        self._html = html
        # QTextBrowser ignore le fond de la page : un message HTML (texte sombre prévu pour fond blanc) s'affichait en gris sur le thème sombre, illisible
        self.setStyleSheet("QTextBrowser{background:#ffffff;color:#111111;border:none}" if "html{background:#fff;color:#111}" in html else "")
        self.setHtml(html)
        from ..util import remote_image_urls
        for u in remote_image_urls(html)[:40]:
            if u in self._img:
                self.document().addResource(QTextDocument.ImageResource, QUrl(u), self._img[u])
            elif u not in self._asked:
                self._asked.add(u)
                threading.Thread(target=self._fetch, args=(u,), daemon=True).start()

    def _fetch(self, url):
        import urllib.request
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 MintMail"})
            with urllib.request.urlopen(req, timeout=12) as r:
                data = r.read(6_000_000)
            self._got.emit(url, data)
        except Exception:
            pass

    def _arrived(self, url, data):
        from PySide6.QtGui import QImage
        img = QImage.fromData(data)
        if img.isNull():
            return
        self._img[url] = img
        bar = self.verticalScrollBar().value()
        self.document().addResource(QTextDocument.ImageResource, QUrl(url), img)
        self.setHtml(self._html)
        self.verticalScrollBar().setValue(bar)


def _make_reader(on_link, on_fail=None, force_text=False):
    """Lecteur HTML : QtWebEngine (JavaScript coupé, navigation interdite, liens filtrés) ; QTextBrowser si QtWebEngine manque, a échoué (fichier
    `no-webengine`) ou si MINTMAIL_QT_NO_WEBENGINE=1. `on_fail(raison)` est appelé si le lecteur complet plante ou affiche une page vide."""
    if not force_text and os.environ.get("MINTMAIL_QT_NO_WEBENGINE") != "1" and not _marker_active():
        try:
            from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
            from PySide6.QtWebEngineWidgets import QWebEngineView

            class SafePage(QWebEnginePage):
                def acceptNavigationRequest(self, url, nav_type, is_main_frame):
                    if nav_type == QWebEnginePage.NavigationTypeTyped or url.scheme() in ("about", "data"):
                        return True                        # chargement du message lui-même
                    on_link(url.toString())                # clic sur un lien : jamais ouvert dans le lecteur
                    return False

            view = QWebEngineView()
            view.setPage(SafePage(view))
            s = view.settings()
            s.setAttribute(QWebEngineSettings.JavascriptEnabled, False)
            s.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, False)
            s.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, False)
            s.setAttribute(QWebEngineSettings.PluginsEnabled, False)
            s.setAttribute(QWebEngineSettings.AllowRunningInsecureContent, False)
            blanks = [0]

            def check_blank(html):
                def got(text):
                    if (text or "").strip():
                        blanks[0] = 0
                    elif _visible_text_len(html) > 40:
                        blanks[0] += 1
                        if blanks[0] >= 2 and on_fail:             # deux messages de suite avec du texte, mais rien d'affiché : le lecteur complet ne marche pas ici
                            on_fail(tr("page vide"))
                try:
                    view.page().toPlainText(got)
                except RuntimeError:                                 # fenêtre fermée entre-temps
                    pass

            def show(html):
                view.setHtml(html, QUrl("about:blank"))
                # (pas de détection de « page vide » : toPlainText() est vide quand JavaScript est coupé, ce qui faisait basculer à tort vers le lecteur simple)
            view.show_html = show
            view.loadFinished.connect(lambda ok: None if ok or not on_fail else on_fail(tr("chargement échoué")))
            view.page().renderProcessTerminated.connect(lambda *_a: on_fail(tr("processus d'affichage arrêté")) if on_fail else None)
            view.kind = "webengine"
            return view
        except Exception:
            pass
    view = _TextReader()
    view.setOpenLinks(False)
    view.anchorClicked.connect(lambda u: on_link(u.toString()))
    view.kind = "text"
    return view


class _Bridge(QObject):
    done = Signal(object)          # résultat d'une tâche de fond, remis dans le fil de l'interface
    progress = Signal(object)      # avancement d'une mise à jour (version, texte, fraction)
    peer = Signal(object)          # une autre machine annonce un changement (veille partagée)
    p2p = Signal()                 # éléments reçus d'un autre poste à appliquer dans le fil de l'interface
    partial = Signal()             # une boîte vient de recevoir du nouveau pendant un relevé : afficher tout de suite
    mailev = Signal()              # une autre de vos machines vient d'agir sur des messages (lu, déplacé…) : rafraîchir
    newmail = Signal(str)          # le serveur annonce du nouveau pour ce compte (IMAP IDLE) : relever tout de suite


class MainWindow(ExtrasMixin, OrganizerMixin, AIMixin, QMainWindow):
    def __init__(self, config=None, cache=None):
        super().__init__()
        self.config, self.cache = config or Config(), cache or Cache()
        self.engine = vm.Engine(self.config, self.cache)
        self.select_mode = False
        self.rail, self.category, self.sync_engine, self._p2p_job = bool(self.config.get("rail")), None, None, None
        self.view_key, self.account, self.load_images, self.current = "inbox", "all", False, None
        self._busy, self._kept, self._tick, self._sending, self._composers = False, set(), 0, False, []
        self.t = T.resolve(self.config, self.system_dark())
        self.setWindowTitle("%s %s (Qt)" % (APP_NAME, __version__))
        self.setWindowIcon(AI.load())
        self.resize(1360, 840)
        self.setMinimumSize(900, 560)

        # -- barre latérale : marque, « Nouveau message », vues et dossiers, pied (état de synchronisation)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(252)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 18, 0, 10)
        sl.setSpacing(8)
        brand = QLabel(APP_NAME)
        brand.setObjectName("brand")
        logo = QLabel()
        logo.setPixmap(AI.load().pixmap(28, 28))
        brand.setContentsMargins(0, 0, 0, 0)
        brow = QHBoxLayout()
        brow.setContentsMargins(20, 0, 20, 4)
        brow.setSpacing(10)
        brow.addWidget(logo)
        brow.addWidget(brand, 1)
        sl.addLayout(brow)
        self._iconed = []                                          # (bouton, icône, taille, couleur du thème) : redessinés à chaque changement de thème
        self.new_btn = self._with_icon(QPushButton("  " + tr("Nouveau message")), "sign", 17, "on")
        self.new_btn.setObjectName("primary")
        self.new_btn.setCursor(Qt.PointingHandCursor)
        self.new_btn.clicked.connect(lambda: self.compose())
        nb = QHBoxLayout()
        nb.setContentsMargins(14, 4, 14, 8)
        nb.addWidget(self.new_btn)
        sl.addLayout(nb)
        self.brand_text = brand
        self.today_btn = self._with_icon(QPushButton("   " + tr("Aujourd'hui")), "calendar", 17)
        self.today_btn.setObjectName("navbtn")
        self.today_btn.setCursor(Qt.PointingHandCursor)
        self.today_btn.setToolTip(tr("Aujourd'hui : agenda, priorités, tâches, relances") + "  (T)")
        self.today_btn.clicked.connect(lambda: self.show_today())
        tb = QHBoxLayout()
        tb.setContentsMargins(10, 0, 10, 2)
        tb.addWidget(self.today_btn)
        sl.addLayout(tb)
        self.sidebar = side
        self.folders = NavList()
        self.folders.toggled.connect(self._toggle_folder)
        self.folders.setContextMenuPolicy(Qt.CustomContextMenu)
        self.folders.customContextMenuRequested.connect(self._nav_menu)
        self.folders.setMouseTracking(True)
        self.folders.setFrameShape(QFrame.NoFrame)
        self.nav_delegate = NavDelegate(self.t)
        self.folders.setItemDelegate(self.nav_delegate)
        self.folders.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self._build_sidebar()
        self.folders.currentRowChanged.connect(self._view_changed)
        self.folders.itemClicked.connect(self._nav_clicked)               # re-clic sur la ligne déjà choisie : le filtre de boîte suit quand même
        sl.addWidget(self.folders, 1)
        self.p2p_lbl = QLabel()
        self.p2p_lbl.setObjectName("footer")
        self.p2p_lbl.setContentsMargins(20, 0, 14, 0)
        self.p2p_lbl.hide()
        sl.addWidget(self.p2p_lbl)
        self.activity = UA.ActivityStrip()
        self.activity.clicked.connect(self.show_activity)
        sl.addWidget(self.activity)
        foot = QHBoxLayout()
        foot.setContentsMargins(20, 0, 14, 0)
        self.status = QLabel()
        self.status.setObjectName("footer")
        self.status.setWordWrap(True)
        foot.addWidget(self.status, 1)
        self.undo_btn = QPushButton()
        self.undo_btn.setObjectName("chip")
        self.undo_btn.clicked.connect(self._undo_send)
        self.undo_btn.hide()
        foot.addWidget(self.undo_btn)
        self.sync_btn = self._with_icon(QPushButton("⟳"), "refresh", 16)
        self.sync_btn.setObjectName("flat")
        self.sync_btn.setToolTip(tr("Synchronisation…").rstrip("…"))
        self.sync_btn.clicked.connect(lambda: self.sync())
        foot.addWidget(self.sync_btn)
        self.settings_btn = self._with_icon(QPushButton("⚙"), "gear", 17)
        self.settings_btn.setObjectName("flat")
        self.settings_btn.setToolTip(tr("Paramètres") + "  (Ctrl+,)")
        self.settings_btn.clicked.connect(lambda: self.show_settings())
        foot.addWidget(self.settings_btn)
        self.help_btn = self._with_icon(QPushButton("?"), "help", 17)
        self.help_btn.setObjectName("flat")
        self.help_btn.setToolTip(tr("Aide") + "  (F1)")
        self.help_btn.clicked.connect(lambda: self.show_help())
        foot.addWidget(self.help_btn)
        self.update_chip = QPushButton()
        self.update_chip.setObjectName("chip")
        self.update_chip.clicked.connect(lambda: self.show_settings(page="updates"))
        self.update_chip.hide()
        foot.insertWidget(0, self.update_chip)
        sl.addLayout(foot)

        # -- colonne liste : recherche, actions, messages
        self.model = MessageModel()
        self.delegate = MessageDelegate(self.t, T.row_height(self.config.get("density") or "comfortable"))
        self.list = MessageList(self.delegate, lambda: (GS.settings(self.config), bool(self.config.get("swipe_invert"))))
        self.list.swiped.connect(self._swiped)
        self.list.clickedRow.connect(self._clicked_row)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._context_menu)
        self.list.setModel(self.model)
        self.list.setMouseTracking(True)
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.list.setItemDelegate(self.delegate)
        self.list.setUniformItemSizes(False)                       # la première ligne d'une période est plus haute (son titre) : sinon elle est écrasée
        self.list.setSelectionMode(QListView.ExtendedSelection)
        self.list.highlight_only = bool(self.config.get("arrows_highlight", True))
        self.list.selectionModel().currentChanged.connect(self._row_changed)
        self.list.selectionModel().selectionChanged.connect(lambda *_: self._selection_changed())
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.addAction(UI.icon("search", self.t["dim"], size=16), QLineEdit.LeadingPosition)
        self.search.setPlaceholderText(tr("Rechercher  (« ? … » : recherche IA)"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self.reload())
        self.search.returnPressed.connect(lambda: self.ai_search(self.search.text()) if AW.is_ai_query(self.search.text()) else None)
        self.title = QLabel()
        self.title.setObjectName("subject")
        self.count_lbl = QLabel()
        self.count_lbl.setObjectName("dim")
        self.empty = QLabel(tr("Aucun message"))
        self.empty.setObjectName("dim")
        self.empty.setAlignment(Qt.AlignCenter)
        listcol = QFrame()
        listcol.setObjectName("listcol")
        ll = QVBoxLayout(listcol)
        ll.setContentsMargins(0, 12, 0, 0)
        ll.setSpacing(6)
        self.hero = Hero(lambda: self.t, options=lambda: (self.config.get("hero_decor") is not False, self.config.get("hero_motion") is not False))
        self.hero.hide()
        ll.addWidget(self.hero)
        self.title_row = QWidget()
        top = QHBoxLayout(self.title_row)
        top.setContentsMargins(22, 4, 22, 0)
        top.addWidget(self.title)
        top.addStretch(1)
        top.addWidget(self.count_lbl)
        self.sort_btn = self._with_icon(QPushButton("⇅"), "sort", 16)
        self.sort_btn.setObjectName("flat")
        self.sort_btn.setCursor(Qt.PointingHandCursor)
        self.sort_btn.clicked.connect(self._sort_menu)
        self.sel_btn = self._with_icon(QPushButton("☑"), "checklist", 18)
        self.sel_btn.setObjectName("flat")
        self.sel_btn.setCheckable(True)
        self.sel_btn.setCursor(Qt.PointingHandCursor)
        self.sel_btn.setToolTip(tr("Mode sélection multiple") + "  (X)")
        self.sel_btn.toggled.connect(self.set_select_mode)
        ll.addWidget(self.title_row)
        self.bulk_lbl = QLabel()
        self.bulk_lbl.setObjectName("chip")
        self.bulk_lbl.setStyleSheet("padding: 5px 12px; border-radius: 12px; font-weight: 600;")
        self.bulk_lbl.setContentsMargins(0, 0, 0, 0)
        bb = QHBoxLayout()
        bb.setContentsMargins(20, 0, 20, 0)
        bb.addWidget(self.bulk_lbl)
        bb.addStretch(1)
        self.bulk_row = QWidget()
        self.bulk_row.setLayout(bb)
        self.bulk_row.hide()
        ll.addWidget(self.bulk_row)
        self.demo_banner = QFrame()
        dbl = QHBoxLayout(self.demo_banner)
        dbl.setContentsMargins(20, 2, 16, 2)
        dl = QLabel(tr("Mode démonstration"))
        dl.setObjectName("dim")
        dbl.addWidget(dl, 1)
        db = QPushButton(tr("Ajouter mon compte"))
        db.setObjectName("chip")
        db.clicked.connect(lambda: self.show_settings(add=True))
        dbl.addWidget(db)
        ll.addWidget(self.demo_banner)
        self.demo_banner.setVisible(not self.config["accounts"])
        sb = QHBoxLayout()
        sb.setContentsMargins(16, 4, 16, 2)
        sb.setSpacing(4)
        sb.addWidget(self.search)
        sb.addWidget(self.sort_btn)
        sb.addWidget(self.sel_btn)
        self.refresh_btn = QPushButton("⟳")                       # relevé manuel du courrier (le serveur prévient déjà seul des nouveaux messages)
        self.refresh_btn.setObjectName("flat")
        self.refresh_btn.setIcon(UI.icon("refresh", self.t["dim"], self.t["accent"], 20))
        self.refresh_btn.setIconSize(UI.icon_size(20))
        if not self.refresh_btn.icon().isNull():
            self.refresh_btn.setText("")
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.setToolTip(tr("Relever le courrier maintenant") + "  (Ctrl+R)")
        self.refresh_btn.clicked.connect(lambda: self.sync())
        sb.addWidget(self.refresh_btn)
        ll.addLayout(sb)
        self.srv_btn = QPushButton(tr("Chercher aussi sur le serveur"))
        self.srv_btn.setObjectName("chip")
        self.srv_btn.setCursor(Qt.PointingHandCursor)
        self.srv_btn.clicked.connect(self.search_server_now)
        self.srv_btn.hide()
        srow = QHBoxLayout()
        srow.setContentsMargins(16, 0, 16, 2)
        srow.addWidget(self.srv_btn)
        srow.addStretch(1)
        ll.addLayout(srow)
        self.actions_row = QHBoxLayout()
        self.actions_row.setContentsMargins(14, 0, 14, 4)
        self.actions_row.setSpacing(0)
        self.actions_bar = QWidget()
        self.actions_bar.setLayout(self.actions_row)
        ll.addWidget(self.actions_bar)
        self._ll = ll
        self._actions_index = ll.count() - 1
        self.cat_bar = QWidget()
        cb = QHBoxLayout(self.cat_bar)
        cb.setContentsMargins(16, 0, 16, 2)
        cb.setSpacing(4)
        self.cat_buttons = {}
        for key, label in OW.category_choices():
            b = QPushButton(label)
            b.setObjectName("flat")
            b.setCheckable(True)
            b.setChecked(key is None)
            b.clicked.connect(lambda _c=False, k=key: self.set_category(k))
            cb.addWidget(b)
            self.cat_buttons[key] = b
        cb.addStretch(1)
        ll.addWidget(self.cat_bar)
        self.back_bar = QWidget()
        bb = QHBoxLayout(self.back_bar)
        bb.setContentsMargins(16, 0, 16, 2)
        self.back_btn = QPushButton("←  " + tr("Boîte de réception"))
        self.back_btn.setObjectName("flat")
        self.back_btn.clicked.connect(lambda: self.set_category(None))
        bb.addWidget(self.back_btn)
        bb.addStretch(1)
        ll.addWidget(self.back_bar)
        self.back_bar.hide()
        ll.addWidget(self.build_digest_card())
        self.group_rows = GroupRows(lambda: self.t)
        self.group_rows.opened.connect(self.set_category)
        ll.addWidget(self.group_rows)
        self.snooze_pill = QPushButton()
        self.snooze_pill.setObjectName("flat")
        self.snooze_pill.setCursor(Qt.PointingHandCursor)
        self.snooze_pill.clicked.connect(lambda: self.select_view("snoozed"))
        self.snooze_pill.hide()
        ll.addWidget(self.list, 1)
        self.older_btn = QPushButton("↓  " + tr("Charger les messages plus anciens"))
        self.older_btn.setObjectName("chip")
        self.older_btn.setCursor(Qt.PointingHandCursor)
        self.older_btn.clicked.connect(self.load_older)
        self.older_btn.hide()
        self._list_limit, self._older_done, self._older_busy = 400, set(), False
        orow = QHBoxLayout()
        orow.setContentsMargins(16, 4, 16, 8)
        orow.addStretch(1)
        orow.addWidget(self.older_btn)
        orow.addStretch(1)
        ll.addLayout(orow)
        ll.addWidget(self.snooze_pill, 0, Qt.AlignLeft)
        ll.addWidget(self.empty, 1)

        # -- lecteur : en-tête (avatar, objet, expéditeur, actions de réponse) puis corps
        self.avatar = AvatarWidget(self.t)
        self.avatar.hide()
        self.head = QLabel()
        self.head.setTextFormat(Qt.RichText)
        self.head.setWordWrap(True)
        self.head.setTextInteractionFlags(Qt.TextSelectableByMouse)
        rb = QHBoxLayout()
        rb.setSpacing(2)
        self.reply_buttons = [self._tool("↩", tr("Répondre"), "R", lambda: self.reply(), self_layout=rb, label=True),
                              self._tool("↩↩", tr("Répondre à tous"), "A", lambda: self.reply(True), self_layout=rb),
                              self._tool("→", tr("Transférer"), "F", lambda: self.forward(), self_layout=rb)]
        self.reply_buttons[0].setObjectName("replybtn")            # l'action principale se voit ; les deux autres restent discrètes
        self._iconed = [(b, n, s, "ink" if b is self.reply_buttons[0] else c) for b, n, s, c in self._iconed]
        headrow = QHBoxLayout()
        headrow.setContentsMargins(24, 16, 18, 12)
        headrow.setSpacing(14)
        self.reader_back = self._with_icon(QPushButton("←"), "back", 18)
        self.reader_back.setObjectName("flat")
        self.reader_back.setCursor(Qt.PointingHandCursor)
        self.reader_back.setToolTip(tr("Retour à la liste / annuler") + "  (Échap)")
        self.reader_back.clicked.connect(self._back_to_list)
        headrow.addWidget(self.reader_back, 0, Qt.AlignTop)
        headrow.addWidget(self.avatar, 0, Qt.AlignTop)
        headrow.addWidget(self.head, 1)
        rbox = QVBoxLayout()                                 # aligné en haut, à hauteur de l'objet
        rbox.addLayout(rb)
        rbox.addStretch(1)
        headrow.addLayout(rbox)
        self.info_btn = self._with_icon(QPushButton("ⓘ"), "info", 18)                       # affiche / masque la colonne d'informations
        self.info_btn.setObjectName("flat")
        self.info_btn.setCheckable(True)
        self.info_btn.setChecked(bool(self.config.get("info_column", True)))
        self.info_btn.setToolTip(tr("Informations sur le message"))
        self.info_btn.toggled.connect(self._toggle_info)
        headrow.addWidget(self.info_btn, 0, Qt.AlignTop)
        readerhead = QFrame()
        readerhead.setObjectName("readerhead")
        readerhead.setLayout(headrow)
        self.images_btn = QPushButton(tr("Charger les images distantes"))
        self.images_btn.setObjectName("chip")
        self.images_menu = QMenu(self.images_btn)
        self.images_btn.setMenu(self.images_menu)             # un clic ouvre le choix : cette fois / toujours pour l'expéditeur / pour le domaine
        self.images_btn.hide()
        self.reader = _make_reader(self._open_link, lambda why: QTimer.singleShot(0, lambda: self._degrade_reader(why)))
        right = QFrame()
        right.setObjectName("readerwrap")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 6, 6, 6)                    # marge intérieure : les coins du lecteur web restent dans l'arrondi
        rl.setSpacing(0)
        self._rl = rl
        rl.addWidget(readerhead)
        self.info = IC.InfoColumn()                          # colonne de droite : informations, alertes, images, pièces jointes, résumé / traduction (défile)
        self._accessible_names()
        self.info.add(self.images_btn)

        def bar(frame, label, *buttons):
            """Carte d'alerte étroite : le texte en haut, les boutons dessous (elle vit dans la colonne de droite)."""
            lay = QVBoxLayout(frame)
            lay.setContentsMargins(12, 8, 12, 8)
            lay.setSpacing(6)
            lay.addWidget(label)
            for b in buttons:                                # boutons l'un sous l'autre : jamais plus larges que la colonne
                lay.addWidget(b)
        self.suspect_bar = QFrame()                          # « Ce message semble suspect : le mettre en spam ? »
        self.suspect_bar.setObjectName("suspectbar")
        self.suspect_bar.setStyleSheet("#suspectbar { background: rgba(220,38,38,0.10); border: 1px solid rgba(220,38,38,0.45); border-radius: 10px; }"
                                       "#suspectbar QLabel { color: #dc2626; font-weight: 600; }")
        self.suspect_label = QLabel()
        self.suspect_label.setWordWrap(True)
        self.suspect_spam = QPushButton(tr("Mettre en spam"))
        self.suspect_spam.setObjectName("primary")
        self.suspect_ok = QPushButton(tr("Je lui fais confiance"))
        self.suspect_ok.setObjectName("flat")
        self.suspect_spam.clicked.connect(self._suspect_to_spam)
        self.suspect_ok.clicked.connect(self._suspect_trust)
        bar(self.suspect_bar, self.suspect_label, self.suspect_spam, self.suspect_ok)
        self.suspect_bar.hide()
        self.receipt_bar = QFrame()                          # « X demande un accusé de lecture : l'envoyer ? »
        self.receipt_bar.setObjectName("receiptbar")
        self.receipt_bar.setStyleSheet("#receiptbar { background: rgba(59,130,246,0.10); border: 1px solid rgba(59,130,246,0.45); border-radius: 10px; }")
        self.receipt_label = QLabel()
        self.receipt_label.setWordWrap(True)
        self.receipt_yes = QPushButton(tr("Envoyer l'accusé"))
        self.receipt_yes.setObjectName("primary")
        self.receipt_no = QPushButton(tr("Pas d'accusé"))
        self.receipt_no.setObjectName("flat")
        self.receipt_yes.clicked.connect(lambda: self._receipt_answer(True))
        self.receipt_no.clicked.connect(lambda: self._receipt_answer(False))
        bar(self.receipt_bar, self.receipt_label, self.receipt_yes, self.receipt_no)
        self.receipt_bar.hide()
        self.translate_bar = QFrame()                        # « Ce message est écrit en … : le traduire ? »
        self.translate_bar.setObjectName("translatebar")
        self.translate_bar.setStyleSheet("#translatebar { background: rgba(124,58,237,0.10); border: 1px solid rgba(124,58,237,0.45); border-radius: 10px; }")
        self.translate_label = QLabel()
        self.translate_label.setWordWrap(True)
        self.translate_yes = QPushButton("")
        self.translate_yes.setObjectName("primary")
        self.translate_no = QPushButton(tr("Pas maintenant"))
        self.translate_no.setObjectName("flat")
        self.translate_yes.clicked.connect(self._translate_now)
        self.translate_no.clicked.connect(self.translate_bar.hide)
        bar(self.translate_bar, self.translate_label, self.translate_yes, self.translate_no)
        self.translate_bar.hide()
        for w in (self.suspect_bar, self.receipt_bar, self.translate_bar):
            self.info.add(w)
        self.extras = MessageExtras()
        self._wire_extras()
        self.extras.layout().setContentsMargins(4, 4, 4, 4)
        self.info.add(self.extras)
        self.ai_card = ReaderCard()
        self.ai_card.action.connect(self._on_ai_action)
        self.info.add(self.ai_card)
        self.ai_card.revealed.connect(lambda: getattr(self, "shown", None) is not None and self.info.show())      # un résumé ou une traduction demandés ouvrent la colonne
        self.quick = QuickReply()
        self.quick.send.connect(self.quick_reply)
        self.quick.expand_full.connect(self.quick_expand_full)
        self.quick.ai.connect(lambda: self._on_ai_action("reply_ai", ""))
        self.quick.expand.connect(lambda t: self._on_ai_action("quick_expand", t))
        self.quick.hide()
        reader_col = QWidget()
        rcl = QVBoxLayout(reader_col)
        rcl.setContentsMargins(0, 0, 0, 0)
        rcl.setSpacing(0)
        self._rcl = rcl
        rcl.addWidget(self.reader, 1)
        rcl.addWidget(self.quick)
        self.info.hide()
        self.body_split = IC.BodySplit(reader_col, self.info)
        rl.addWidget(self.body_split, 1)
        self._ai_token = 0

        self.listcol, self.right = listcol, right
        split = self.split = QSplitter()
        split.setHandleWidth(12)
        split.addWidget(listcol)
        split.addWidget(right)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        split.setSizes([430, 680])
        split.setChildrenCollapsible(False)
        root = QFrame()
        root.setObjectName("root")
        rh = QHBoxLayout(root)
        rh.setContentsMargins(12, 12, 12, 12)                # cartes flottantes aux angles arrondis, séparées par de l'air
        rh.setSpacing(12)
        rh.addWidget(side)
        rh.addWidget(split, 1)
        self.assistant = AssistantPanel()
        self.assistant.hide()
        self.assistant.asked.connect(self.assistant_ask)
        self.assistant.closed.connect(lambda: self.toggle_assistant(False))
        rh.addWidget(self.assistant)
        self.update_banner = UpdateBanner()
        self.update_banner.action.connect(self._update_action)
        outer = QWidget()
        ov = QVBoxLayout(outer)
        ov.setContentsMargins(0, 0, 0, 0)
        ov.setSpacing(0)
        ov.addWidget(self.update_banner)
        ov.addWidget(root, 1)
        self.setCentralWidget(outer)
        outer.setObjectName("root")
        self.update_views = []
        self.updates = UpdateState(self.config)
        self._render_updates()

        # -- actions sur les messages (boutons de la colonne liste + raccourcis)
        self._tool("🗄", tr("Archiver"), "E", lambda: self.move_selected("archive"), self_layout=self.actions_row)
        self._tool("🗑", tr("Supprimer"), "Delete", lambda: self.move_selected("trash"), self_layout=self.actions_row)
        self._tool("⚠", tr("Signaler comme spam"), "!", lambda: self.move_selected("spam"), self_layout=self.actions_row)
        self.notspam_btn = self._tool("✔", tr("Ce n'est pas du spam (retour en boîte de réception)"), None, self.not_spam_selected,
                                      self_layout=self.actions_row)
        self.notspam_btn.hide()
        self.block_btn = self._tool("⛔", tr("Bloquer l'expéditeur"), None, self._block_menu, self_layout=self.actions_row)
        self.actions_row.addSpacing(10)
        self._tool("☆", tr("Favori"), "S", lambda: self.toggle_flag("starred"), self_layout=self.actions_row)
        self._tool("📌", tr("Épingler"), "P", lambda: self.toggle_flag("pinned"), self_layout=self.actions_row)
        self._tool("✉", tr("Marquer comme non lu"), "U", lambda: self.toggle_flag("unread"), self_layout=self.actions_row)
        self.move_btn = self._tool("📁", tr("Déplacer vers…"), "V", self._move_menu, self_layout=self.actions_row)
        self.more_btn = self._tool("⋯", tr("Plus d'actions"), None, self._more_menu, self_layout=self.actions_row)
        self.actions_row.addStretch(1)
        self.ai_btn = self._tool("✨", tr("Assistant IA (Ctrl+J)"), "Ctrl+J", self.toggle_assistant, self_layout=self.actions_row)
        self._act(None, tr("Nouveau message"), "C", lambda: self.compose())
        self._act(None, tr("Paramètres"), "Ctrl+,", lambda: self.show_settings())
        self._act(None, tr("Rechercher"), "/", lambda: self.search.setFocus())
        self._act(None, tr("Aide"), "F1", self.show_help)
        self._act(None, tr("Plein écran (F11)"), "F11", self.toggle_fullscreen)
        self._act(None, "", "H", self.snooze_tomorrow)
        self._act(None, "", "J", lambda: self._step(1))
        self._act(None, "", "K", lambda: self._step(-1))

        self.bridge = _Bridge()
        threading.Thread(target=self.config.preload_passwords, daemon=True).start()      # trousseau lu une fois, hors du fil de l'interface
        self.bridge.done.connect(self._task_done)
        self.update_progress = self.bridge.progress
        self.bridge.progress.connect(self._stage)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)
        self.timer.start(60_000)
        self.folder_timer = QTimer(self)
        self.folder_timer.timeout.connect(self._folders_live)
        QTimer.singleShot(4000, self._folders_live)                       # premier passage peu après le démarrage : tous les dossiers sont lus en fond
        self.folder_timer.start(20_000)                                   # dossiers de rangement : tri fait ailleurs repris en ~20 s
        self.outbox_timer = QTimer(self)
        self.outbox_timer.timeout.connect(self.process_outbox)
        self.outbox_timer.start(2000)
        self.apply_theme()
        if not self.config.get("layout_spark"):                          # une seule fois : lecture au clic (liste pleine largeur), comme Spark ; modifiable dans Paramètres → Gestes & disposition
            self.config["layout"], self.config["layout_spark"] = "list", True
            self.config.save()
        self.set_layout(self.config.get("layout") or "list")
        self._act(None, "", "Escape", self._back_to_list)
        self._act(None, "", "Ctrl+R", lambda: self.sync())
        self._act(None, "", "Ctrl+P", lambda: self.print_message())
        self._act(None, "", "Ctrl+K", self.show_palette)
        self._act(None, "", "X", lambda: self.sel_btn.toggle())
        self._act(None, "", "Ctrl+A", self.select_all)
        self._act(None, "", "\\", self.cycle_layout)
        self._act(None, "", "T", self.show_today)
        self._act(None, "", "Ctrl++", lambda: self.zoom_reader(OW.ZOOM_STEP))
        self._act(None, "", "Ctrl+=", lambda: self.zoom_reader(OW.ZOOM_STEP))
        self._act(None, "", "Ctrl+-", lambda: self.zoom_reader(-OW.ZOOM_STEP))
        self._act(None, "", "Ctrl+0", lambda: self.zoom_reader(0))
        self._act(None, "", "Ctrl+B", self.toggle_rail)
        self.bridge.peer.connect(self._on_peer)
        self.bridge.p2p.connect(self._p2p_run)
        self.bridge.mailev.connect(self._p2p_mail_refresh)
        self._push_pending = False
        self._from_peer = set()
        self._push_accounts = set()
        self._push_timer = QTimer(self)
        self._push_timer.setSingleShot(True)
        self._push_timer.timeout.connect(self._push_run)
        self.bridge.newmail.connect(self._on_push)
        self._partial_timer = QTimer(self)
        self._partial_timer.setSingleShot(True)
        self._partial_timer.timeout.connect(self._show_partial)
        self.bridge.partial.connect(lambda: self._partial_timer.start(250))
        self._setup_tray()
        self.live_timer = QTimer(self)
        self.live_timer.timeout.connect(self._live_poll)
        self.live_timer.start(6000)                                         # veille légère (STATUS) en complément d'IDLE : un changement fait ailleurs est vu en quelques secondes
        self._tune_polls()
        self.engine.on_progress = self.bridge.partial.emit                     # appelé depuis les fils de relevé
        if self.config.get("push") is not False:
            self.engine.start_push(self.bridge.newmail.emit)             # réception instantanée : plus d'attente du relevé périodique
        self.reload()
        self.set_rail(self.rail)
        self.apply_zoom()
        self.init_sync()
        self.open_today_at_start()
        QTimer.singleShot(300, lambda: self.sync(quiet=True))
        QTimer.singleShot(8000, lambda: self.check_updates(startup=True))               # 8 s après CHAQUE démarrage…
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(lambda: self.check_updates())                 # …puis toutes les heures (règle « due » : 55 min)
        self.update_timer.start(3600 * 1000)
        QTimer.singleShot(600, self._refresh_folders)

    def _tool(self, glyph, text, shortcut, fn, self_layout=None, label=False):
        """Bouton plat (glyphe + info-bulle) lié à une action à raccourci clavier ; ajouté à la rangée donnée."""
        a = self._act(None, text, shortcut, fn)
        b = QPushButton(("%s  %s" % (glyph, text)) if label else glyph)
        b.setObjectName("flat")
        b.setCursor(Qt.PointingHandCursor)
        if glyph in GLYPHS:
            self._with_icon(b, GLYPHS[glyph], 18, keep=("  " + text) if label else "")
        b._tip_text = text
        self.__dict__.setdefault("_tool_buttons", []).append(b)
        b.setToolTip(self._tip(text, a))
        b.clicked.connect(lambda _c=False: a.trigger())
        if self_layout is not None:
            self_layout.addWidget(b)
        b.action = a
        return b

    @staticmethod
    def system_dark() -> bool:
        """Le bureau est-il en sombre ? (Lu une fois au départ : ensuite la palette de l'application est la nôtre.)"""
        app = QApplication.instance()
        if app is None:
            return False
        scheme = getattr(app.styleHints(), "colorScheme", lambda: None)()
        if scheme in (Qt.ColorScheme.Dark, Qt.ColorScheme.Light):
            return scheme == Qt.ColorScheme.Dark
        if app.property("mm_dark") is None:
            app.setProperty("mm_dark", app.palette().window().color().lightness() < 128)
        return bool(app.property("mm_dark"))

    def _with_icon(self, button, name, size=18, color="dim", keep=None):
        """Remplace le symbole d'un bouton par une icône vectorielle aux couleurs du thème (sans QtSvg, le symbole reste). keep : texte à garder."""
        ic = UI.icon(name, self.t[color], self.t["accent"] if color == "dim" else self.t[color], size)
        if not ic.isNull():
            button.setIcon(ic)
            button.setIconSize(UI.icon_size(size))
            if keep is not None or len(button.text()) <= 1:
                button.setText(keep or "")
            self._iconed.append((button, name, size, color))
        return button

    def apply_theme(self):
        """Applique le style (Aurora, Papier ou Terminal ; clair ou sombre ; accent) à toute l'application Qt."""
        self.t = T.resolve(self.config, self.system_dark())
        if hasattr(self, "refresh_btn"):
            self.refresh_btn.setIcon(UI.icon("refresh", self.t["dim"], self.t["accent"], 20))
        for b, name, size, color in getattr(self, "_iconed", ()):
            b.setIcon(UI.icon(name, self.t[color], self.t["accent"] if color == "dim" else self.t[color], size))
        if self.search.actions():
            self.search.actions()[0].setIcon(UI.icon("search", self.t["dim"], size=16))
        self.group_rows.retint()
        app = QApplication.instance()
        if app is not None:
            app.setPalette(TL.app_palette(self.t))
            app.setStyleSheet(T.build_qss(self.t))
        self.list.itemDelegate().h = T.row_height(self.config.get("density") or "comfortable")
        for view in (self.list, self.folders):
            view.itemDelegate().t = self.t
            view.viewport().update()
        self.list.doItemsLayout()
        self.avatar.t = self.t
        self.avatar.update()


    # ------------------------------------------------------------ affichage
    def is_dark(self):
        return bool(self.t["dark"])

    def reload(self):
        keep = self.current
        raw = self.search.text()
        q = ("" if AW.is_ai_query(raw) else raw) or SS.query_of(self.config, self.view_key)       # « ? … » : recherche IA, lancée par Entrée
        view = self.view_key if not self.view_key.startswith(SS.PREFIX) else "inbox"
        threads = vm.grouped(self.config, self.view_key, q)
        self._group_info = None
        if view == "inbox" and self.view_key == "inbox" and not q.strip():
            msgs, gcounts, gr = vm.inbox_groups(self.cache, self.config, self.account, self.category, threads, limit=self._list_limit, accounts=self.engine.accounts())
            self._group_info = (gcounts, gr)
        else:
            msgs = vm.list_view(self.cache, view, self.account, q, limit=self._list_limit, threads=threads)
        if self.view_key == "unread" and self._kept:
            have = {m.id for m in msgs}
            for mid in self._kept - have:                   # « Non lus » : le message ouvert reste affiché jusqu'à ce qu'on passe à un autre
                m = self.cache.get_light(mid)
                if m is not None:
                    msgs.append(m)
            msgs.sort(key=lambda m: m.date, reverse=True)
        by_priority = self._sort() == "priority" and self.view_key == "inbox"
        meta = self.cache.ai_meta([m.id for m in msgs]) if msgs else None
        mine = self.cache.priority_map(msgs) if msgs else {}
        levels = {m.id: PR.effective(mine.get(m.id), getattr(m, "importance", 0)) for m in msgs}
        if by_priority:
            msgs.sort(key=lambda m: (-PR.sort_score(levels[m.id], int(((meta or {}).get(m.id) or {}).get("priority") or 0)), -(m.date or 0)))   # votre priorité, l'IA départage, puis les plus récents
        self.sort_btn.setText((tr("Par priorité") if by_priority else tr("Par date")))
        reads = RC.read_ids(self.cache, [m.id for m in msgs if m.folder == "sent"]) if msgs else {}
        lead = bool(self._group_info and self.category is None and getattr(self._group_info[1], "digest", None))
        self._reloading = True                                               # la remise à zéro du modèle vide la sélection : ce n'est pas un « message fermé »
        try:
            self.model.set_messages(msgs, meta, reads, lead=lead and not by_priority, sections=not by_priority, levels=levels)
        finally:
            self._reloading = False
        self.older_btn.setVisible(not q.strip() and bool(vm.older_folder(self.view_key)) and (self.view_key, self.account) not in self._older_done
                                  and not any(a.get("demo") for a in self.engine.accounts()))
        self.srv_btn.setVisible(bool(q.strip()) and not AW.is_ai_query(raw) and not any(a.get("demo") for a in self.engine.accounts()))
        self.update_digest_visibility()
        self.update_category_bar()
        self.title.setText((G_label(self.category) if self.category and self.view_key == "inbox" and self.category != "all" else self._view_title()) + self._scope_suffix())
        self.count_lbl.setText("%d" % len(msgs) if msgs else "")
        self.delegate.quick = () if self.view_key in ("trash", "spam", "drafts") else QUICK
        self._refresh_hero(bool(q.strip()))
        self.empty.setVisible(not msgs)
        self.list.setVisible(bool(msgs))
        if keep:
            r = self.model.row_of(keep)
            if r >= 0:
                self.list.blockSignals(True)
                self.list.selectionModel().blockSignals(True)
                self.list.setCurrentIndex(self.model.index(r))
                self.list.selectionModel().blockSignals(False)
                self.list.blockSignals(False)
        self._update_counts()

    def _caption(self, text):
        it = QListWidgetItem(text)
        it.setData(KindRole, "caption")
        it.setData(LabelRole, text)
        it.setFlags(Qt.NoItemFlags)
        self.folders.addItem(it)

    def _build_sidebar(self, keep_key=None):
        """Vues intelligentes, dossiers de base, puis vos dossiers de rangement (avec leur hiérarchie)."""
        self.folders.blockSignals(True)
        self.folders.clear()
        smart, base = vm.VIEWS[:6], vm.VIEWS[6:]
        accounts = [a for a in self.engine.accounts() if not a.get("demo")]
        collapsed = set(self.config.get("collapsed_folders") or [])
        for group in (smart, base):
            for key, label in group:
                it = QListWidgetItem(label)
                it.setData(KeyRole, key)
                it.setData(LabelRole, label)
                it.setData(CountRole, 0)
                it.setData(KindRole, "view")
                it.setData(KindRole + 1, 0)
                self.folders.addItem(it)
                if key in ("inbox", "sent") and len(accounts) > 1:            # comme Spark : chaque boîte mail sous la vue unifiée
                    tkey = "view:" + key
                    it.setData(ToggleRole, tkey)
                    it.setData(FoldedRole, tkey in collapsed)
                    if tkey in collapsed:
                        continue
                    for a in accounts:
                        sub = QListWidgetItem(a.get("email") or a.get("name") or a["id"])
                        sub.setData(KeyRole, key)
                        sub.setData(LabelRole, a.get("email") or a.get("name") or a["id"])
                        sub.setData(CountRole, 0)
                        sub.setData(KindRole, "acctview")
                        sub.setData(DepthRole, 1)
                        sub.setData(AccountRole, a["id"])
                        sub.setToolTip(a.get("name") or "")
                        self.folders.addItem(sub)
        saved = SS.rows(self.config)
        if saved:
            self._caption(tr("Recherches"))
            for key, name in saved:
                it = QListWidgetItem(name)
                it.setData(KeyRole, key)
                it.setData(LabelRole, name)
                it.setData(CountRole, 0)
                it.setData(KindRole, "folder")
                it.setData(DepthRole, 0)
                self.folders.addItem(it)
        rows = NT.build(self.engine, self.config.get("collapsed_folders") or [])
        if rows:
            self._caption(tr("Dossiers"))
        for r in rows:
            it = QListWidgetItem(r["label"])
            it.setData(LabelRole, r["label"])
            it.setData(CountRole, 0)
            it.setData(KindRole, r["kind"])
            it.setData(DepthRole, r["depth"])
            it.setData(ToggleRole, r["toggle"])
            it.setData(FoldedRole, r["collapsed"])
            it.setData(AccountRole, r["aid"])
            it.setData(NameRole, r["name"])
            if r["kind"] == "folder" and r["selectable"]:
                it.setData(KeyRole, r["key"])
            else:
                it.setFlags(Qt.ItemIsEnabled)                           # section d'un compte ou dossier de regroupement : ne se sélectionne pas
            self.folders.addItem(it)
        self.select_view(keep_key or getattr(self, "view_key", "inbox"), quiet=True)
        self.folders.blockSignals(False)

    def _refresh_hero(self, searching=False):
        """Bandeau d'accueil : boîte de réception affichée en grand seulement ; ailleurs, le simple titre de la vue."""
        show = (self.view_key in ("inbox", "unread") and not searching and self.category is None and self.config.get("layout") == "list" and self.config.get("hero") is not False)
        if show:
            day = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
            self.hero.set_state(self._view_title() + self._scope_suffix(), self.cache.counts(self.account)["unread"], self.cache.received_since(day, self.account))
        self.hero.setVisible(show)
        self.title_row.setVisible(not show)

    def select_view(self, key, quiet=False):
        rows = [i for i in range(self.folders.count()) if self.folders.item(i).data(KeyRole) == key]
        # plusieurs lignes pour une même vue (unifiée + une par boîte) : celle de la boîte affichée
        row = next((i for i in rows if self._scope_of(self.folders.item(i)) == getattr(self, "account", "all")), rows[0] if rows else 0)
        if quiet:
            self.folders.blockSignals(True)
        self.folders.setCurrentRow(row)
        if quiet:
            self.folders.blockSignals(False)

    def _scope_suffix(self):
        if self.account == "all":
            return ""
        acc = next((a for a in self.engine.accounts() if a["id"] == self.account), None)
        return "  ·  " + (acc.get("name") or acc["email"]) if acc else ""

    def _view_title(self):
        for i in range(self.folders.count()):
            it = self.folders.item(i)
            if it.data(KeyRole) == self.view_key:
                return it.data(LabelRole)
        return ""

    def _toggle_folder(self, key):
        """Plie / déplie un dossier ou une boîte (chevron) ; l'état est mémorisé comme dans la version GTK."""
        NT.toggle(self.config, key)
        if key.startswith("view:") and self.account != "all":    # boîtes repliées sous la vue : on revient à la vue unifiée
            self.account, self.current, self._kept = "all", None, set()
            self._build_sidebar(self.view_key)
            self.reload()
            self._show(None)
        elif key.startswith("acc:"):                            # un clic sur une boîte : elle se déplie ET ses messages s'affichent
            self.account, self.view_key, self.current, self._kept = key[4:], "inbox", None, set()
            self._build_sidebar("inbox")
            self.reload()
            self._show(None)
        else:
            self._build_sidebar(self.view_key)
        self._update_counts()

    def _update_counts(self):
        c = vm.counts(self.cache, self.account)
        unread, per = self.engine.folder_unread, {}
        for i in range(self.folders.count()):
            it = self.folders.item(i)
            kind, key = it.data(KindRole), it.data(KeyRole)
            if kind == "folder":
                it.setData(CountRole, int(unread.get((it.data(AccountRole), it.data(NameRole)), 0) or 0))
            elif kind == "account":
                aid = it.data(AccountRole)
                it.setData(CountRole, sum(int(v or 0) for (a, n), v in unread.items() if a == aid and n not in vm.SPECIAL))
            elif kind == "acctview":                                  # non lus de la boîte de réception de cette boîte mail
                aid = it.data(AccountRole)
                if aid not in per:
                    per[aid] = vm.counts(self.cache, aid)
                it.setData(CountRole, per[aid].get(key, 0) if key == "inbox" else 0)
            elif key is not None:
                it.setData(CountRole, c.get(key, 0))
        n = c.get("snoozed", 0)
        self.snooze_pill.setText("⏰  " + (tr("%d e-mail est mis de côté") if n == 1 else tr("%d e-mails sont mis de côté")) % n)
        self.snooze_pill.setVisible(bool(n) and self.view_key != "snoozed")
        self.folders.viewport().update()
        self.notspam_btn.setVisible(self.view_key == "spam")
        self._show_unread_total(c.get("inbox", 0))

    def _accessible_names(self):
        """Noms et descriptions pour les lecteurs d'écran (VoiceOver, Orca) : les zones principales et les boutons qui n'ont qu'une icône."""
        for w, name in ((self.folders, tr("Dossiers")), (self.list, tr("Liste des messages")), (self.search, tr("Rechercher")),
                        (self.reader, tr("Message")), (self.info, tr("Informations sur le message"))):
            w.setAccessibleName(name)
        for b in self.findChildren(QPushButton):
            if not b.accessibleName():
                tip = (b.toolTip() or b.text() or "").split("  (")[0].strip()
                if tip:
                    b.setAccessibleName(tip)
        self.list.setAccessibleDescription(tr("Glissez à droite ou à gauche, ou utilisez les raccourcis clavier, pour traiter un message."))

    def _show_unread_total(self, unread):
        """Compteur de non lus dans le titre de la fenêtre et l'infobulle de l'icône de notification."""
        try:
            self.setWindowTitle(NR.title_with_count("%s %s (Qt)" % (APP_NAME, __version__), int(unread or 0)))
            if getattr(self, "tray", None) is not None:
                self.tray.setToolTip(NR.title_with_count("MintMail", int(unread or 0)))
            UB.apply(self, int(unread or 0))
        except (RuntimeError, TypeError, ValueError):
            pass

    def _scope_of(self, it):
        """Boîte affichée pour une ligne de la barre latérale : « all » (boîte unifiée) pour les vues, la boîte du dossier pour un dossier de rangement."""
        return it.data(AccountRole) if it.data(KindRole) in ("folder", "acctview") and it.data(AccountRole) else "all"

    def _nav_clicked(self, it):
        if it is None or it.data(KeyRole) is None:
            return
        if self._scope_of(it) == self.account and (getattr(self, "shown", None) is None or self.config.get("layout") != "list"):
            return                                             # déjà traité par _view_changed ; en liste seule, recliquer le dossier ferme le message ouvert
        self.account, self.current, self._kept = self._scope_of(it), None, set()
        self.view_key = it.data(KeyRole)
        self.reload()
        self._show(None)

    def _view_changed(self, row):
        if row >= 0 and self.folders.item(row).data(KeyRole) is not None:
            it = self.folders.item(row)
            self.view_key = it.data(KeyRole)
            self._list_limit = 400
            self.account = self._scope_of(it)                  # vues = toutes les boîtes (unifiées) ; dossier d'une boîte : ses messages seulement
            self.current, self._kept = None, set()
            self.reload()
            self._show(None)

    def _clicked_row(self, idx):
        """Clic simple terminé : on ouvre le message (un clic droit ou un glissé ne l'ouvrent jamais)."""
        if not self.list.selectionModel().isRowSelected(idx.row(), QModelIndex()):
            return                                                      # clic avec Ctrl qui désélectionne
        if self.select_mode:
            return                                                      # mode sélection multiple : le clic coche / décoche, il n'ouvre jamais le message
        if self.list.currentIndex() != idx:
            self.list.setCurrentIndex(idx)                              # déclenche _row_changed
        else:
            self._row_changed(idx, None)

    def _row_changed(self, cur, _prev):
        if not cur.isValid() and getattr(self, "_reloading", False):
            return
        if cur.isValid() and self.select_mode:
            return                                                      # sélection multiple : rien ne s'ouvre, rien ne se recharge (la sélection en cours resterait sinon perdue)
        if cur.isValid() and self.list.keynav:
            return                                                      # flèches en mode « surbrillance » : on ne fait que déplacer la sélection ; Entrée ouvre
        if cur.isValid() and (self.list.mouse_down or getattr(self, "_ctx", False)):
            return                                                      # bouton enfoncé (clic droit, début de glissé) ou menu contextuel : pas d'ouverture ; le relâchement d'un clic simple ouvre
        mid = cur.data(IdRole) if cur.isValid() else None
        old = self.current
        self.current, self.load_images = mid, False
        if old and old != mid and old in self._kept:
            self._kept.discard(old)                          # on est passé à un autre message : l'ancien quitte « Non lus »
            QTimer.singleShot(0, self.reload)
        if mid and self.view_key == "unread":
            m = self.cache.get_light(mid)
            if m is not None and m.unread:
                self._kept.add(mid)
        if mid and self.view_key == "drafts":
            d = self.cache.get(mid)
            if d is not None and d.folder == "drafts":
                self.open_draft(d)
                return
        self._show(self.engine.open_message(mid) if mid else None)
        if mid:
            self._mark_thread_read(mid)
            self._update_counts()
            self._repaint_row(mid)
            self._background(self.engine.flush)

    # ------------------------------------------------------------ actions
    def _act(self, bar, text, shortcut, fn):
        """Action à raccourci : le raccourci du code est celui par défaut, remplacé par celui de Réglages → Raccourcis s'il existe."""
        a = QAction(text, self)
        a._default_shortcut = shortcut
        seq = SC.resolve(self.config, shortcut) if shortcut else ""
        if seq:
            a.setShortcut(QKeySequence(seq))
        a.triggered.connect(lambda _c=False: fn())
        self.addAction(a)
        self.__dict__.setdefault("_sc_actions", []).append(a)
        return a

    @staticmethod
    def _tip(text, action):
        seq = action.shortcut().toString(QKeySequence.NativeText)
        return "%s  (%s)" % (text, seq.replace("Delete", "Suppr")) if seq else text

    def reapply_shortcuts(self):
        """Applique tout de suite les raccourcis de Réglages → Raccourcis (fenêtre principale)."""
        for a in self.__dict__.get("_sc_actions", []):
            d = getattr(a, "_default_shortcut", None)
            if d:
                seq = SC.resolve(self.config, d)
                a.setShortcut(QKeySequence(seq) if seq else QKeySequence())
        for b in self.__dict__.get("_tool_buttons", []):
            b.setToolTip(self._tip(b._tip_text, b.action))

    def set_layout(self, layout):
        """Disposition : columns (liste | lecture), bottom (lecture en bas) ou list (liste seule, la lecture prend tout l'écran)."""
        layout = layout if layout in ("columns", "bottom", "list") else "columns"
        self.config["layout"] = layout
        self.config.save()
        self.split.setOrientation(Qt.Vertical if layout == "bottom" else Qt.Horizontal)
        self.listcol.show()
        self.right.setVisible(layout != "list")
        self.reader_back.setVisible(layout == "list")
        self._place_actions(False)
        if layout == "bottom":
            self.split.setSizes([320, 520])

    def _mark_thread_read(self, mid):
        """Ouvrir une conversation en marque tous les messages lus (même dossier), comme dans la version GTK."""
        row = self.model.row_of(mid)
        m = self.model.msgs[row] if row >= 0 else None
        if m is None or getattr(m, "thread_count", 1) <= 1 or m.folder == "drafts" or not self.config.get("threads", True):
            return
        rest = [x for x in vm.expand_threads(self.cache, [m]) if x.unread and x.id != mid]
        if rest:
            op_ids = self.engine.set_flag(rest, "unread", False)
            self._background(lambda: self.engine.run_ops(op_ids), "ops")

    def save_current_search(self):
        """Enregistre le texte de la barre de recherche sous un nom ; la recherche apparaît dans la section « Recherches »."""
        q = self.search.text().strip() or SS.query_of(self.config, self.view_key)
        if not q:
            self.status.setText(tr("Tapez d'abord une recherche, puis enregistrez-la"))
            return
        name, ok = QInputDialog.getText(self, tr("Enregistrer la recherche"), tr("Enregistrer la recherche"), text=q)
        key = SS.add(self.config, name, q) if ok else None
        if key:
            self.search.clear()
            self._build_sidebar(key)
            self._view_changed(next((i for i in range(self.folders.count()) if self.folders.item(i).data(KeyRole) == key), -1))

    def _nav_menu(self, pos):
        it = self.folders.itemAt(pos)
        if self.folder_menu(it, self.folders.viewport().mapToGlobal(pos)):           # dossier ou compte : nouveau, sous-dossier, renommer, supprimer…
            return
        key = it.data(KeyRole) if it is not None else None
        if not key or not str(key).startswith(SS.PREFIX):
            return
        menu = QMenu(self)
        menu.addAction(tr("Supprimer la recherche enregistrée : ") + (it.data(LabelRole) or ""), lambda: self._delete_saved(int(key[len(SS.PREFIX):])))
        menu.exec(self.folders.viewport().mapToGlobal(pos))

    def _delete_saved(self, i):
        SS.delete(self.config, i)
        self._build_sidebar("inbox")
        self._view_changed(next((n for n in range(self.folders.count()) if self.folders.item(n).data(KeyRole) == "inbox"), -1))

    def set_select_mode(self, on):
        """Mode sélection multiple : cases rondes sur chaque message, un clic coche / décoche ; barre « n sélectionnés » au-dessus de la liste."""
        self.select_mode = bool(on)
        self.delegate.select_mode = self.select_mode
        self.list.setSelectionMode(QListView.MultiSelection if on else QListView.ExtendedSelection)
        self.list.clearSelection()
        self.list.viewport().update()
        self._selection_changed()

    def select_all(self):
        if not self.sel_btn.isChecked():
            self.sel_btn.setChecked(True)
        self.list.selectAll()

    def mark_all_read(self):
        """Tout marquer comme lu dans la vue affichée (comme la version GTK)."""
        msgs = [m for m in self.model.msgs if m.unread]
        if msgs:
            op_ids = self.engine.set_flag(msgs, "unread", False)
            for m in msgs:
                m.unread = False
            self.reload()
            self._background(lambda: self.engine.run_ops(op_ids), "ops")

    def _selection_changed(self):
        n = len({i.row() for i in self.list.selectionModel().selectedRows()})
        self.bulk_lbl.setText(tr("%d sélectionné%s") % (n, "s" if n > 1 else ""))
        self.bulk_row.setVisible(n >= 1 and (getattr(self, "select_mode", False) or n > 1))
        if n > 1:
            self._show(None)
            self.reader.show_html("<html><body style='font-family:sans-serif;color:%s;text-align:center;padding-top:140px'><h2>%s</h2></body></html>"
                                  % (self.t["dim"], tr("%d messages sélectionnés") % n))
        self.list.viewport().update()

    def cycle_layout(self):
        order = ["columns", "bottom", "list"]
        cur = self.config.get("layout") or "columns"
        self.set_layout(order[(order.index(cur) + 1) % 3 if cur in order else 0])

    def _place_actions(self, reading):
        """Disposition « liste seule » (comme Spark) : pendant la lecture, la barre d'actions (archiver, supprimer, déplacer, ⋯…) passe en haut du message ;
        de retour à la liste, elle revient au-dessus de la liste."""
        bar, here = self.actions_bar, self._rl if reading else self._ll
        there = self._ll if reading else self._rl
        if here.indexOf(bar) >= 0:
            return
        there.removeWidget(bar)
        if reading:
            self._rl.insertWidget(0, bar)
        else:
            self._ll.insertWidget(min(getattr(self, "_actions_index", 4), self._ll.count()), bar)
        bar.show()

    def _toggle_info(self, on):
        self.config["info_column"] = bool(on)
        self.config.save()
        self._info_visible()

    def _info_visible(self):
        """Colonne d'informations : selon le bouton ⓘ, mais toujours visible quand une alerte (message suspect…) ou un résumé l'exige."""
        if getattr(self, "shown", None) is None:
            self.info.hide()
            return
        urgent = any(not w.isHidden() for w in (self.suspect_bar, self.receipt_bar, self.translate_bar, self.ai_card))
        self.info.setVisible(bool(self.config.get("info_column", True)) or urgent)

    def _back_to_list(self):
        if (self.config.get("layout") == "list") and self.listcol.isHidden():
            self.right.hide()
            self._place_actions(False)
            self.listcol.show()

    def _step(self, d):
        """Message suivant / précédent (J / K)."""
        n = self.model.rowCount()
        if not n:
            return
        r = self.model.row_of(self.current) if self.current else -1
        r = min(n - 1, max(0, r + d)) if r >= 0 else (0 if d > 0 else n - 1)
        self.list.setCurrentIndex(self.model.index(r))

    def selected_msgs(self):
        rows = sorted({i.row() for i in self.list.selectionModel().selectedRows()})
        if not rows and self.current:
            rows = [r for r in [self.model.row_of(self.current)] if r >= 0]
        return vm.expand_threads(self.cache, [self.model.msgs[r] for r in rows], bool(self.config.get("threads", True)))

    def _after_action(self, msgs, op_ids, tag, extra=None, fast=False):
        for m in msgs:
            self._kept.discard(m.id)
        self.current = None
        self.list.clearSelection()
        self.list.setCurrentIndex(QModelIndex())
        self._show(None)
        if fast:
            QTimer.singleShot(60, self.reload)                              # la liste est déjà à jour : la remise en ordre complète vient juste après
        else:
            self.reload()
        self._background(lambda: (extra() if extra else self.engine.run_ops(op_ids)), tag)

    def move_selected(self, dest):
        msgs = self.selected_msgs()
        if not msgs:
            return
        if dest == "trash" and all(m.folder == "trash" for m in msgs):
            ok = QMessageBox.question(self, APP_NAME, tr("Supprimer définitivement %d message(s) ?") % len(msgs)) == QMessageBox.Yes
            if ok:
                op_ids = self.engine.delete_forever(msgs)
                self._after_action(msgs, op_ids, "ops")
            return
        op_ids = self.engine.move(msgs, dest)
        self._after_action(msgs, op_ids, "move", lambda: self.engine.finish_move(msgs, dest, op_ids))

    def toggle_flag(self, field):
        msgs = self.selected_msgs()
        if not msgs:
            return
        value = not getattr(msgs[0], field)                  # l'état du premier message décide pour tous
        op_ids = self.engine.set_flag(msgs, field, value)
        if field == "unread" and value:
            self._kept.discard(msgs[0].id)
        for m in msgs:
            setattr(m, field, value)
        self.reload()
        self._background(lambda: self.engine.run_ops(op_ids), "ops")

    def not_spam_selected(self):
        msgs = self.selected_msgs()
        if msgs:
            back = AU.not_spam(self.engine, msgs[0])
            self.move_messages(back or msgs, "inbox")

    def _block_menu(self):
        msgs = self.selected_msgs()
        if not msgs:
            return
        m = msgs[0]
        menu = QMenu(self)
        for domain in (False, True):
            key = AU.sender_key(m, domain)
            menu.addAction(tr("Bloquer %s") % key, lambda k=key: self.block_sender(k, m))
        menu.exec(self.block_btn.mapToGlobal(self.block_btn.rect().bottomLeft()))

    def block_sender(self, key, msg=None):
        msgs, dest = AU.filter_sender(self.engine, key, "blocked", msg)
        self.status.setText(tr("Bloqué : ") + key)
        self.move_messages(msgs, dest)

    # ------------------------------------------------------------ carte IA du lecteur
    def _same(self, msg):
        return getattr(self, "shown", None) is not None and self.shown.id == msg.id

    def ai_open(self, msg):
        """Carte IA : cache tout de suite, sinon analyse légèrement temporisée (pas un appel par message quand on parcourt la liste)."""
        st, res = RA.state(self.engine, msg)
        if st in ("ready", "cta"):
            self.ai_card.result(res, msg, cta=(st == "cta"))
        elif st == "idle":
            self.ai_card.idle()
        else:
            self.ai_card.loading()
            self._ai_token += 1
            token = self._ai_token
            QTimer.singleShot(350, lambda: self.ai_fetch(msg) if token == self._ai_token and self._same(msg) else None)

    def ai_fetch(self, msg, force=False):
        self.ai_card.loading()

        def done(res, err):
            if not self._same(msg):
                return
            if err:
                from ..ai_engine import local_analysis
                self.ai_card.result(local_analysis(msg, AS.ai_engine(self.engine).lang), msg, error=str(err)[:120])
            else:
                self.ai_card.result(res, msg)
                self.reload()
        self.run_bg(lambda: RA.fetch(self.engine, msg, force=force), done)

    def _ai_text(self, msg, title, fn, working):
        self.ai_card.working(working)

        def done(t, err):
            if self._same(msg):
                self.ai_card.text(title, (tr("Erreur IA : %s") % str(err)[:100]) if err else t)
        self.run_bg(fn, done)

    def _on_ai_action(self, act, payload):
        msg = getattr(self, "shown", None)
        if act == "enable_ai":
            self.show_settings(page="ai")
        elif msg is None:
            return
        elif act in ("analyze", "regen"):
            self.ai_fetch(msg, force=(act == "regen"))
        elif act == "translate":
            self._ai_text(msg, tr("Traduction"), lambda: RA.translate(self.engine, msg), tr("Traduction…"))
        elif act == "ask":
            self._ai_text(msg, payload[:60], lambda: RA.ask(self.engine, msg, payload), tr("Réflexion…"))
        elif act == "reply_ai":
            self.ai_reply(msg)
        elif act == "quick_expand":
            self.ai_card.working(tr("Rédaction de votre réponse…"))

            def done(t, err):
                if not self._same(msg):
                    return
                if err:
                    self.status.setText(tr("Erreur IA : %s") % str(err)[:90])
                else:
                    self.quick.entry.setText(t.strip())
                    self.quick.entry.setFocus()
                self.ai_card.answer.hide()
            self.run_bg(lambda: RA.draft(self.engine, msg, payload, 1200), done)
        elif act in ("not_spam", "not_spam_file"):
            back = AU.not_spam(self.engine, msg)
            if act == "not_spam_file" and payload:
                self._file_into_folder(back or [msg], msg.account, payload)
            else:
                self.move_messages(back or [msg], "inbox")

    def _file_into_folder(self, msgs, aid, folder):
        def done(n, err):
            if err:
                self.status.setText("⚠ " + str(err)[:120])
            else:
                self.reload()
                self._build_sidebar(self.view_key)
        self.run_bg(lambda: AS.apply_group(self.engine, aid, folder, msgs), done)

    def ai_reply(self, msg):
        """Rédige une réponse avec l'IA puis ouvre le composeur prérempli (à relire avant envoi)."""
        if not AS.ai_engine(self.engine).enabled():
            self.show_settings(page="ai")
            return
        self.status.setText(tr("✨ Rédaction de la réponse…"))
        full = self.cache.get(msg.id) or msg

        def done(text, err):
            if err:
                self.status.setText(tr("Erreur IA : %s") % str(err)[:90])
            else:
                self.compose(**dict(C.reply_args(self.config, self.engine.accounts(), full, False, self.engine.default_account(full, self.account)),
                                    ai_suggested_text=text))
        self.run_bg(lambda: RA.draft(self.engine, full), done)

    def quick_reply(self, text):
        msg = getattr(self, "shown", None)
        if msg is not None:
            self.queue_send(C.quick_reply_outgoing(self.config, self.engine.accounts(), msg, text,
                                                   self.engine.default_account(msg, self.account), self.quick.reply_all()), 0)
            self.quick.all_box.setChecked(False)

    def quick_expand_full(self, text):
        """« Agrandir » : la réponse commencée dans la bulle continue dans la fenêtre de rédaction (adresses, citation et signature habituelles)."""
        msg = getattr(self, "shown", None)
        if msg is None:
            return
        kw = C.reply_args(self.config, self.engine.accounts(), msg, self.quick.reply_all(), self.engine.default_account(msg, self.account))
        if text:
            kw["ai_suggested_text"] = text
        self.quick.all_box.setChecked(False)
        self.compose(**kw)

    # ------------------------------------------------------------ assistant IA
    def toggle_assistant(self, show=None):
        show = (not self.assistant.isVisible()) if show is None else show
        self.assistant.setVisible(bool(show))
        if show:
            self.assistant.focus_entry()

    def assistant_ask(self, text):
        p = self.assistant
        self.toggle_assistant(True)
        p.add_user(text)
        ai = AS.ai_engine(self.engine)
        if not ai.enabled():
            p.add_ai(tr("L'IA n'est pas encore configurée. Ajoutez votre clé API NVIDIA pour que je puisse vous aider."))
            p.add_plan([(tr("Ouvrir les réglages de l'IA"), lambda: self.show_settings(page="ai"))])
            return
        p.set_busy(True)
        sel = self.selected_msgs()
        args = (text, self.view_title(), self.account, self._open_msg(), sel)

        def done(res, err):
            p.set_busy(False)
            if err:
                p.add_ai(tr("Désolé, l'IA a rencontré une erreur : %s") % str(err)[:160])
                return
            if res["reply"]:
                p.add_ai(res["reply"])
            items = [(i["label"], (lambda i=i: self._assistant_run(i)) if i["action"] else None) for i in res["items"]]
            if items:
                p.add_plan(items)
            elif not res["reply"]:
                p.add_ai(tr("Je n'ai pas compris, pouvez-vous reformuler ?"))
        self.run_bg(lambda: AS.ask(self.engine, *args), done)

    def view_title(self):
        return dict(vm.VIEWS).get(self.view_key, self.view_key)

    def _assistant_run(self, item):
        a, msgs, sel, acc = item["action"], item["msgs"], self.selected_msgs(), self.account

        def done(out, err):
            if err:
                self.assistant.add_ai(tr("Désolé, l'IA a rencontré une erreur : %s") % str(err)[:160])
                return
            if out.get("changed"):
                self.reload()
                self._build_sidebar(self.view_key)
            if out.get("toast"):
                self.status.setText(out["toast"])
            if out.get("search") is not None:
                self.search.setText(out["search"])
            if out.get("compose"):
                self.compose(**out["compose"])
            if out.get("settings") is not None or a["type"] == "open_settings":
                self.show_settings(page=out.get("settings"))
            if out.get("text"):
                self.assistant.add_ai(out["text"])
            if out.get("plan") is not None:
                plan = out["plan"]
                if not plan:
                    self.assistant.add_ai(tr("Rien à ranger : ces messages restent dans la boîte de réception."))
                else:
                    self.assistant.add_plan([(g["label"], lambda g=g: self._apply_group(g)) for g in plan])
        if a["type"] == "classify":
            self.assistant.add_ai(tr("Je classe %d message(s)… Rien n'est déplacé ni créé avant votre accord.") % len(msgs))
            self.assistant.set_busy(True)
            inner = done
            done = lambda out, err: (self.assistant.set_busy(False), inner(out, err))
        self.run_bg(lambda: AS.run(self.engine, a, msgs, acc, sel), done)

    def _apply_group(self, g):
        def done(n, err):
            if err:
                self.status.setText("⚠ " + str(err)[:120])
            else:
                self.reload()
                self._build_sidebar(self.view_key)
        self.run_bg(lambda: AS.apply_group(self.engine, g["aid"], g["folder"], g["msgs"]), done)

    def move_messages(self, msgs, dest):
        """Déplace des messages (cache tout de suite, serveur en fond) — utilisé par les listes de blocage et les règles."""
        if not msgs:
            return
        if dest in ("trash", "spam"):
            self.cache.update_many([m.id for m in msgs], unread=False)
        if dest == "inbox" and any(m.folder == "spam" for m in msgs):
            for m in msgs:
                if m.folder == "spam":
                    self._trust_sender(m)                                 # « Ce n'est pas du spam » : votre choix est gardé, le message ne redevient pas « suspect »
        op_ids = self.engine.move(msgs, dest)
        self.reload()
        self._background(lambda: self.engine.finish_move(msgs, dest, op_ids), "move")

    def apply_rules_now(self):
        left, groups = AU.apply_rules_now(self.engine)
        self.reload()
        self.status.setText(tr("Règles appliquées (%d message(s) restent dans la boîte)") % left)
        for msgs, dest, op_ids in groups:
            self._background(lambda m=msgs, d=dest, o=op_ids: self.engine.finish_move(m, d, o), "move")

    def _sort_menu(self):
        menu = QMenu(self)
        for key, label in (("date", tr("Par date")), ("priority", tr("Par priorité"))):
            menu.addAction(("✓  " if self._sort() == key else "     ") + label, lambda k=key: self._set_sort(k))
        menu.exec(self.sort_btn.mapToGlobal(self.sort_btn.rect().bottomLeft()))

    def _sort(self):
        return "priority" if self.config.get("list_sort") == "priority" else "date"

    def _set_sort(self, key):
        self.config["list_sort"] = key
        self.config.save()
        self.reload()

    def _more_menu(self):
        """Menu « … » façon Spark pour le message ouvert (ou sélectionné)."""
        m = self._open_msg()
        if m is None:
            return
        blocked = (m.sender_email or "").lower() in {x.lower() for x in self.config["blocked"]}
        menu = QMenu(self)
        for it in MN.more_items(m, blocked, self._integrations()):
            if it is None:
                menu.addSeparator()
            else:
                menu.addAction(it[1], lambda k=it[0]: self._run_cmd(k, m))
        menu.exec(self.more_btn.mapToGlobal(self.more_btn.rect().bottomLeft()))

    def resend(self, m):
        """« Envoyer à nouveau » : un nouveau message prérempli avec le contenu de celui-ci (mêmes destinataires, même objet, même corps)."""
        full = self.cache.get(m.id) or m
        body = full.html or "<p>%s</p>" % html_lib.escape(full.text or "").replace("\n", "<br>")
        self.compose(account_id=full.account, to=full.to, cc=getattr(full, "cc", ""), subject=full.subject or "", body_html=body, raw=True)

    def copy_markdown(self, m):
        from .. import integrations as IG
        full = self.cache.get(m.id) or m
        QApplication.clipboard().setText(IG.markdown_of(full))
        self.status.setText(tr("Copié en Markdown"))

    def _move_menu(self):
        msgs = self.selected_msgs()
        if not msgs:
            return
        menu = QMenu(self)
        for dest, label in self.engine.move_targets(msgs[0].account):
            menu.addAction(label, lambda d=dest: self.move_selected(d))
        menu.exec(self.move_btn.mapToGlobal(self.move_btn.rect().bottomLeft()))

    # ------------------------------------------------------------ paramètres et comptes
    def show_settings(self, add=False, page=None):
        dlg = SettingsDialog(self)
        dlg.open_page(page)
        if add or not [a for a in self.config["accounts"]]:
            dlg._add_account()
        dlg.exec()

    # ------------------------------------------------------------ mises à jour
    def _render_updates(self):
        st = self.updates
        self.update_banner.render(st.banner)
        self.update_chip.setVisible(bool(st.chip))
        self.update_chip.setText(st.chip)
        self.update_chip.setToolTip(tr("Cliquez pour voir la mise à jour de MintMail %s") % st.update.version if st.update else "")
        for f in list(self.update_views):
            try:
                f()
            except RuntimeError:                          # page de réglages fermée entre-temps
                self.update_views.remove(f)

    def _update_action(self, key):
        up = self.updates.update
        if key == "install":
            self.install_update()
        elif key == "later":
            self.updates.snooze()
        elif key == "close":
            self.updates.hide()
        elif key == "retry":
            self.updates.banner = {"state": "hidden"}
            self.updates.refresh(force=True)
            self.install_update(confirm=False)
        elif key == "restart":
            self.restart_app()
        elif key == "notes" and up is not None and up.page:
            self._open_link(up.page)
        self._render_updates()

    def check_updates(self, manual=False, startup=False):
        st = self.updates
        if not st.should_check(manual, startup):
            return
        repo, etag = st.begin_check()
        self._render_updates()

        def done(res, err):
            out = st.finish_check(res, err, manual)
            if out["toast"]:
                self.status.setText(out["toast"])
            self._render_updates()
            if out["notify"] is not None and not self.isActiveWindow() and self.config.get("notifications", True):
                from .. import sysdeps
                sysdeps.notify(tr("MintMail %s est disponible") % out["notify"].version,
                               updater.short_notes(out["notify"].notes) or tr("Cliquez pour voir la mise à jour de MintMail %s") % out["notify"].version)
        self.run_bg(lambda: updater.check(repo, etag=etag), done)

    def install_update(self, confirm=True):
        st = self.updates
        up = st.update
        if up is None or st.busy:
            return
        if confirm and updater.can_install()[0]:
            notes = (up.notes.strip()[:600] + "\n\n") if up.notes.strip() else ""
            if QMessageBox.question(self, APP_NAME, tr("Installer MintMail %s ?") % up.version + "\n\n" + notes + tr(
                    "Le paquet est téléchargé depuis GitHub, sa signature est vérifiée avec la clé de SAEC intégrée à MintMail, puis votre mot de passe "
                    "administrateur est demandé pour l'installer. Fermez et relancez MintMail ensuite.")) != QMessageBox.Yes:
                return
        msg = st.start_install()
        self._render_updates()
        if msg is not None:
            if msg:
                self.status.setText(msg)
            return
        bridge = self.update_progress

        def stage(version, text, fraction=None):
            bridge.emit((version, text, fraction))

        def done(res, err):
            text = st.finish_install(res, err)
            if text:
                self.status.setText(text)
            self._render_updates()
        self.run_bg(lambda: st.install_work(stage), done)

    def _stage(self, payload):
        version, text, fraction = payload
        self.updates.show_progress(version, text, fraction)
        self._render_updates()

    def restart_app(self):
        """Relance MintMail : une commande FIXE, lancée dans une session détachée après la fermeture de cette fenêtre."""
        import subprocess
        quiet = dict(close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if sys.platform == "win32":
            subprocess.Popen(restart_command(), creationflags=0x00000008, **quiet)            # DETACHED_PROCESS
        else:
            subprocess.Popen(["/bin/sh", "-c", 'sleep 2; cd /; exec "$0" "$@"'] + restart_command(), start_new_session=True, **quiet)
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _reader_full(self):
        try:
            os.remove(NO_WEBENGINE_MARK)
        except OSError:
            pass
        self.status.setText(tr("Le lecteur complet sera retenté au prochain démarrage de MintMail."))

    def _degrade_reader(self, why):
        """Le lecteur complet (QtWebEngine) ne marche pas sur cette machine : bascule tout de suite vers le lecteur simple (texte, images, liens) et s'en souvient."""
        if getattr(self.reader, "kind", "") != "webengine":
            return
        try:
            os.makedirs(os.path.dirname(NO_WEBENGINE_MARK), exist_ok=True)
            open(NO_WEBENGINE_MARK, "w").write("v2:" + why)
        except OSError:
            pass
        old = self.reader
        self.reader = _make_reader(self._open_link, force_text=True)
        self._rcl.replaceWidget(old, self.reader)
        old.hide()
        old.deleteLater()
        self.apply_zoom()
        from .. import activity as AC
        AC.LOG.add(AC.ERR, tr("Le lecteur complet n'a pas pu afficher les messages (%s) : lecteur simple activé. Pour retenter le lecteur complet, supprimez le fichier « no-webengine » du dossier de configuration de MintMail.") % why)
        if self.shown is not None:
            self._show(self.shown)

    def show_activity(self):
        """Historique en direct des actions sur les boîtes (relève, suppression, déplacement, refus du serveur…)."""
        if getattr(self, "_activity_dlg", None) is None:
            self._activity_dlg = UA.ActivityDialog(self)
        self._activity_dlg.show()
        self._activity_dlg.raise_()
        self._activity_dlg.activateWindow()

    def show_help(self):
        """Aide intégrée (F1) : une seule fenêtre, non bloquante."""
        if getattr(self, "_help", None) is None:
            self._help = HelpDialog(self)
        self._help.goto("sec:home")
        self._help.show()
        self._help.raise_()
        self._help.activateWindow()

    def accounts_changed(self):
        """Comptes ajoutés, modifiés ou retirés : on repart sur des serveurs neufs, on sort du mode démo et on resynchronise."""
        self.engine.drop_backends()
        if self.config.get("push") is not False:
            self.engine.start_push(self.bridge.newmail.emit)             # la nouvelle boîte a la réception instantanée tout de suite, sans redémarrer
        if self.config["accounts"]:
            self.cache.delete_account("demo")
        self.demo_banner.setVisible(not self.config["accounts"])
        self._build_sidebar(self.view_key)
        self.reload()
        QTimer.singleShot(200, self._sync_when_free)
        QTimer.singleShot(1500, self._refresh_folders)

    def _sync_when_free(self):
        """Relève dès que celle en cours est finie (sinon une adresse ajoutée pendant une relève attendait la suivante)."""
        if self._busy:
            QTimer.singleShot(500, self._sync_when_free)
        else:
            self.sync()

    # ------------------------------------------------------------ rédaction
    def compose(self, **kw):
        kw.setdefault("account_id", self.engine.default_account(None, self.account))
        w = ComposeWindow(self, **kw)
        self._composers.append(w)
        w.destroyed.connect(lambda _o=None, w=w: self._composers.remove(w) if w in self._composers else None)
        return w

    def _open_msg(self):
        """Message complet affiché dans le lecteur, ou celui qui est sélectionné dans la liste."""
        m = getattr(self, "shown", None)
        if m is None:
            sel = self.selected_msgs()
            m = self.cache.get(sel[0].id) if sel else None
        return m

    def reply(self, all_=False):
        m = self._open_msg()
        if m:
            self.compose(**C.reply_args(self.config, self.engine.accounts(), m, all_, self.engine.default_account(m, self.account)))

    def nudge(self, m=None):
        """Relancer : nouveau message dans le même fil, mêmes destinataires, avec un court rappel courtois et le message d'origine cité."""
        from .. import nudge as NU
        m = m or self._open_msg()
        if not m:
            return
        full = self.cache.get(m.id) or m
        if full.folder != "sent":
            self.status.setText(tr("La relance se fait depuis un message envoyé."))
            return
        days = NU.waiting_days(full, self.cache.thread_members(full.account, full.thread_id) if full.thread_id else [], self._my_addresses())
        self.compose(**NU.args(full, C.quote_html(full), days or 0, self.engine.default_account(full, self.account)))

    def _waiting(self, msg):
        """Jours sans réponse d'un message envoyé (None si ce n'est pas un envoyé ou s'il a une réponse)."""
        if msg.folder != "sent":
            return None
        from .. import nudge as NU
        try:
            return NU.waiting_days(msg, self.cache.thread_members(msg.account, msg.thread_id) if msg.thread_id else [], self._my_addresses())
        except Exception:
            return None

    def _my_addresses(self):
        return [a.get("email", "") for a in self.engine.accounts()] + [i.get("email", "") for i in C.identities(self.config)]

    def forward(self):
        m = self._open_msg()
        if m:
            self.compose(**C.forward_args(m, self.engine.default_account(m, self.account)))

    def open_draft(self, msg):
        self.compose(**C.draft_args(msg))

    # ------------------------------------------------------------ clic droit et palette
    def _context_menu(self, pos):
        idx = self.list.indexAt(pos)
        if not idx.isValid():
            return
        if not self.list.selectionModel().isRowSelected(idx.row(), QModelIndex()):
            self._ctx = True                                            # sélectionner pour le menu SANS ouvrir le message
            try:
                self.list.setCurrentIndex(idx)
            finally:
                self._ctx = False
        msgs = self.selected_msgs()
        if not msgs:
            return
        m = msgs[0]
        menu = QMenu(self)
        full = self.cache.get(m.id) or m
        entries = MN.quick_menu(m, m.sender_email.lower() in {x.lower() for x in self.config["blocked"]}, self._integrations(), bool(getattr(full, "unsubscribe", "")))
        self._fill_menu(menu, entries, m)
        menu.exec(self.list.viewport().mapToGlobal(pos))
        self.list.mouse_down = False                                    # le menu a pu avaler le relâchement du bouton

    def _fill_menu(self, menu, entries, m):
        """Remplit un menu depuis menus.quick_menu : icônes en couleur, sous-menus, et les deux sous-menus dynamiques (dossiers, IA)."""
        def ic(name, color):
            return UI.themed(name, color, color, 16)
        for e in entries:
            if e is None:
                menu.addSeparator()
            elif e[0] == "sub":
                sub = menu.addMenu(ic(e[2], e[3]), e[1])
                self._fill_menu(sub, e[4], m)
            elif e[0] == "dyn":
                sub = menu.addMenu(ic(e[3], e[4]), e[2])
                if e[1] == "move":
                    for dest, label in self.engine.move_targets(m.account):
                        sub.addAction(label, lambda d=dest: self._run_cmd("move:" + d, m))
                else:
                    self.add_ai_menu(sub, m)
            else:
                menu.addAction(ic(e[2], e[3]), e[1], lambda k=e[0]: self._run_cmd(k, m))

    def show_palette(self):
        sel = self.selected_msgs()
        m = getattr(self, "shown", None) or (sel[0] if sel else None)
        dlg = Palette(self, MN.palette_commands(m, self.engine, self._integrations()))
        dlg.chosen.connect(lambda k: QTimer.singleShot(0, lambda: self._run_cmd(k, m)))
        dlg.asked.connect(lambda t: QTimer.singleShot(0, lambda: (self.toggle_assistant(True), self.assistant_ask(t))))
        dlg.exec()

    def _run_cmd(self, key, m):
        """Exécute une commande du clic droit ou de la palette (même chemin que les boutons : cache d'abord, serveur ensuite)."""
        head, _, arg = key.partition(":")
        if key == "all_actions":
            return self.show_palette()
        if m is not None:
            if key == "reply" or key == "reply_all" or key == "forward":
                return {"reply": self.reply, "reply_all": lambda: self.reply(True), "forward": self.forward}[key]()
            if key in ("archive", "trash", "spam"):
                return self.move_selected(key)
            if key in ("read", "star", "pin"):
                return self.toggle_flag({"read": "unread", "star": "starred", "pin": "pinned"}[key])
            if head == "prio":
                msgs = self.selected_msgs() or [m]
                self.engine.set_priority(msgs, int(arg))
                self.reload()
                return
            if head == "integ":
                return self.send_to(arg, m)
            if key in ("print", "print_pdf"):
                return self.print_message(pdf=(key == "print_pdf"))
            if key == "resend":
                return self.resend(m)
            if key in ("source", "forward_eml"):
                return self.show_source(m) if key == "source" else self.forward_as_file(m)
            if key == "copy_md":
                return self.copy_markdown(m)
            if key == "move":
                return self._move_menu()
            if key == "notspam":
                return self.not_spam_selected()
            if key in ("spam_sender", "spam_domain"):
                keyv = AU.sender_key(m, key == "spam_domain")
                msgs, dest = AU.filter_sender(self.engine, keyv, "spam_senders", m)
                self.status.setText("Spam : " + keyv)
                return self.move_messages(msgs, dest)
            if key in ("block", "block_domain"):
                keyv = AU.sender_key(m, key == "block_domain")
                if keyv in {x.lower() for x in self.config["blocked"]}:
                    AU.unfilter_sender(self.engine, "blocked", keyv)
                    self.status.setText(tr("Débloqué : ") + keyv)
                    return
                return self.block_sender(keyv, m)
            if key == "addcontact":
                from . import personal as PE
                self.status.setText(PE.add_sender_to_contacts(self.config, self.cache, m)[1])
                return
            if key == "from":
                self.search.setText(m.sender_email)
                return
            if key == "from_all":                                      # tout ce qui a été échangé, dans tous les dossiers, serveur compris
                self.search.setText(m.sender_email)
                return self.search_server_now()
            if head == "file":
                return self.file_messages(self.cache.get(m.id) or m, arg)
            if key == "copy_addr":
                return self.copy_text(m.sender_email)
            if key in ("summarize", "translate", "ai_reply"):
                if getattr(self, "shown", None) is None or self.shown.id != m.id:
                    self._show(self.cache.get(m.id) or m)
                return self._on_ai_action({"summarize": "analyze", "translate": "translate", "ai_reply": "reply_ai"}[key], "")
            if key == "task_from":
                return self.add_task_dialog(self.cache.get(m.id) or m)
            if key == "slots":
                return self.propose_slots(self.cache.get(m.id) or m)
            if key in ("assign", "share"):
                return self.assign_dialog(m, key == "assign")
            if key == "nudge":
                return self.nudge(self.cache.get(m.id) or m)
            if key == "followup3":
                return self.add_followup(self.cache.get(m.id) or m, 3)
            if key == "unsubscribe":
                return self.unsubscribe(m)
            if key in ("snooze_tomorrow", "snooze_monday"):
                msgs = self.selected_msgs() or [m]
                self.engine.snooze(msgs, C.at(1, 8) if key == "snooze_tomorrow" else C.next_monday())
                return self._after_action(msgs, [], "ops", lambda: ([], [], False))
            if head == "move":
                return self.move_selected(arg)
        if head == "goto":
            self.select_view(arg)
            return self._view_changed(next((i for i in range(self.folders.count()) if self.folders.item(i).data(KeyRole) == arg), -1))
        if head == "delsaved":
            return self._delete_saved(int(arg))
        if head == "layout":
            return self.set_layout(arg)
        if head == "settings":
            return self.show_settings(page=arg or None)
        if key == "ai_classify_inbox":
            return self.run_ai(key, m or (self.model.msgs[0] if self.model.msgs else None)) if (m or self.model.msgs) else None
        simple = {"today": self.show_today, "agenda": self.show_agenda, "new_event": self.new_event_dialog, "new_task": lambda: self.add_task_dialog(None),
                  "rail": self.toggle_rail, "zoom_in": lambda: self.zoom_reader(OW.ZOOM_STEP), "zoom_out": lambda: self.zoom_reader(-OW.ZOOM_STEP),
                  "zoom_reset": lambda: self.zoom_reader(0), "p2p_now": self.p2p_now, "digest": lambda: self.refresh_digest(force=True),
                  "assistant": lambda: self.toggle_assistant(True), "compose": self.compose, "sync": lambda: self.sync(False), "help": self.show_help,
                  "apply_rules": self.apply_rules_now, "save_search": self.save_current_search, "mark_all_read": self.mark_all_read, "select_all": self.select_all, "select_mode": lambda: self.sel_btn.toggle(), "updates": lambda: self.check_updates(manual=True), "search": self.search.setFocus,
                  "push_pins": self.push_local_pins, "log": self.show_log, "activity": self.show_activity, "reader_simple": lambda: self._degrade_reader(tr("choix manuel")), "reader_full": self._reader_full, "fullscreen": self.toggle_fullscreen, "search_server": self.search_server_now,
                  "refresh_folders": self.refresh_folder_list}
        if key in simple:
            simple[key]()

    def _swiped(self, row, act):
        """Applique l'action d'un geste à la ligne balayée (même chemin que les boutons : cache d'abord, serveur ensuite)."""
        if not 0 <= row < len(self.model.msgs):
            return
        msg = self.model.msgs[row]
        grp = vm.expand_threads(self.cache, [msg], bool(self.config.get("threads", True)))
        fx = GS.effect(act, msg, C.at(1, 8))
        if "move" in fx:
            dest = fx["move"]
            if dest == "trash" and msg.folder == "trash":
                dest = "archive"
            if self.view_key != dest:
                self.model.remove_ids([m.id for m in grp])              # la ligne disparaît à l'instant, avant tout travail de base de données ou de réseau
            op_ids = self.engine.move(grp, dest)
            self._after_action(grp, op_ids, "move", lambda: self.engine.finish_move(grp, dest, op_ids), fast=True)
        elif "flag" in fx:
            field, value = fx["flag"]
            op_ids = self.engine.set_flag(grp, field, value)
            for x in grp:
                setattr(x, field, value)
            self.reload()
            self._background(lambda: self.engine.run_ops(op_ids), "ops")
        elif "snooze" in fx:
            self.engine.snooze(grp, fx["snooze"])
            self._after_action(grp, [], "ops", lambda: ([], [], False))
        elif "block" in fx:
            self.block_sender(fx["block"], msg)

    def snooze_tomorrow(self):
        msgs = self.selected_msgs()
        if msgs:
            self.engine.snooze(msgs, C.at(1, 8))
            self._after_action(msgs, [], "ops", lambda: ([], [], False))

    # ------------------------------------------------------------ envoi
    def queue_send(self, out, delay=0, scheduled=False):
        oid = self.engine.queue_send(out, delay, scheduled)
        if scheduled:
            self.status.setText(tr("Envoi programmé pour le %s") % __import__("mintmail.util", fromlist=["format_full"]).format_full(time.time() + delay))
            return
        self._undo = oid
        self.undo_btn.setText(tr("Annuler"))
        self.undo_btn.show()
        self.status.setText(tr("Envoi du message…"))
        QTimer.singleShot(max(2, int(self.config["undo_seconds"])) * 1000, self._hide_undo)

    def _hide_undo(self):
        self.undo_btn.hide()
        self._undo = None

    def _undo_send(self):
        oid, self._undo = getattr(self, "_undo", None), None
        self.undo_btn.hide()
        out = self.engine.undo_send(oid) if oid else None
        if out is not None:
            self.compose(account_id=out.account, to=out.to, cc=out.cc, bcc=out.bcc, subject=out.subject, body_html=out.html, raw=True,
                         in_reply_to=out.in_reply_to, references=out.references, attachments=out.attachments)
            self.status.setText("")

    def process_outbox(self):
        if self._sending or not (self.cache.outbox_due() or self.cache.outbox_parked()):
            return
        self._sending = True
        self._background(self.engine.process_outbox, "outbox")

    # ------------------------------------------------------------ dossiers
    def _refresh_folders(self):
        self._background(self.engine.refresh_folders, "folders")

    def _on_peer(self, sig):
        """Une autre machine, qui veille pour nous, annonce des boîtes ou des dossiers changés."""
        for aid in self.engine.ids_of(sig.get("changed")):
            self._from_peer.add(aid)
            self.engine._told[aid] = time.time()
            self._on_push(aid)
        folders = self.engine.ids_of(sig.get("folders"))
        if folders:
            self.run_bg(lambda: self.engine.sync_changed_folders(only=folders), lambda res, err: self._show_partial() if res and not err else None)

    def _on_push(self, aid):
        """Le serveur a signalé un changement sur ce compte : relevé RAPIDE de sa boîte de réception (regroupe les rafales ; reporté si une synchro est en cours)."""
        self._push_accounts.add(aid)
        self.refresh_btn.setToolTip(tr("Relever le courrier maintenant") + "  (Ctrl+R)\n" + self.engine.push_summary())
        if self._busy:
            self._push_pending = True
        elif not self._push_timer.isActive():
            self._push_timer.start(150)

    def _push_run(self):
        """Relevé rapide : seulement la boîte de réception des comptes annoncés (règles et blocages appliqués), sans attendre la synchronisation complète."""
        aids = sorted(self._push_accounts)
        self._push_accounts = set()
        told = [a for a in aids if a not in self._from_peer]           # annoncé par le serveur : on prévient les autres machines ; annoncé par elles : non
        self._from_peer -= set(aids)
        self._background(lambda: self.engine.tell(changed=told))
        if not aids:
            return
        if self._busy:
            self._push_accounts |= set(aids)
            self._push_pending = True
            return
        self._busy = True
        self._background(lambda: (None, AU.sync_and_route(self.engine, ("inbox", "sent"), only=aids), None), "sync")

    def _setup_tray(self):
        """Icône de notification de MintMail : les alertes viennent de l'APPLICATION (et non d'un script système) et un clic dessus ramène MintMail au premier plan."""
        from .. import sysdeps
        self.tray = None
        try:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                return
            self.tray = QSystemTrayIcon(AI.load(), self)
            menu = QMenu(self)
            menu.addAction(tr("Ouvrir MintMail"), self.bring_to_front)
            menu.addAction(tr("Quitter"), QApplication.instance().quit)
            self.tray.setContextMenu(menu)
            self.tray.setToolTip("MintMail")
            self.tray.activated.connect(lambda reason: reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) and self.bring_to_front())
            self.tray.messageClicked.connect(self.bring_to_front)
            self.tray.show()
            self.tray.setIcon(UB.badge_icon(getattr(self, "_badge_label", "") or ""))
            sysdeps.NOTIFIER = self._tray_notify
        except Exception:
            self.tray = None
            sysdeps.NOTIFIER = None

    def _tray_notify(self, title, body):
        if self.tray is None or not self.tray.isVisible():
            return False
        self.tray.showMessage(str(title), str(body), AI.load(), 8000)
        return True

    def bring_to_front(self):
        """Ramène la fenêtre au premier plan (réduite, cachée ou derrière les autres)."""
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _live_poll(self):
        if getattr(self, "_live_busy", False):
            return
        self._live_busy = True

        def done(changed, err):
            self._live_busy = False
            for aid in (changed or []) if not err else []:
                self._on_push(aid)
        self.run_bg(self.engine.live_check, done)

    def _show_partial(self):
        """Une boîte a fini de se relever : la liste et les compteurs sont rafraîchis sans attendre les autres boîtes."""
        self.reload()
        self._update_counts()

    def _folders_live(self):
        if self._busy or getattr(self, "_folders_busy", False):
            return
        self._folders_busy = True

        def done(res, err):
            self._folders_busy = False
            if res and not err:
                self.reload()
                self._update_counts()
        self._background(self.engine.sync_changed_folders, done)

    def _tune_polls(self):
        """Cadence de la veille selon les boîtes (Gmail & co limitent vite) et l'état d'IDLE : moins de requêtes, donc moins d'erreurs 429."""
        p = PP.plan(self.engine.accounts(), getattr(self.engine, "push_state", {}))
        for timer, ms in ((self.live_timer, p["live"]), (self.folder_timer, p["folders"])):
            if timer.interval() != ms:
                timer.setInterval(ms)

    def _on_timer(self):
        self._tick += 1
        self._tune_polls()
        self._background(self.engine.rest)                             # connexions inutilisées rendues au serveur
        self.refresh_btn.setToolTip(tr("Relever le courrier maintenant") + "  (Ctrl+R)\n" + self.engine.push_summary())
        due = self.engine.due()                                        # contrôle de sécurité : rare quand le serveur ou une autre machine nous prévient
        if due:
            self.sync(quiet=True, only=due)
        elif self.cache.ops_count():
            self._background(self.engine.flush)                        # actions restées en attente (hors ligne)
        if self._tick % 60 == 0:
            self._refresh_folders()

    def _repaint_row(self, mid):
        r = self.model.row_of(mid)
        if r >= 0:
            self.model.infos[r]["unread"] = False
            self.model.dataChanged.emit(self.model.index(r), self.model.index(r))

    def _show(self, msg):
        self.shown = msg
        if msg is None:
            if self.config.get("layout") == "list":
                self._back_to_list()                                         # liste seule : plus de message ouvert → retour à la liste
            self.head.setText("")
            self.avatar.set_sender("", "")
            self.images_btn.hide()
            self.suspect_bar.hide()
            self.receipt_bar.hide()
            self.translate_bar.hide()
            self.extras.clear()
            self.ai_card.idle()
            self.info.set_facts([])
            self.info.hide()
            self.quick.hide()
            self.reader.show_html("<html><body style='margin:0;background:%s'></body></html>" % ("#1f2229" if self.is_dark() else "#ffffff"))
            return
        if self.config.get("layout") == "list":                      # liste seule : la lecture remplace la liste (Échap pour revenir)
            self._place_actions(True)
            self.listcol.hide()
            self.right.show()
        h = vm.header_lines(msg)
        esc = lambda x: (x or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        dim = self.t["dim"]
        sec = getattr(msg, "security", "")                                     # état PGP/MIME : vert si signature valide, rouge si invalide
        sec_html = ("<div style='color:%s;margin-top:3px'><b>%s</b></div>" % ("#dc2626" if ("invalide" in sec.lower() or "invalid" in sec.lower()) else "#16a34a" if "✔" in sec else dim, esc(sec))) if sec else ""
        rc = vm.recipients_text(msg, self.engine.accounts())
        rc_html = ""
        for label, val in ((tr("À"), rc["to"]), (tr("Copie"), rc["cc"])):
            if val:
                rc_html += "<div style='color:%s;margin-top:2px'>%s : %s</div>" % (dim, esc(label), esc(val))
        if rc["box"] and rc["box"].lower() not in (rc["to"] + " " + rc["cc"]).lower():       # reçu via un alias, une liste ou en copie cachée : on dit quelle boîte l'a reçu
            rc_html += "<div style='color:%s;margin-top:2px'>%s : %s</div>" % (dim, esc(tr("Reçu sur")), esc(rc["box"]))
        elif rc["box"] and not rc_html:
            rc_html = "<div style='color:%s;margin-top:2px'>%s : %s</div>" % (dim, esc(tr("Reçu sur")), esc(rc["box"]))
        self.head.setText("<div style='font-size:19px;font-weight:%s'>%s</div>"
                          "<div style='margin-top:4px'><b>%s</b></div>"
                          "<div style='color:%s;margin-top:2px'>%s &nbsp;·&nbsp; %s</div>%s"
                          % (self.t["hw"], esc(h["subject"]) or "&nbsp;", esc(msg.display_sender), dim, esc(h["date"]), esc(msg.sender_email), rc_html + sec_html))
        self.head.setToolTip("%s\n%s" % (h["from"], h["to"]))
        self.avatar.set_sender(msg.display_sender, msg.sender_email)
        from ..util import has_remote_content
        load = self.load_images or IT.trusted(self.config, msg.sender_email)        # expéditeur de confiance : images chargées d'office
        self.images_btn.setVisible(bool(msg.html) and has_remote_content(msg.html) and not load)
        self._fill_images_menu(msg)
        self._suspect_check(msg)
        self._receipt_check(msg)
        self._translate_check(msg)
        self.reader.show_html(vm.render_html(msg, load, self.is_dark()))
        self.apply_zoom()
        self.fill_extras(msg)
        self.info.set_facts(vm.info_facts(msg, self.engine.accounts(), len(self.cache.thread_members(msg.account, msg.thread_id)) if msg.thread_id else 0,
                                         PR.effective(self.cache.priority_map([msg]).get(msg.id), getattr(msg, "importance", 0)), self._waiting(msg)), self.t["dim"])
        self._info_visible()
        self.quick.show()
        self.quick.set_ai(AS.ai_engine(self.engine).enabled())
        self.quick.set_all_available(bool(C.reply_args(self.config, self.engine.accounts(), msg, True)["cc"]))
        if msg.folder != "drafts":
            self.ai_open(msg)

    def _integrations(self):
        from .. import integrations as IG
        try:
            return IG.available(self.config, self.config.password)
        except Exception:
            return []

    def send_to(self, service, msg):
        """Envoie le message vers un service réglé (Réglages → Intégrations) ; le résultat s'affiche dans la barre d'état."""
        from .. import integrations as IG
        full = self.cache.get(msg.id) or msg
        s = IG.settings(self.config)
        if service in ("obsidian", "bear"):
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            uri = IG.obsidian_uri(s.get("obsidian_vault", ""), full) if service == "obsidian" else IG.bear_uri(full)
            ok = QDesktopServices.openUrl(QUrl(uri))
            self.status.setText(tr("Ouvert dans %s") % IG.labels()[service] if ok else tr("%s n'a pas pu être ouvert") % IG.labels()[service])
            return
        if service == "notes":
            try:
                self.status.setText(tr("Note enregistrée : %s") % IG.export_markdown(full, s.get("notes_dir", "")))
            except OSError as e:
                self.status.setText(tr("Note impossible : %s") % e)
            return
        secret = self.config.password(IG.SECRET_KEYS.get(service, ""))
        jobs = {"teams": lambda: IG.send_webhook("teams", secret, full), "slack": lambda: IG.send_webhook("slack", secret, full),
                "todoist": lambda: IG.todoist_task(secret, full, s.get("todoist_project", "")),
                "notion": lambda: IG.notion_page(secret, s.get("notion_db", ""), full)}
        if service not in jobs:
            return
        self.status.setText(tr("Envoi vers %s…") % IG.labels()[service])
        self._background(jobs[service], lambda res, err: self.status.setText(("✔ " if res and res[0] else "✖ ") + (res[1] if res else str(err)[:100])))

    def print_message(self, pdf=False):
        """Imprime le message affiché (boîte de dialogue d'impression du système) ou l'enregistre en PDF."""
        msg = self.shown or next(iter(self.selected_msgs()), None)
        if msg is None:
            self.status.setText(tr("Aucun message à imprimer."))
            return
        full = self.cache.get(msg.id) or msg
        try:
            from PySide6.QtGui import QPageLayout, QTextDocument
            from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        except ImportError:
            self.status.setText(tr("Impression indisponible : QtPrintSupport manque."))
            return
        from . import printing
        printer = QPrinter(QPrinter.HighResolution)
        if pdf:
            safe = re.sub(r"[^\w.\- ]", "_", full.subject or "message")[:60].strip() or "message"
            path, _f = QFileDialog.getSaveFileName(self, tr("Enregistrer en PDF"), os.path.expanduser("~/%s.pdf" % safe), "PDF (*.pdf)")
            if not path:
                return
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(path if path.lower().endswith(".pdf") else path + ".pdf")
        elif QPrintDialog(printer, self).exec() != QPrintDialog.Accepted:
            return
        doc = QTextDocument()
        doc.setHtml(printing.printable_html(full))
        doc.print_(printer)
        self.status.setText(tr("Enregistré en PDF : %s") % printer.outputFileName() if pdf else tr("Message envoyé à l'imprimante"))

    def _translate_check(self, msg):
        """Message écrit dans une autre langue que la vôtre (détection locale) : propose de le traduire avec l'IA."""
        self.translate_bar.hide()
        if not self.config.get("translate_offer", True) or msg.folder in ("sent", "drafts"):
            return
        from .. import langdetect as LD
        from . import assistant as AS
        mine = self.config.get("ai_lang", "fr")
        lang = LD.language_of(msg)
        if lang and lang != mine and AS.ai_engine(self.engine).enabled():
            self.translate_label.setText(tr("Ce message est écrit en %s.") % LD.name(lang))
            self.translate_yes.setText(tr("Traduire en %s") % LD.name(mine))
            self.translate_bar.show()

    def _translate_now(self):
        self.translate_bar.hide()
        if self.shown is not None:
            self._on_ai_action("translate", "")

    def _receipt_check(self, msg):
        """L'expéditeur demande un accusé de lecture : on répond selon le réglage (jamais / demander / toujours) ; une seule réponse par message."""
        self.receipt_bar.hide()
        if msg.folder != "inbox" or not msg.receipt_request or self.cache.ai_get(msg.id, "receipt_answer"):
            return
        mode = RC.settings(self.config)["reply"]
        if mode == "always":
            self._receipt_answer(True, msg)
        elif mode == "ask":
            self.receipt_label.setText(tr("%s demande un accusé de lecture. L'envoyer ?") % (msg.receipt_request or msg.sender_email))
            self.receipt_bar.show()

    def _receipt_answer(self, send, msg=None):
        msg = msg or self.shown
        self.receipt_bar.hide()
        if msg is None:
            return
        self.cache.ai_set(msg.id, "receipt_answer", {"sent": bool(send), "at": time.time()})
        if not send:
            return
        acct = next((a for a in self.engine.accounts() if a.get("id") == msg.account), None)
        if acct is None or not msg.message_id:
            return

        def run():
            try:
                self.engine.backend(msg.account).send_receipt(msg.message_id, msg.subject, msg.receipt_request, acct["email"])
            except Exception:
                with self.cache.lock:                                                                   # échec : on pourra réessayer
                    self.cache.db.execute("DELETE FROM ai WHERE msg_id=? AND kind='receipt_answer'", (msg.id,))
                    self.cache.db.commit()
        threading.Thread(target=run, daemon=True).start()
        self.status.setText(tr("Accusé de lecture envoyé à %s") % msg.receipt_request)

    def _suspect_check(self, msg):
        """Message de la boîte de réception qui ressemble à de l'hameçonnage : on demande s'il faut le mettre en spam (jamais d'action automatique)."""
        why = []
        try:
            if msg.folder == "inbox":
                cache = self.engine.cache
                known = any(c.get("source") == "manual" for c in cache.contacts_list((msg.sender_email or "").lower(), limit=5)
                            if (c.get("email") or "").lower() == (msg.sender_email or "").lower())
                trusted = (msg.sender_email or "").lower().strip() in (self.config.get("trusted_senders") or [])
                why = SU.should_ask(msg, cache.ai_get(msg.id, "analysis"), bool(cache.ai_get(msg.id, "suspect_ok")) or trusted, known)
        except Exception:
            why = []
        if why:
            self.suspect_label.setText(tr("⚠ Ce message semble suspect : %s. Voulez-vous le mettre en spam ?") % "; ".join(why))
        self.suspect_bar.setVisible(bool(why))

    def _suspect_to_spam(self):
        msg = getattr(self, "shown", None)
        self.suspect_bar.hide()
        if msg is not None:
            self.move_messages([msg], "spam")

    def _suspect_trust(self):
        msg = getattr(self, "shown", None)
        self.suspect_bar.hide()
        if msg is not None:
            self._trust_sender(msg)

    def _trust_sender(self, msg):
        """Mémorise « légitime » pour ce message ET pour cet expéditeur : la question n'est plus posée (ni après une relève, ni pour ses prochains messages)."""
        try:
            self.engine.cache.ai_set(msg.id, "suspect_ok", {"ok": True})
            em = (msg.sender_email or "").lower().strip()
            if em:
                ts = list(self.config.get("trusted_senders") or [])
                if em not in ts:
                    ts.append(em)
                    self.config["trusted_senders"] = ts
                    self.config.save()
        except Exception as e:                                       # choix non enregistré : dit au lieu de reposer la question sans raison
            from .. import activity as AC
            AC.LOG.add(AC.WARN, tr("Le choix « Je lui fais confiance » n'a pas pu être enregistré : %s") % str(e)[:80], msg.account)

    def _fill_images_menu(self, msg):
        m = self.images_menu
        m.clear()
        em, dom = IT.keys_for(msg.sender_email)
        m.addAction(tr("Charger les images cette fois")).triggered.connect(lambda _c=False: self._load_images())
        if em:
            m.addSeparator()
            m.addAction(tr("Toujours charger les images de %s") % em).triggered.connect(lambda _c=False, k=em: self._trust_images(k))
            m.addAction(tr("Toujours charger les images de %s") % dom).triggered.connect(lambda _c=False, k=dom: self._trust_images(k))

    def _trust_images(self, key):
        if IT.trust(self.config, key):
            self.status.setText(tr("Images toujours chargées pour %s (Réglages → Filtres pour revenir en arrière)") % key)
        self._load_images()

    def _load_images(self):
        self.load_images = True
        if getattr(self, "shown", None) is not None:
            self._show(self.shown)

    def _open_link(self, url):
        safe = safe_to_open(url)
        if safe:
            QDesktopServices.openUrl(QUrl(safe))

    # ------------------------------------------------------------ réseau (fil de fond)
    def _background(self, fn, tag=None):
        def work():
            try:
                res = (fn(), None)
            except Exception as e:                            # jamais d'exception dans le fil de fond
                res = (None, e)
            self.bridge.done.emit((tag, res))
        threading.Thread(target=work, daemon=True).start()

    def sync(self, quiet=False, only=None):
        if self._busy:
            return
        self._busy = True
        if not quiet:
            self.status.setText(tr("Synchronisation…"))
        self._background(lambda: (self.engine.flush(), AU.sync_and_route(self.engine, only=only), None), "sync")

    def run_bg(self, fn, cb):
        """Travail en fond puis cb(résultat, erreur) dans le fil de l'interface."""
        self._background(fn, cb)

    def _task_done(self, payload):
        tag, (res, err) = payload
        if callable(tag):
            tag(res, err)
            return
        if tag == "outbox":
            self._sending = False
            for kind, out, e in (res or []):
                if kind == "sent":
                    self.status.setText(tr("Message envoyé ✔") if e is None else "⚠ " + tr("Message envoyé, mais %s") % str(e))
                    if self.config.get("sound_send", True):
                        from .. import sysdeps
                        sysdeps.play("sent")
                elif kind == "retry":
                    self.status.setText(tr("Hors ligne : message conservé, nouvel essai automatique."))
                else:
                    self.status.setText(tr("Échec de l'envoi : %s") % str(e)[:90])
                    self.compose(account_id=out.account, to=out.to, cc=out.cc, bcc=out.bcc, subject=out.subject, body_html=out.html, raw=True,
                                 in_reply_to=out.in_reply_to, references=out.references, attachments=out.attachments)
            if err:
                self.status.setText("⚠ " + str(err)[:120])
            self.reload()
            return
        if tag == "folders":
            if res:
                self._build_sidebar(self.view_key)
            return
        if tag in ("move", "ops"):
            errs = [str(err)] if err else (list(res[0]) if tag == "move" and res else list(res[1]) if res else [])
            if errs:
                self.status.setText("⚠ " + errs[0][:120])
            self.reload()
            return
        if tag != "sync":
            return
        self._busy = False
        if self._push_pending:
            self._push_pending = False
            self._push_timer.start(100)
        errors = [str(err)] if err else list(res[1][1])
        offline = bool(res and res[0] and res[0][2])
        fresh = 0 if err else int(res[1][0] or 0)
        self.status.setText(("⚠ " + errors[0][:110] + ("  (+%d)" % (len(errors) - 1) if len(errors) > 1 else "")) if errors else (self.offline_text(offline) or tr("Synchronisé à ") + time.strftime("%H:%M")))
        self.reload()
        self._update_counts()
        self.p2p_footer()
        self.notify_new_mail(fresh if getattr(self, "_synced_once", False) else 0)
        self.notify_receipts()
        self._synced_once = True
        self.check_followups()
        self.after_sync_pins()                               # mémorise si le serveur garde les épingles ; envoie une fois les épingles locales
        self.absence_after_sync()
        self.run_bg(self.engine.refresh_folder_counts, lambda r, e: r and not e and self._update_counts())      # chiffres des dossiers : après coup, sans retenir le relevé suivant
        self.ai_after_sync()                                 # pastilles des dossiers de rangement (non lus annoncés par le serveur)


def _keyring_hint():
    """Le mot de passe des comptes vit dans le trousseau du système : sans le module « keyring » (venv isolé), la connexion échoue."""
    try:
        import keyring  # noqa: F401
    except Exception:
        sys.stderr.write("MintMail : module « keyring » absent de cet environnement Python — les mots de passe enregistrés (trousseau) "
                         "sont introuvables. Installez-le : pip install keyring (ou recréez le venv avec --system-site-packages).\n")


def _hard_exit(code=0):
    """Termine le processus tout de suite (après avoir vidé les sorties) : sous macOS, un fil de fond ou QtWebEngine peut empêcher la fermeture."""
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    if os.environ.get("MINTMAIL_NO_HARD_EXIT") == "1":     # tests
        return
    os._exit(int(code or 0))


def _force_exit_soon(win, delay=2.5):
    """Dernier filet : si la fermeture propre traîne (Cmd+Q, Quitter du Dock…), le processus est terminé de force après `delay` secondes."""
    import threading
    try:
        win.engine.stop_push()
        if win.sync_engine is not None:
            win.sync_engine.signal(bye=True)                        # les autres machines reprennent la veille tout de suite
    except Exception:
        pass
    t = threading.Timer(delay, _hard_exit)
    t.daemon = True
    t.start()


def _qt_language(app):
    """Textes fournis par Qt (Couper, Copier, Coller, boutons Oui / Non…) dans la langue de MintMail."""
    from PySide6.QtCore import QLibraryInfo, QTranslator
    from .. import i18n
    t = QTranslator(app)
    if t.load("qtbase_" + i18n.current(), QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(t)


def run(argv=None):
    _keyring_hint()
    app = QApplication.instance() or QApplication(list(argv if argv is not None else sys.argv))
    _qt_language(app)
    from . import ui_svg
    ui_svg.install()                                      # rendu des logos SVG des signatures (sans QtSvg : simplement non affichés)
    if os.environ.get("MINTMAIL_QT_TRACE") == "1":         # diagnostic : affiche la pile Python à l'origine d'un message Qt (ex. « No file name specified »)
        import traceback
        from PySide6.QtCore import qInstallMessageHandler
        qInstallMessageHandler(lambda mode, ctx, msg: (sys.stderr.write("Qt : %s\n" % msg), traceback.print_stack(limit=12, file=sys.stderr)))
    app.setApplicationName("mintmail")                    # = StartupWMClass du lanceur : bonne icône dans la barre des tâches (X11)
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName(AI.DESKTOP_ID)                  # idem sous Wayland
    app.setWindowIcon(AI.load())
    from .. import backup as BK
    from ..store import CONFIG_DIR
    restored = BK.apply_pending(CONFIG_DIR, DATA_DIR, __version__)   # restauration demandée à la session précédente : AVANT d'ouvrir base et réglages
    failures = BK.note_start(DATA_DIR)                     # démarrages précédents jamais arrivés « au calme » (3 de suite → mode sans échec)
    safe = "--safe-mode" in (argv if argv is not None else sys.argv) or BK.should_start_safe(failures)
    fixed = BK.repair(CONFIG_DIR, DATA_DIR) if safe or failures else []     # base ou configuration illisible : mise de côté, jamais supprimée
    cfg = Config()
    if safe:
        BK.apply_safe(cfg)
    win = MainWindow(config=cfg)
    win.show()
    if safe or fixed:
        QTimer.singleShot(600, lambda: QMessageBox.information(win, tr("Mode sans échec"), BK.safe_message(safe, fixed)))
    if restored:
        QTimer.singleShot(700, lambda: (QMessageBox.warning(win, APP_NAME, tr("La restauration a échoué : %s") % restored["error"]) if restored.get("error")
                                        else QMessageBox.information(win, APP_NAME, tr("Sauvegarde du %s restaurée.") % (restored.get("date") or "?"))))
    QTimer.singleShot(0, lambda: QD.end_start(QD.start_marker(str(DATA_DIR))))       # la fenêtre est arrivée jusqu'à l'écran : le démarrage a réussi
    QTimer.singleShot(8000, lambda: BK.note_ok(DATA_DIR))  # …et tient plus de 8 s : le compteur de démarrages ratés repart à zéro
    app.aboutToQuit.connect(lambda: _force_exit_soon(win))
    code = app.exec()
    _hard_exit(code)                                       # sortie nette et immédiate : fils de fond, QtWebEngine ou IDLE ne doivent jamais retenir le programme (surtout sous macOS)
    return code
