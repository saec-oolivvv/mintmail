"""Suppression fiable : capacités relues après connexion, effacement contrôlé, messages marqués supprimés ignorés, rejeu sans faux
refus, suppression définitive juste après un déplacement, file d'actions jamais exécutée deux fois."""
import imaplib
import os
import tempfile
import threading
import time

import testenv  # noqa: F401
from mintmail import backend as B
from mintmail.backend import IMAPBackend, BackendError
from mintmail.models import Message
from mintmail.store import Cache, Config

ACC = {"id": "acc", "email": "me@x.be", "imap_host": "h", "imap_port": 993, "smtp_host": "h", "smtp_port": 587}


class Fake:
    """Serveur IMAP minimal et scriptable : `left` = UID encore présents (et non supprimés) par dossier."""

    def __init__(self, log, caps=("IMAP4REV1", "MOVE", "UIDPLUS"), move_ok=True, left=None, header_hits=None, expunge_ok=True):
        self.log, self.capabilities, self.move_ok, self.expunge_ok = log, caps, move_ok, expunge_ok
        self.left = left if left is not None else {}
        self.header_hits = header_hits or {}
        self.sel = None

    def noop(self):
        return "OK", []

    def logout(self):
        pass

    def select(self, name, readonly=False):
        self.sel = name.strip('"')
        self.log.append(("select", self.sel, readonly))
        return "OK", [b"1"]

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren) "/" "Deleted Messages"', b'(\\HasNoChildren) "/" "Archive"']

    def expunge(self):
        self.log.append(("EXPUNGE-ALL",))
        return ("OK", []) if self.expunge_ok else ("NO", [b"expunge refused"])

    def uid(self, cmd, *a):
        self.log.append((cmd,) + a)
        if cmd == "MOVE":
            return ("OK", []) if self.move_ok else ("NO", [b"No such message"])
        if cmd == "EXPUNGE":
            return ("OK", []) if self.expunge_ok else ("NO", [b"refused"])
        if cmd == "SEARCH":
            if "HEADER" in a:
                return "OK", [self.header_hits.get(self.sel, "").encode()]
            if "UID" in a:
                return "OK", [" ".join(str(u) for u in sorted(self.left.get(self.sel, ()))).encode()]
            return "OK", [b"1 2 3"]
        return "OK", []


def backend(log, **kw):
    be = IMAPBackend(dict(ACC), "pw")
    be.made = []

    def connect():
        be.made.append(Fake(log, **kw))
        return be.made[-1]
    be._connect = connect
    return be


def msg(uid, folder="INBOX", **extra):
    m = Message(id="acc|%s|%d" % (folder, uid), account="acc", uid=uid, real_folder=folder)
    for k, v in extra.items():
        setattr(m, k, v)
    return m


def _engine():
    from mintmail.qt import viewmodel as V
    cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
    cfg.data["accounts"] = [dict(ACC)]
    cache = Cache(os.path.join(tempfile.mkdtemp(), "c.db"))
    return V.Engine(cfg, cache), cache


def test_capabilities_are_reread_after_login():
    class PreLogin:
        capabilities = ("IMAP4REV1", "AUTH=PLAIN")          # avant connexion : ni MOVE ni UIDPLUS (Gmail, Outlook, Dovecot, iCloud)

        def __init__(self, *a, **k):
            pass

        def login(self, user, pw):
            return "OK", [b"logged in"]                   # imaplib < 3.14 : la liste n'est pas relue ici

        def capability(self):
            return "OK", [b"IMAP4rev1 MOVE UIDPLUS IDLE"]
    real = imaplib.IMAP4_SSL
    imaplib.IMAP4_SSL = PreLogin
    try:
        imap = IMAPBackend(dict(ACC), "pw")._connect_raw("pw")
    finally:
        imaplib.IMAP4_SSL = real
    assert "MOVE" in imap.capabilities and "UIDPLUS" in imap.capabilities


def test_expunge_refusal_is_an_error():
    f = Fake([], caps=("IMAP4REV1",), expunge_ok=False)
    try:
        B._expunge(f, "4")
    except BackendError:
        return
    raise AssertionError("un effacement refusé doit lever une erreur")


def test_sync_ignores_messages_marked_deleted():
    log = []
    backend(log).sync("inbox", {}, limit=10)
    searches = [e for e in log if e[0] == "SEARCH"]
    assert searches and all("UNDELETED" in e for e in searches), searches


def test_replayed_move_already_done_is_not_a_failure():
    log = []
    be = backend(log, move_ok=False, left={"INBOX": set()})           # MOVE refusé car les messages sont déjà partis (rejeu)
    be.move_many([msg(4), msg(5)], "archive")                         # ne lève rien
    assert not any(e[0] == "STORE" for e in log)                      # et n'efface rien


def test_refused_move_with_messages_still_there_is_an_error():
    be = backend([], move_ok=False, left={"INBOX": {4}})
    try:
        be.move_many([msg(4)], "archive")
    except BackendError:
        return
    raise AssertionError("un vrai refus doit rester une erreur")


def test_trash_found_by_name_deleted_messages():
    log = []
    backend(log).move_many([msg(7)], "trash")
    assert ("MOVE", "7", '"Deleted Messages"') in log                  # iCloud : « Deleted Messages », jamais d'effacement définitif par erreur
    assert not any(e[0] == "STORE" for e in log)


def test_delete_forever_right_after_move_reaches_the_moved_copy():
    log = []
    be = backend(log, header_hits={"Deleted Messages": "42"})
    be.delete_many([msg(9, moved_to="trash", message_id="<abc@x.be>")])   # encore l'ancien UID de la boîte de réception
    assert ("SEARCH", None, "HEADER", "MESSAGE-ID", '"<abc@x.be>"', "UNDELETED") in log
    assert ("STORE", "42", "+FLAGS", "(\\Deleted)") in log             # la copie arrivée dans la Corbeille est bien supprimée


def test_delete_forever_ignores_malformed_message_id():
    log = []
    backend(log).delete_many([msg(9, moved_to="trash", message_id='x" OR ALL')])
    assert not any(e[0] == "SEARCH" for e in log)


def test_queued_delete_carries_move_hint():
    eng, cache = _engine()
    m = Message(id="acc|INBOX|9", account="acc", uid=9, real_folder="INBOX", folder="trash", message_id="<abc@x.be>")
    eng.mark_gone([m.id])                                              # vient d'être déplacé ici (Corbeille)
    eng.delete_forever([m])
    item = cache.ops_pending()[-1]["payload"]["items"][0]
    assert item["moved"] == "trash" and item["mid"] == "<abc@x.be>"


def test_engine_flush_and_run_ops_never_send_an_action_twice():
    eng, cache = _engine()
    sent = []

    def slow_exec(op):
        sent.append(op["id"])
        time.sleep(0.2)
    eng._op_exec = slow_exec
    eng.op_enqueue("delete", [Message(id="acc|INBOX|1", account="acc", uid=1, real_folder="INBOX")])
    t1 = threading.Thread(target=eng.flush)
    t2 = threading.Thread(target=lambda: eng.run_ops([]))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert len(sent) == 1, sent


def test_message_already_in_destination_is_never_erased():
    log = []
    be = backend(log)
    be.move_many([msg(3, folder="Deleted Messages"), msg(8)], "trash")    # sélection mixte : un message est déjà dans la Corbeille
    assert ("MOVE", "8", '"Deleted Messages"') in log
    assert not any(e[0] in ("STORE", "EXPUNGE", "EXPUNGE-ALL") for e in log)   # aucun effacement définitif sans confirmation


def test_send_reports_missing_sent_copy():
    from mintmail import activity as AC
    from mintmail.models import Outgoing
    be = IMAPBackend(dict(ACC, imap_host="imap.x.be"), "pw")

    class S:
        def send_message(self, *a, **k): pass
        def sendmail(self, *a, **k): pass
        def quit(self): pass
    be._smtp = lambda: S()

    def boom():
        raise OSError("connexion coupée")
    be._connect = boom
    be.send(Outgoing(account="acc", to="a@b.be", subject="s", html="<p>b</p>"))      # l'envoi réussit malgré la copie impossible
    assert any("Envoyés" in str(e) for e in AC.LOG.entries(20))


def test_delete_forever_after_move_spares_older_duplicates():
    log = []
    be = backend(log, header_hits={"Deleted Messages": "17 42"})    # un ancien doublon (17) et la copie qui vient d'arriver (42)
    be.delete_many([msg(9, moved_to="trash", message_id="<abc@x.be>")])
    stores = [e for e in log if e[0] == "STORE"]
    assert any("42" in e[1] for e in stores) and not any("17" in e[1].split(",") for e in stores), stores
