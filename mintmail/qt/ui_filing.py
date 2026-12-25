"""Fenêtre « Classer les messages » : quoi, où, comment ; le nombre de messages concernés s'affiche avant de valider. La logique est dans filing.py."""
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QCompleter, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from ..i18n import tr
from . import filing as F
from . import ui_icons as UI
from .ui_widgets import AvatarWidget


class _Sig(QObject):
    counted = Signal(int, object, object)                   # (jeton, nombre, erreur)


class FilingDialog(QDialog):
    accepted_job = Signal(object)

    def __init__(self, main, msg, kind="sender"):
        super().__init__(main)
        self.main, self.engine, self.msg = main, main.engine, msg
        self.setWindowTitle(tr("Classer les messages"))
        self.setMinimumWidth(580)
        t = main.t
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(14)
        head = QHBoxLayout()
        head.setSpacing(14)
        av = AvatarWidget(t, 44)
        av.set_sender(msg.sender_name, msg.sender_email)
        who = QLabel("<div style='font-size:17px;font-weight:700'>%s</div><div style='color:%s'>%s</div>" % (self._esc(msg.sender_name or msg.sender_email), t["dim"], self._esc(msg.sender_email)))
        head.addWidget(av)
        head.addWidget(who, 1)
        lay.addLayout(head)

        card = QFrame()
        card.setObjectName("settingscard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(8)
        self.kind = QComboBox()
        for k, label in F.kinds(msg):
            self.kind.addItem(label, k)
        self.words = QLineEdit(F.text_for("subject", msg))
        self.words.setPlaceholderText(tr("Mots à chercher dans l'objet"))
        self.folder = QComboBox()
        self.folder.setEditable(True)
        self.folder.setInsertPolicy(QComboBox.NoInsert)
        self.folder.addItems(F.paths(self.engine, msg.account))
        self.folder.completer().setFilterMode(Qt.MatchContains)
        self.folder.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.state = QLabel()
        self.state.setObjectName("dim")
        self.split = QComboBox()
        for label, w in ((tr("Quels messages"), self.kind), (None, self.words), (tr("Dans quel dossier"), self.folder), (None, self.state), (tr("Comment les ranger"), self.split)):
            if label:
                cap = QLabel(label)
                cap.setStyleSheet("font-weight: 600;")
                cl.addSpacing(4)
                cl.addWidget(cap)
            if w is not self.state:
                w.setMinimumHeight(38)
            cl.addWidget(w)
        lay.addWidget(card)

        self.past = QCheckBox(tr("Classer ceux déjà reçus (boîte de réception)"))
        self.archive = QCheckBox(tr("… et ceux des archives"))
        self.future = QCheckBox(tr("Classer aussi les prochains, automatiquement"))
        self.past.setChecked(True)
        self.future.setChecked(True)
        for w in (self.past, self.archive, self.future):
            lay.addWidget(w)
        self.promise = QLabel(tr("Un nouveau message non lu reste toujours visible dans « Non lus », même classé dans un dossier, avec l'alerte habituelle."))
        self.promise.setObjectName("dim")
        self.promise.setWordWrap(True)
        lay.addWidget(self.promise)
        self.count = QLabel()
        self.count.setStyleSheet("font-weight: 700;")
        row = QHBoxLayout()
        row.addWidget(self.count, 1)
        cancel = QPushButton(tr("Annuler"))
        cancel.clicked.connect(self.reject)
        self.go = QPushButton("  " + tr("Classer"))
        self.go.setObjectName("primary")
        self.go.setIcon(UI.icon("archive", t["on"], size=16))
        self.go.setDefault(True)
        self.go.clicked.connect(self._go)
        row.addWidget(cancel)
        row.addWidget(self.go)
        lay.addLayout(row)

        self._token, self.sig = 0, _Sig()
        self.sig.counted.connect(self._counted)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._ask_count)
        self.kind.currentIndexChanged.connect(self._kind_changed)
        self.words.textChanged.connect(lambda _t: self._recount())
        self.folder.editTextChanged.connect(lambda _t: self._folder_state())
        for w in (self.past, self.archive):
            w.toggled.connect(lambda _v: self._recount())
        self.future.toggled.connect(lambda _v: self._folder_state())
        i = self.kind.findData(kind)
        self.kind.setCurrentIndex(max(0, i))
        self._kind_changed()

    @staticmethod
    def _esc(x):
        return (x or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def _kind_changed(self, _i=0):
        k = self.kind.currentData()
        self.words.setVisible(k == "subject")
        keep = self.split.currentData()
        self.split.clear()
        for key, label in F.splits(k):
            self.split.addItem(label, key)
        self.split.setCurrentIndex(max(0, self.split.findData(keep)))
        self.folder.setEditText(F.suggest(self.engine, k, self.msg))
        self.future.setVisible(k != "thread")                # une conversation finie n'a pas de « prochains » à reconnaître
        self.promise.setVisible(k != "thread")
        self._recount()

    def job(self) -> F.Job:
        k = self.kind.currentData()
        text = self.words.text().strip() if k == "subject" else F.text_for(k, self.msg)
        return F.Job(self.msg.account, k, text, F.clean_path(self.folder.currentText()), self.split.currentData() or "none", self.past.isChecked(), self.archive.isChecked(),
                     self.future.isChecked() and k != "thread")

    def _folder_state(self):
        j = self.job()
        if not j.folder:
            self.state.setText(tr("Donnez un nom au dossier."))
        elif F.exists(self.engine, j.aid, j.folder):
            self.state.setText("✔ " + tr("Dossier existant"))
        else:
            self.state.setText("＋ " + tr("Nouveau dossier « %s » : il sera créé") % j.folder)
        self.go.setEnabled(bool(j.folder and j.text and (F.sources(j) or j.future)))

    def _recount(self):
        self._token += 1
        self._folder_state()
        self.count.setText(tr("Comptage…") if F.sources(self.job()) else "")
        self._timer.start(450)

    def _ask_count(self):
        import threading
        j, token, sig = self.job(), self._token, self.sig
        if not F.sources(j) or not j.text:
            self.count.setText("")
            return

        def work():
            try:
                res = (token, F.count(self.engine, j), None)
            except Exception as e:
                res = (token, None, e)
            try:
                sig.counted.emit(*res)
            except RuntimeError:                             # fenêtre fermée entre-temps
                pass
        threading.Thread(target=work, daemon=True).start()

    def _counted(self, token, n, err):
        if token != self._token:
            return                                           # réponse à une question déjà remplacée
        self.count.setText("⚠ " + str(err)[:80] if err else tr("Aucun message à classer pour l'instant") if not n else tr("1 message à classer") if n == 1 else tr("%d messages à classer") % n)

    def _go(self):
        j = self.job()
        self.accept()
        self.accepted_job.emit(j)
