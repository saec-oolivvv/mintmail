"""« Classer » : tri sur le serveur, dossiers créés, prochains messages rangés mais toujours visibles dans « Non lus »."""
import datetime
import os
import re
import tempfile
import time

import testenv  # noqa: F401
from mintmail.backend import IMAPBackend, utf7_decode
from mintmail.models import Message
from mintmail.qt import automation as AU
from mintmail.qt import filing as F
from mintmail.qt import viewmodel as V
from mintmail.store import Cache, Config

ACC = {"id": "acc", "email": "me@x.be", "imap_host": "h", "smtp_host": "h", "has_password": True}


class Server:
    """Serveur IMAP en mémoire : recherche « contient » (comme les vrais), déplacement, création de dossiers."""
    capabilities = ("IMAP4REV1", "MOVE", "UIDPLUS")

    def __init__(self):
        self.boxes, self.next, self.sel, self.created = {"INBOX": {}, "Archive": {}, "Trash": {}, "Spam": {}}, 1, None, []

    def put(self, box, frm, subject="Bonjour", date="Fri, 25 Dec 2026 10:00:00 +0100", seen=False, mid=None):
        u = self.next
        self.next += 1
        raw = "From: %s\r\nTo: me@x.be\r\nSubject: %s\r\nMessage-ID: %s\r\nDate: %s\r\n\r\nCorps\r\n" % (frm, subject, mid or "<m%d@x>" % u, date)
        self.boxes[box][u] = [{"\\Seen"} if seen else set(), raw.encode()]
        return u

    def noop(self): return "OK", []
    def logout(self): pass

    def list(self):
        sp = {"Archive": "\\Archive", "Trash": "\\Trash", "Spam": "\\Junk"}
        return "OK", [('(\\HasNoChildren %s) "/" "%s"' % (sp.get(b, ""), b)).encode() for b in self.boxes]

    def select(self, name, readonly=False):
        self.sel = name.strip('"')
        return ("OK", [b"1"]) if self.sel in self.boxes else ("NO", [b"no such mailbox"])

    def create(self, name):
        self.created.append(name.strip('"'))
        self.boxes[name.strip('"')] = {}
        return "OK", []

    def status(self, name, _what):
        b = self.boxes[name.strip('"')]
        return "OK", [("%s (MESSAGES %d UNSEEN %d UIDNEXT %d)" % (name, len(b), sum("\\Seen" not in f for f, _r in b.values()), self.next)).encode()]

    def uid(self, cmd, *a):
        box = self.boxes[self.sel]
        if cmd == "SEARCH":
            a = [x.decode() if isinstance(x, bytes) else x for x in a if x]
            hits = set(box)
            for i, k in enumerate(a):
                val = a[i + 1].strip('"').lower() if i + 1 < len(a) else ""
                head = lambda u, h: (re.search(r"(?im)^%s: (.*)$" % h, box[u][1].decode()) or [None, ""])[1].lower()
                if k == "FROM": hits = {u for u in hits if val in head(u, "From")}
                elif k == "SUBJECT": hits = {u for u in hits if val in head(u, "Subject")}
                elif k == "HEADER": hits = {u for u in hits if a[i + 2].strip('"').lower() in head(u, "Message-ID")}
                elif k == "UNSEEN": hits = {u for u in hits if "\\Seen" not in box[u][0]}
            return "OK", [" ".join(map(str, sorted(hits))).encode()]
        uids = [int(u) for u in a[0].split(",") if int(u) in box]
        if cmd == "MOVE":
            for u in uids:
                n = self.next
                self.next += 1
                self.boxes[a[1].strip('"')][n] = box.pop(u)
        elif cmd == "STORE":
            for u in uids:
                (box[u][0].add if a[1].startswith("+") else box[u][0].discard)(a[2].strip("()"))
        elif cmd == "FETCH" and "BODY" in a[1]:
            return "OK", [x for u in uids for x in ((('1 (UID %d INTERNALDATE "25-Dec-2026 10:00:00 +0100" FLAGS (%s) BODY[] {9}' % (u, " ".join(box[u][0]))).encode(), box[u][1]), b")")]
        elif cmd == "FETCH":
            return "OK", [("1 (UID %d FLAGS (%s))" % (u, " ".join(box[u][0]))).encode() for u in uids]
        return "OK", []


def world():
    cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
    cfg["accounts"] = [dict(ACC)]
    eng = V.Engine(cfg, Cache(os.path.join(tempfile.mkdtemp(), "c.db")))
    srv, be = Server(), IMAPBackend(dict(ACC), "pw")
    be._connect = lambda: srv
    eng._backends["acc"] = be
    eng.refresh_folders()
    return eng, srv


def test_everything_from_a_sender_moves_even_what_was_never_downloaded():
    eng, srv = world()
    for i in range(90):
        srv.put("INBOX", "Anna Petit <anna@exemple.be>", "Lettre %d" % i, seen=i % 2 == 0)
    srv.put("INBOX", "Joanna <joanna@exemple.be>")                             # contient « anna@exemple.be » : ne doit PAS bouger
    srv.put("INBOX", "Faux <x@y.be>", "anna@exemple.be vous écrit")
    srv.put("Archive", "anna@exemple.be")
    eng.sync(folders=("inbox",))
    m = next(x for x in eng.cache.query("inbox") if x.sender_email == "anna@exemple.be")
    path = F.suggest(eng, "sender", m)
    assert path == "Anna Petit" and not F.exists(eng, "acc", path)
    job = F.Job("acc", "sender", "anna@exemple.be", path)
    assert F.count(eng, job) == 90 and F.count(eng, job._replace(archive=True)) == 91 and srv.created == []      # compter ne change rien
    res = F.run(eng, job)
    assert res["moved"] == 90 and srv.created == ["Anna Petit"] and len(srv.boxes["Anna Petit"]) == 90 and len(srv.boxes["INBOX"]) == 2 and len(srv.boxes["Archive"]) == 1
    assert sum("\\Seen" not in f for f, _r in srv.boxes["Anna Petit"].values()) == 45                            # l'état lu / non lu est gardé
    assert {x.sender_email for x in eng.cache.query("inbox")} == {"joanna@exemple.be", "x@y.be"}
    assert len([x for x in eng.cache.query("unread") if x.folder == "f:Anna Petit"]) == 45                       # et tous restent dans « Non lus »
    assert F.exists(eng, "acc", "anna petit") and F.run(eng, job)["moved"] == 0 and srv.created == ["Anna Petit"]   # refaire : rien en double
    assert len(eng.config["rules"]) == 1 and "90 messages" in F.result_text(res)


def test_next_messages_are_filed_and_always_stay_in_unread():
    eng, srv = world()
    srv.put("INBOX", "Shop <promo@boutique.be>")
    eng.sync(folders=("inbox",))
    eng.config["rules"] = [{"field": "from", "text": "boutique", "action": "read"}]                              # une règle ancienne le marquerait lu
    F.run(eng, F.Job("acc", "sender", "promo@boutique.be", "Achats › Boutique"))
    assert srv.created == ["Achats", "Achats/Boutique"]
    srv.put("INBOX", "Shop <promo@boutique.be>", "Votre commande")
    srv.put("INBOX", "Ami <ami@y.be>", "Salut")
    fresh, errors, _done = AU.sync_and_route(eng)
    assert errors == [] and fresh == 2                                                                           # l'alerte compte aussi le message classé
    un = {x.subject: x.folder for x in eng.cache.query("unread")}
    assert un["Votre commande"] == "f:Achats/Boutique" and un["Salut"] == "inbox"
    assert any(b"Votre commande" in r and "\\Seen" not in f for f, r in srv.boxes["Achats/Boutique"].values())   # non lu sur le serveur aussi
    # dossier supprimé ailleurs : recréé, rien n'est perdu
    del srv.boxes["Achats/Boutique"]
    eng.refresh_folders()
    srv.put("INBOX", "Shop <promo@boutique.be>", "Deuxième")
    AU.sync_and_route(eng)
    assert "Deuxième" in {x.subject for x in eng.cache.query("unread")} and "Achats/Boutique" in srv.boxes


def test_a_message_never_vanishes_when_the_reread_fails():
    eng, srv = world()
    srv.put("INBOX", "Shop <promo@boutique.be>", "Important")
    srv.create("Achats")
    eng.refresh_folders()
    eng.config["rules"] = [F.rule_of(F.Job("acc", "sender", "promo@boutique.be", "Achats"))]
    orig = eng.sync
    eng.sync = lambda folders=(), **k: orig(folders=folders, **k) if folders == ("inbox", "sent") else (0, ["réseau coupé"])
    AU.sync_and_route(eng)
    assert "Important" in {x.subject for x in eng.cache.query("unread")}


def test_domain_subject_thread_and_subfolders():
    eng, srv = world()
    for d, who in (("Mon, 05 Jan 2026 10:00:00 +0100", "A <a@news.exemple.be>"), ("Tue, 03 Feb 2026 10:00:00 +0100", "B <b@exemple.be>"), ("Wed, 10 Dec 2025 10:00:00 +0100", "B <b@exemple.be>"),
                   ("Wed, 10 Dec 2025 10:00:00 +0100", "C <c@pasexemple.be>")):
        srv.put("INBOX", who, "Facture n° 12", d)
    eng.sync(folders=("inbox",))
    m = next(x for x in eng.cache.query("inbox") if x.sender_email == "b@exemple.be")
    assert F.suggest(eng, "domain", m) == "Exemple" and F.text_for("domain", m) == "@exemple.be"
    F.run(eng, F.Job("acc", "domain", "@exemple.be", "Exemple", split="year"))
    assert {k: len(v) for k, v in srv.boxes.items() if k.startswith("Exemple")} == {"Exemple": 0, "Exemple/2025": 1, "Exemple/2026": 2} and len(srv.boxes["INBOX"]) == 1
    srv.put("INBOX", "Z <z@exemple.be>", "Neuf", "Fri, 01 Jan 2027 09:00:00 +0100")
    AU.sync_and_route(eng)
    assert len(srv.boxes["Exemple/2027"]) == 1                                                                   # nouvelle année : sous-dossier créé tout seul
    F.run(eng, F.Job("acc", "subject", "facture n° 12", "Compta", split="month"))
    assert [k for k in srv.boxes if k.startswith("Compta/")] == ["Compta/2025-12"]
    a = srv.put("INBOX", "Q <q@z.be>", "Projet", mid="<fil1@z>")
    srv.put("INBOX", "Q <q@z.be>", "Autre sujet", mid="<seul@z>")
    eng.sync(folders=("inbox",))
    t = next(x for x in eng.cache.query("inbox") if x.message_id == "<fil1@z>")
    n = len(eng.config["rules"])
    res = F.run(eng, F.Job("acc", "thread", F.text_for("thread", t), "Projets"))
    assert res["moved"] == 1 and not res["rule"] and len(eng.config["rules"]) == n and a not in srv.boxes["INBOX"]


def test_rules_are_exact_replaced_not_piled_up_and_shared():
    from mintmail import syncdata as SD
    eng, _srv = world()
    j = F.Job("acc", "sender", "anna@exemple.be", "Anna")
    F.set_rule(eng, j)
    F.set_rule(eng, j._replace(folder="Famille", split="year"))
    r, = eng.config["rules"]
    assert r["folder"] == "Famille" and r["split"] == "year" and SD.valid("rule:x", r) if hasattr(SD, "valid") else r["folder"] == "Famille"
    mk = lambda e, s="": Message(id=e, account="acc", sender_email=e, subject=s)
    assert AU.rule_match(r, mk("Anna@Exemple.be")) and not AU.rule_match(r, mk("joanna@exemple.be"))
    d = F.rule_of(F.Job("acc", "domain", "@exemple.be", "X"))
    assert AU.rule_match(d, mk("z@exemple.be")) and AU.rule_match(d, mk("z@news.exemple.be")) and not AU.rule_match(d, mk("z@pasexemple.be"))
    assert F.clean_path(" Clients / Dupont ") == "Clients › Dupont" == F.clean_path("Clients›Dupont") and F.clean_path(" / ") == ""
    assert F.sub_name("month", datetime.date(2026, 3, 9)) == "2026-03" and F.sub_name("sender", None, "A/B") and "/" not in F.sub_name("sender", None, "A/B")
    assert [k for k, _l in F.kinds(mk("x@gmail.com"))] == ["sender", "subject", "thread"]                         # jamais « tout gmail.com »


def test_accents_in_folder_names_survive():
    eng, srv = world()
    srv.put("INBOX", "Élodie <elodie@exemple.be>")
    eng.sync(folders=("inbox",))
    F.run(eng, F.Job("acc", "sender", "elodie@exemple.be", "Élodie Müller"))
    assert [utf7_decode(x) for x in srv.created] == ["Élodie Müller"] and len(srv.boxes[srv.created[0]]) == 1


def test_menu_dialog_and_banner():
    from mintmail.qt import menus as MN
    m = Message(id="1", account="acc", sender_name="Anna", sender_email="anna@exemple.be", subject="Re: Devis", message_id="<1@x>", thread_id="t1", date=time.time())
    keys = set(MN.flat_keys(MN.quick_menu(m)))
    assert {"file:sender", "file:domain", "file:subject", "file:thread", "from_all", "settings:filters"} <= keys
    assert "file:domain" not in MN.flat_keys(MN.quick_menu(Message(id="2", account="acc", sender_email="a@gmail.com")))
    try:
        from PySide6.QtWidgets import QApplication
    except Exception:
        return
    global _app
    _app = QApplication.instance() or QApplication([])
    os.environ["MINTMAIL_QT_NO_WEBENGINE"] = "1"
    from mintmail.qt.ui_filing import FilingDialog
    from mintmail.qt.window import MainWindow
    w = MainWindow(Config(os.path.join(tempfile.mkdtemp(), "c.json")), Cache(os.path.join(tempfile.mkdtemp(), "c.db")))
    eng, srv = world()
    for _ in range(3):
        srv.put("INBOX", "Anna <anna@exemple.be>")
    w.engine = eng
    d, jobs = FilingDialog(w, m), []
    d.accepted_job.connect(jobs.append)
    end = time.time() + 6
    while time.time() < end and "3" not in d.count.text():
        _app.processEvents()
        time.sleep(0.01)
    assert "3 messages" in d.count.text() and "créé" in d.state.text() and d.go.isEnabled()
    d.folder.setEditText("  ")
    assert not d.go.isEnabled()
    d.folder.setEditText("Clients / Anna")
    d.split.setCurrentIndex(d.split.findData("year"))
    d._go()
    assert jobs == [F.Job("acc", "sender", "anna@exemple.be", "Clients › Anna", "year", True, False, True)]
    d2 = FilingDialog(w, m, "thread")
    assert d2.future.isHidden() and not d2.job().future and not d2.grab().isNull()
    w.config["layout"], w.view_key = "list", "unread"
    w.engine = V.Engine(w.config, w.cache)
    w.reload()
    assert not w.hero.isHidden()                                                                                 # bandeau aussi dans « Non lus »
    w.view_key = "archive"
    w.reload()
    assert w.hero.isHidden()
