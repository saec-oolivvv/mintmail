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


def test_accented_server_search_uses_imap_literal():
    calls = []

    class F(Fake):
        def uid(self, cmd, *a):
            if cmd == "SEARCH":
                calls.append((a, getattr(self, "literal", None)))
                self.literal = None
                return "OK", [b"5 9" if len(calls) == 1 else b"9 11"]
            return super().uid(cmd, *a)
    from mintmail.backend import _search_uids, build_imap_search
    f = F([])
    got = _search_uids(f, build_imap_search("café crème facture"))
    assert got == [9]                                                    # intersection des deux termes accentués
    for args, lit in calls:
        assert lit in ("café".encode(), "crème".encode()) and args[:2] == ("CHARSET", "UTF-8") and args[-1] == "TEXT"
        assert not any(isinstance(x, bytes) for x in args)               # plus jamais d'octets bruts dans la commande


def test_duplicate_attachment_names_are_kept_apart():
    raw = (b"From: a@b.be\r\nSubject: s\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=X\r\n\r\n"
           b"--X\r\nContent-Type: text/plain\r\n\r\nbody\r\n"
           b"--X\r\nContent-Type: image/png\r\nContent-Disposition: attachment; filename=\"image.png\"\r\n\r\nAAA\r\n"
           b"--X\r\nContent-Type: image/png\r\nContent-Disposition: attachment; filename=\"image.png\"\r\n\r\nBBB\r\n--X--\r\n")
    m = B.parse_message(raw, "acc", "inbox", "INBOX", 77, set())
    paths = [a["path"] for a in m.attachments]
    assert len(paths) == 2 and len(set(paths)) == 2, paths
    assert [open(p, "rb").read() for p in paths] == [b"AAA", b"BBB"]


def test_partially_refused_recipients_are_reported():
    from mintmail import activity as AC
    from mintmail.models import Outgoing
    be = IMAPBackend(dict(ACC, imap_host="imap.gmail.com"), "pw")

    class S:
        def send_message(self, *a, **k): return {"bad@x.be": (550, b"no such user")}
        def quit(self): pass
    be._smtp = lambda: S()
    be.send(Outgoing(account="acc", to="ok@x.be, bad@x.be", subject="s", html="<p>b</p>"))
    assert any("bad@x.be" in str(e) for e in AC.LOG.entries(20))


def test_missing_attachment_is_a_clear_error():
    from mintmail.models import Outgoing
    be = IMAPBackend(dict(ACC), "pw")
    try:
        be.send(Outgoing(account="acc", to="a@b.be", subject="s", html="x", attachments=["/nonexistent/rapport.pdf"]))
    except BackendError as e:
        assert "rapport.pdf" in str(e) and not e.retryable
        return
    raise AssertionError("une pièce jointe introuvable doit bloquer l'envoi avec un message clair")


def test_refused_star_flag_is_an_error_but_refused_read_only_logs():
    from mintmail import activity as AC

    class F(Fake):
        def uid(self, cmd, *a):
            if cmd == "STORE":
                return "NO", [b"read-only"]
            return super().uid(cmd, *a)
    be = IMAPBackend(dict(ACC), "pw")
    be._connect = lambda: F([])
    be.set_flags_many([msg(4)], seen=True)                           # dossier en lecture seule : pas d'alerte à chaque ouverture
    assert any("lu / non lu" in str(e) for e in AC.LOG.entries(10))
    try:
        be.set_flags_many([msg(4)], flagged=True)
    except BackendError:
        return
    raise AssertionError("un favori refusé doit être signalé")


def test_moved_message_is_not_mixed_into_destination_uids():
    eng, cache = _engine()
    cache.upsert(Message(id="acc|Trash|5", account="acc", folder="trash", uid=5, real_folder="Trash", subject="vraie copie"))
    moved = Message(id="acc|INBOX|5", account="acc", folder="inbox", uid=5, real_folder="INBOX", subject="déplacé")
    cache.upsert(moved)
    eng.move([moved], "trash")                                    # même numéro d'UID que la vraie copie de la Corbeille
    from mintmail.qt import viewmodel as V
    kn = V._known(eng, "acc", "trash")
    assert kn == {5: "acc|Trash|5"}, kn


def test_deleting_messages_purges_search_index():
    eng, cache = _engine()
    cache.upsert(Message(id="acc|INBOX|1", account="acc", uid=1, real_folder="INBOX", subject="zorglub unique", text="zorglub"))
    if not cache.fts:
        return
    cache.delete_many(["acc|INBOX|1"])
    assert cache.db.execute("SELECT COUNT(*) FROM msg_fts").fetchone()[0] == 0


def test_refused_background_send_is_kept_and_reopened():
    from mintmail.models import Outgoing
    from mintmail.store import FAILED_PARKING
    eng, cache = _engine()
    out = Outgoing(account="acc", to="a@b.be", cc="c@d.be", bcc="secret@d.be", subject="Important", html="<p>texte précieux</p>")
    cache.outbox_add("o1", time.time() - 5, out)
    assert cache.outbox_claim("o1")
    cache.outbox_reschedule("o1", FAILED_PARKING)                  # ce que fait la minuterie de fond après un refus définitif
    assert cache.outbox_due() == []                                 # jamais renvoyé tout seul
    events = eng.process_outbox()
    kinds = [(k, o.subject, o.bcc) for k, o, _e in events]
    assert kinds == [("failed", "Important", "secret@d.be")]         # rouvert dans le rédacteur, Cci compris
    assert cache.outbox_list() == []


def test_send_reservation_outlasts_a_slow_upload():
    from mintmail.models import Outgoing
    eng, cache = _engine()
    cache.outbox_add("o2", time.time() - 5, Outgoing(account="acc", to="a@b.be", subject="s", html="x"))
    assert cache.outbox_claim("o2")
    real = time.time
    try:
        time.time = lambda: real() + 600                             # 10 minutes plus tard, l'envoi du gros fichier continue
        assert not cache.outbox_claim("o2")                          # la minuterie ne le renvoie pas une seconde fois
    finally:
        time.time = real


def test_sent_copy_not_duplicated_when_server_already_filed_it():
    from mintmail.models import Outgoing
    log = []

    class F(Fake):
        def list(self):
            return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\Sent) "/" "Sent"']

        def append(self, *a):
            log.append(("APPEND",) + a[:1])
            return "OK", []
    be = IMAPBackend(dict(ACC, imap_host="outlook.office365.com"), "pw")

    class S:
        def send_message(self, *a, **k): return {}
        def quit(self): pass
    be._smtp = lambda: S()
    be._connect = lambda: F(log, header_hits={"Sent": "88"})        # le serveur a déjà rangé la copie
    be.send(Outgoing(account="acc", to="a@b.be", subject="s", html="x"))
    assert not any(e[0] == "APPEND" for e in log)
    log.clear()
    be._connect = lambda: F(log, header_hits={})                     # copie absente : MintMail la range (aucun envoi sans trace)
    be.send(Outgoing(account="acc", to="a@b.be", subject="s", html="x"))
    assert any(e[0] == "APPEND" for e in log)


def test_p2p_stream_is_unchanged_byte_for_byte():
    import hashlib as H, hmac as M
    from mintmail.p2p import SecureChannel

    def old(key, seq, n):
        out, i = [], 0
        while sum(map(len, out)) < n:
            out.append(M.new(key, seq.to_bytes(8, "big") + i.to_bytes(4, "big"), H.sha256).digest())
            i += 1
        return b"".join(out)[:n]
    for n in (0, 1, 31, 32, 33, 4096, 70001):
        assert SecureChannel._stream(b"k" * 32, 5, n) == old(b"k" * 32, 5, n), n   # un PC 1.56.5 et un PC plus récent restent compatibles
    t = time.time()
    SecureChannel._stream(b"k" * 32, 0, 3_000_000)
    assert time.time() - t < 5                                       # plus de temps quadratique sur les grosses trames


def test_partially_refused_send_reaches_the_status_bar():
    from mintmail.models import Outgoing
    eng, cache = _engine()

    class BE:
        demo = False

        def send(self, out):
            self.last_refused = ["bad@x.be"]
    be = BE()
    eng.backend = lambda aid: be
    eng.sync = lambda **k: (0, [])
    cache.outbox_add("p1", time.time() - 1, Outgoing(account="acc", to="ok@x.be, bad@x.be", subject="s", html="x"))
    (kind, _o, e), = eng.process_outbox()
    assert kind == "sent" and "bad@x.be" in str(e)


def test_restore_from_running_app_is_applied_at_next_start():
    import json as J, stat
    from mintmail import backup as BK
    root = tempfile.mkdtemp()
    cfgd, datad = os.path.join(root, "c"), os.path.join(root, "d")
    os.makedirs(cfgd); os.makedirs(datad)
    open(os.path.join(cfgd, "config.json"), "w").write(J.dumps({"v": "ancien"}))
    z = BK.create(cfgd, datad, os.path.join(root, "b.zip"))
    assert stat.S_IMODE(os.stat(z).st_mode) == 0o600
    open(os.path.join(cfgd, "config.json"), "w").write(J.dumps({"v": "courant"}))
    BK.schedule_restore(z, cfgd, datad)
    assert J.load(open(os.path.join(cfgd, "config.json")))["v"] == "courant"      # rien n'est touché pendant que MintMail tourne
    res = BK.apply_pending(cfgd, datad)                                              # lancement suivant
    assert res and not res.get("error") and J.load(open(os.path.join(cfgd, "config.json")))["v"] == "ancien"
    assert BK.apply_pending(cfgd, datad) is None                                     # appliquée une seule fois


def test_message_deleted_elsewhere_disappears_even_when_old_or_when_the_mailbox_is_already_open():
    """Supprimé sur le téléphone : la liste COMPLÈTE du serveur fait foi (avant : seulement les 60 plus récents), et la boîte est rouverte à chaque relevé."""
    log, left = [], {"INBOX": set(range(1, 101))}

    class F(Fake):
        def select(self, name, readonly=False):
            r = super().select(name, readonly)
            self.view = sorted(left.get(self.sel, ()))                  # comme Gmail : la vue date de l'ouverture du dossier
            return r

        def uid(self, cmd, *a):
            self.log.append((cmd,) + a)
            if cmd == "SEARCH":
                return self.answer(self.view)
            if cmd == "FETCH":
                return "OK", [b"%d (UID %s FLAGS ())" % (i, u.encode()) for i, u in enumerate(a[0].split(","), 1)]
            return "OK", []

        def answer(self, uids):
            return "OK", [" ".join(map(str, uids)).encode()]
    conn = F(log)
    be = IMAPBackend(dict(ACC), "pw")
    be._connect = lambda: conn
    known = {u: "acc|INBOX|%d" % u for u in range(1, 101)}
    gone = lambda: (lambda r: sorted(u for u in known if u >= r[3] and u not in r[2]))(be.sync("inbox", known, limit=60))
    assert gone() == []
    left["INBOX"] -= {5, 90}                                             # un ancien et un récent, supprimés depuis le téléphone
    assert gone() == [5, 90]
    _m, flags, _p, _n = be.sync("inbox", known, limit=60)
    assert 7 not in flags and 80 in flags                                # relève rapprochée : seulement l'état des plus récents (moins de trafic)
    be._deep["INBOX"] -= 601
    _m, flags, _p, _n = be.sync("inbox", known, limit=60)
    assert 7 in flags, "toutes les 10 minutes, l'état lu / non lu des anciens messages est relu aussi"
    F.answer = lambda self, uids: ("NO", [b"server busy"])               # refus du serveur : surtout ne pas croire la boîte vide
    try:
        be.sync("inbox", known, limit=60)
        assert False, "un refus doit être une erreur"
    except BackendError:
        pass
