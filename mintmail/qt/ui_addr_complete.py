"""Auto-complétion des destinataires (À / Cc / Cci) : cherche à chaque frappe dans le carnet ET dans tous les expéditeurs / destinataires déjà vus,
par nom, adresse ou société (sans accents ni casse), et ne remplace que l'adresse en cours de saisie (plusieurs destinataires séparés par des virgules)."""
from PySide6.QtCore import QModelIndex, QStringListModel, Qt, QTimer
from PySide6.QtWidgets import QCompleter

from .. import contacts as CT


class AddressCompleter(QCompleter):
    def __init__(self, edit, cache):
        super().__init__(QStringListModel([], edit), edit)
        self.edit, self.cache = edit, cache
        self._rows = []                                   # [(texte affiché, entrée à insérer)]
        self._head = ""
        self._tail = ""
        self.setCaseSensitivity(Qt.CaseInsensitive)
        self.setFilterMode(Qt.MatchContains)
        self.setCompletionMode(QCompleter.PopupCompletion)
        self.setMaxVisibleItems(8)
        self.setWidget(edit)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self.refresh)
        edit.textEdited.connect(lambda _t: self._timer.start())
        # le choix est appliqué ici, sans compter sur la mécanique interne de QCompleter (qui, avec un préfixe vide, laissait parfois le clic sans effet)
        self.activated[QModelIndex].connect(self._pick)
        self.popup().clicked.connect(self._pick)

    def refresh(self):
        text, pos = self.edit.text(), self.edit.cursorPosition()
        tok = CT.current_token(text, pos)
        s, _e = CT.token_bounds(text, pos)
        self._head = text[:s]
        self._tail = text[CT.token_bounds(text, pos)[1]:]
        if len(tok.strip()) < 1:
            self.popup().hide()
            return
        self._rows = []
        for name, email, org in self.cache.contact_search(tok, 10):
            entry = CT.format_entry(name, email)
            self._rows.append((entry, entry))                  # le texte affiché EST l'adresse à insérer : plus de « · société » qui pourrait finir dans le champ
        self.model().setStringList([r[0] for r in self._rows])
        # le filtrage de Qt (contient la saisie) est contourné : les propositions sont déjà filtrées sans accents ni casse, et peuvent venir de la société
        self.setCompletionPrefix("")
        if self._rows:
            self.complete()
        else:
            self.popup().hide()

    def _entry_for(self, index):
        row = index.row()
        if 0 <= row < len(self._rows):
            label = index.data()
            if label is None or self._rows[row][0] == label:
                return self._rows[row][1]
            for lab, ent in self._rows:                  # la vue peut renvoyer une ligne filtrée : on retrouve l'entrée par son texte
                if lab == label:
                    return ent
            return self._rows[row][1]
        return ""

    def _compose(self, entry):
        tail = self._tail.lstrip(" ,;")
        new = self._head + entry + ", " + tail
        return new, len(self._head + entry + ", ")

    def _pick(self, index):
        if not isinstance(index, QModelIndex) or not index.isValid():
            return
        entry = self._entry_for(index)
        if not entry:
            return
        new, cur = self._compose(entry)

        def apply():                                      # après la mécanique interne de QCompleter, qui écrit aussi dans le champ : c'est notre texte qui reste
            self.edit.setText(new)
            self.edit.setCursorPosition(cur)
        apply()
        QTimer.singleShot(0, apply)
        self.popup().hide()

    def pathFromIndex(self, index):
        entry = self._entry_for(index)
        return self._compose(entry)[0] if entry else self.edit.text()

    def splitPath(self, path):
        return [""]                                     # préfixe vide : toutes les propositions fournies restent affichées
