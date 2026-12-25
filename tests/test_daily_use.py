"""Usage quotidien : messages plus anciens, brouillons sur le serveur, message d'origine, pièce jointe oubliée, fichiers déposés, orthographe."""
import email
import os
import stat
import sys
import tempfile
import time

import testenv  # noqa: F401
from mintmail import spell as SP
from mintmail.backend import IMAPBackend, BackendError
from mintmail.models import Message, Outgoing
from mintmail.qt import composing as C
from mintmail.qt import viewmodel as V
from mintmail.store import Cache, Config

ACC = {"id": "acc", "email": "me@x.be", "name": "Moi", "imap_host": "h", "imap_port": 993, "smtp_host": "h", "smtp_port": 587, "has_password": True}


class Server:
    """Boîte IMAP en mémoire : {dossier: {uid: (drapeaux, message brut)}}."""
    capabilities = ("IMAP4REV1", "MOVE", "UIDPLUS")

    def __init__(self, boxes):
        self.boxes, self.sel, self.refuse_append = boxes, None, False

    def noop(self):
        return "OK", []

    def logout(self):
        pass

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren \\Drafts) "/" "Drafts"', b'(\\HasNoChildren \\Trash) "/" "Trash"']

    def select(self, name, readonly=False):
        self.sel = name.strip('"')
        return "OK", [b"1"]

    def append(self, box, flags, date, raw):
        if self.refuse_append:
            return "NO", [b"quota"]
        b = self.boxes[box.strip('"')]
        b[max(b, default=0) + 1] = (flags, raw)
        return "OK", []

    def uid(self, cmd, *a):
        box = self.boxes[self.sel]
        if cmd == "SEARCH":
            return "OK", [" ".join(str(u) for u in sorted(box) if "\\Deleted" not in box[u][0] and not ("UNSEEN" in a and "\\Seen" in box[u][0])).encode()]
        uids = [int(u) for u in a[0].split(",") if int(u) in box]
        if cmd == "STORE":
            for u in uids:
                box[u] = (box[u][0] + " \\Deleted", box[u][1])
        elif cmd == "EXPUNGE":
            for u in uids:
                del box[u]
        elif cmd == "FETCH":
            if "BODY" in a[1]:
                return "OK", [x for u in uids for x in ((b"1 (UID %d FLAGS (%s) BODY[] {9}" % (u, box[u][0].strip("()").encode()), box[u][1]), b")")]
            return "OK", [b"1 (UID %d FLAGS (%s))" % (u, box[u][0].strip("()").encode()) for u in uids]
        return "OK", []


def raw(n):
    return ("From: A <a@x.be>\r\nTo: me@x.be\r\nSubject: Message %d\r\nMessage-ID: <m%d@x.be>\r\nDate: Fri, 25 Dec 2026 10:00:%02d +0100\r\n\r\nCorps %d\r\n" % (n, n, n % 60, n)).encode()


def engine(boxes):
    cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
    cfg["accounts"] = [dict(ACC)]
    eng = V.Engine(cfg, Cache(os.path.join(tempfile.mkdtemp(), "c.db")))
    srv, be = Server(boxes), IMAPBackend(dict(ACC), "pw")
    be._connect = lambda: srv
    eng._backends["acc"] = be
    return eng, srv


def test_older_messages_load_in_pages_and_stay_after_the_next_sync():
    eng, _srv = engine({"INBOX": {u: ("\\Seen", raw(u)) for u in range(1, 151)}, "Drafts": {}, "Trash": {}})
    eng.sync(folders=("inbox",))
    count = lambda: len(eng.cache.query("inbox", "all", limit=1000))
    assert count() == 60
    assert eng.load_older("inbox") == (60, 30) and count() == 120
    eng.sync(folders=("inbox",))
    assert count() == 120                                                     # la relève suivante ne les retire pas
    assert eng.load_older("inbox") == (30, 0) and eng.load_older("inbox") == (0, 0) and count() == 150
    assert V.older_folder("inbox") == "inbox" and V.older_folder("f:Clients") == "f:Clients" and V.older_folder("starred") == ""


def test_draft_goes_to_the_server_is_replaced_not_duplicated_and_leaves_once_sent():
    eng, srv = engine({"INBOX": {}, "Drafts": {}, "Trash": {}})
    acc = eng.accounts()[0]

    def save(old=None, body="Bonjour", bcc="cache@x.be"):
        did = C.save_draft(eng.cache, acc, None, "b@x.be", "", "Devis", body, [], "<orig@x.be>", "<a@x.be>", bcc=bcc)
        return eng.push_draft(C.build_outgoing(acc, None, "b@x.be", "", bcc, "Devis", body, [], "<orig@x.be>", "<a@x.be>"), did, old)
    assert save()
    d = eng.cache.query("drafts", "all")
    assert len(d) == 1 and d[0].uid == 1 and "\\Draft" in srv.boxes["Drafts"][1][0]
    full = eng.cache.get(d[0].id)
    a = C.draft_args(full)
    assert a["bcc"] == "cache@x.be" and a["in_reply_to"] == "<orig@x.be>" and "Bonjour" in a["body_html"]    # Cci et fil de réponse gardés
    assert save(full, "Bonjour, version 2")
    d = eng.cache.query("drafts", "all")
    assert len(d) == 1 and list(srv.boxes["Drafts"]) == [2] and "version 2" in eng.cache.get(d[0].id).text   # remplacé, jamais en double
    eng.drop_draft(eng.cache.get(d[0].id))
    assert srv.boxes["Drafts"] == {} and eng.cache.query("drafts", "all") == []


def test_draft_refused_by_the_server_stays_here_and_incomplete_ones_are_accepted():
    eng, srv = engine({"INBOX": {}, "Drafts": {}, "Trash": {}})
    acc = eng.accounts()[0]
    srv.refuse_append = True
    did = C.save_draft(eng.cache, acc, None, "", "", "", "texte", [])
    out = C.build_outgoing(acc, None, "jean dup", "", "", "", "texte", [])
    try:
        eng.push_draft(out, did)
        assert False, "le refus doit être signalé"
    except BackendError:
        pass
    assert eng.cache.get(did) is not None
    srv.refuse_append = False
    assert eng.push_draft(out, did) and eng.cache.get(did) is None and len(srv.boxes["Drafts"]) == 1


def test_bcc_is_never_written_in_a_sent_message():
    be = IMAPBackend(dict(ACC), "pw")
    out = Outgoing(account="acc", to="b@x.be", subject="s", html="<p>x</p>", bcc="secret@x.be")
    assert "secret" not in be._mime(out)[0].as_string() and "secret" in be._mime(out, draft=True)[0].as_string()


def test_original_message_is_returned_byte_for_byte_and_can_be_attached():
    eng, srv = engine({"INBOX": {7: ("", raw(7))}, "Drafts": {}, "Trash": {}})
    eng.sync(folders=("inbox",))
    m = eng.cache.query("inbox", "all")[0]
    assert eng.raw_message(m) == raw(7) and "\\Seen" not in srv.boxes["INBOX"][7][0]
    path = os.path.join(tempfile.mkdtemp(), "message.eml")
    with open(path, "wb") as f:
        f.write(raw(7))
    em = email.message_from_bytes(IMAPBackend(dict(ACC), "pw")._mime(Outgoing(account="acc", to="b@x.be", subject="s", html="x", attachments=[path]))[0].as_bytes())
    part = next(p for p in em.walk() if p.get_filename() == "message.eml")
    assert part.get_payload(decode=True) == raw(7)
    try:
        eng.raw_message(Message(id="local", account="acc"))
        assert False
    except RuntimeError:
        pass


def test_forgotten_attachment_ignores_the_quote_the_signature_and_real_attachments():
    F = C.forgotten_attachment
    assert F("<p>Voici le devis en pièce jointe.</p>", "Devis", []) and F("Zie bijlage", "", []) and F("see attached", "", []) and F("im Anhang", "", [])
    assert not F("<p>Voici le devis en pièce jointe.</p>", "Devis", ["/tmp/a.pdf"]) and not F("<p>Bonjour</p>", "Devis", [])
    assert not F("<p>Merci</p>" + C.QUOTE_MARK + "<blockquote>voir pièce jointe</blockquote>", "Re: pièce jointe", [])
    assert not F("Merci" + C.SIG_MARK + "Avis : toute pièce jointe est confidentielle" + C.SIG_MARK, "", [])


def _fake_tool(body):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "enchant-2")
    with open(p, "w") as f:
        f.write("#!%s\n%s" % (sys.executable, body))
    os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
    return d


def test_speller_reads_the_tool_and_never_blames_a_word_when_it_stops():
    if sys.platform == "win32":
        return
    old = os.environ["PATH"]
    try:
        os.environ["PATH"] = _fake_tool("import sys\nprint('@(#) Ispell', flush=True)\nfor l in sys.stdin:\n    w = l.strip()[1:]\n    if w == 'stop': sys.exit()\n"
                                        "    print(('& %s 2 1: bonjour, bonjours' % w if w == 'bonjoure' else '# %s 1' % w if w == 'xqzt' else '*') + '\\n', flush=True)\n")
        s = SP.Speller("fr")
        assert s.available() and s.check(["bonjour", "bonjoure", "xqzt"]) == {"bonjour": None, "bonjoure": ["bonjour", "bonjours"], "xqzt": []}
        assert s.check(["stop", "apres"]) == {} and not s.available()
        s.close()
        os.environ["PATH"] = tempfile.mkdtemp()
        assert not SP.Speller("fr").available() and SP.Speller("fr").check(["bonjoure"]) == {} and not SP.Speller("xx").available()
    finally:
        os.environ["PATH"] = old
    assert [w for _p, _n, w in SP.words("L'été, TVA et jean@x.be ou https://exemple.be/chemin au porte-monnaie")] == ["L'été", "porte-monnaie"]


def _compose(**kw):
    try:
        from PySide6.QtWidgets import QApplication
    except Exception:
        return None, None
    global _app
    _app = QApplication.instance() or QApplication([])
    os.environ["MINTMAIL_QT_NO_WEBENGINE"] = "1"
    from mintmail.qt.window import MainWindow
    w = MainWindow(Config(os.path.join(tempfile.mkdtemp(), "c.json")), Cache(os.path.join(tempfile.mkdtemp(), "c.db")))
    return w, w.compose(**kw)


def test_composer_accepts_files_autosaves_and_underlines_only_your_own_words():
    w, c = _compose(to="b@x.be", subject="Essai", quote_html=C.QUOTE_MARK + "<blockquote>motfaux cité</blockquote>")
    if c is None:
        return
    from PySide6.QtCore import QMimeData, QUrl
    from PySide6.QtGui import QImage
    path = os.path.join(tempfile.mkdtemp(), "devis.pdf")
    open(path, "wb").write(b"%PDF-1.4")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(path)])
    assert c.editor.canInsertFromMimeData(mime)
    c.editor.insertFromMimeData(mime)
    c.editor.insertFromMimeData(mime)
    assert c.attachments == [path] and "devis.pdf" not in c.editor.toPlainText()
    shot = QMimeData()
    img = QImage(4, 4, QImage.Format_RGB32)
    img.fill(0)
    shot.setImageData(img)
    c.editor.insertFromMimeData(shot)
    assert len(c.attachments) == 2 and c.attachments[1].endswith(".png") and os.path.getsize(c.attachments[1]) > 0
    c._autosave()
    first = c.draft_id
    c.editor.textCursor().insertText("motfaux ici ")
    c._autosave()
    drafts = [m for m in w.cache.query("drafts", "all") if m.id == first]
    assert first and c.draft_id == first and "motfaux ici" in w.cache.get(drafts[0].id).text               # même brouillon mis à jour
    h = c.editor.spell
    h.results = {"motfaux": ["mot faux"], "ici": None, "cité": None}
    h.rehighlight()
    marked = []
    b = c.editor.document().begin()
    while b.isValid():
        marked += [b.text()[f.start:f.start + f.length] for f in b.layout().formats()]
        b = b.next()
    assert marked == ["motfaux"], marked                                       # celui de la citation n'est pas souligné
    assert "SpellCheck" not in c._body() and "ef4444" not in c._body()          # le soulignement ne part jamais avec le message
    c.editor.learn("motfaux")
    assert "motfaux" in w.config["spell_words"]
    c._discard()
    assert w.cache.get(first) is None


def test_reader_menu_and_file_names():
    from mintmail.qt import menus as MN
    m = Message(id="1", account="a", subject="Re: a/b\\c:  *?\"<>|\n")
    assert {"source", "forward_eml"} <= set(MN.flat_keys(MN.quick_menu(m)))
    try:
        from mintmail.qt.extras_window import eml_name
    except ImportError:
        return
    assert eml_name(m) == "Re a b c.eml" and eml_name(Message(id="1", account="a", subject="...")) == "message.eml"


def test_toolbar_icons_are_drawn_whole():
    """L'icône remplit son cadre : dessinée deux fois trop grande, seul son coin en haut à gauche restait visible."""
    try:
        from PySide6.QtWidgets import QApplication
        from mintmail.qt import ui_icons as UI
    except Exception:
        return
    global _app
    _app = QApplication.instance() or QApplication([])
    img = UI._pixmap("calendar", "#000000", 18, 2.0).toImage()                  # carré de 3 à 21 sur 24
    xs = [x for x in range(img.width()) for y in range(img.height()) if img.pixelColor(x, y).alpha() > 128]
    assert img.width() == 36 and min(xs) <= 6 and 29 <= max(xs) <= 33, (min(xs), max(xs))


def test_a_gmail_message_with_two_labels_is_deleted_and_read_in_one_go():
    """Même message dans Réception et dans une étiquette : une seule suppression suffit ; sur un autre serveur, l'autre copie est un message à part."""
    for host, alone in (("imap.gmail.com", True), ("mail.exemple.be", False)):
        eng, _srv = engine({"INBOX": {}, "Drafts": {}, "Trash": {}})
        eng.config["accounts"] = [dict(ACC, imap_host=host)]
        put = lambda i, folder, mid: eng.cache.upsert(Message(id=i, account="acc", folder=folder, real_folder=folder, uid=int(i[1:]), sender_email="a@x.be",
                                                              subject="Promo", date=time.time(), text="x", message_id=mid, unread=True))
        put("m1", "inbox", "<promo@x.be>")
        put("m2", "f:Marketing", "<promo@x.be>")
        put("m3", "f:Marketing", "<autre@x.be>")
        eng.open_message("m1")
        assert eng.cache.get("m2").unread is not alone and eng.cache.get("m3").unread
        eng.set_flag([eng.cache.get("m1")], "starred", True)
        assert eng.cache.get("m2").starred is alone
        eng.move([eng.cache.get("m1")], "archive")
        assert eng.cache.get("m2") is not None                                 # archiver garde l'étiquette
        eng.move([eng.cache.get("m1")], "trash")
        assert (eng.cache.get("m2") is None) is alone and eng.cache.get("m3") is not None
        assert ("m2" in eng.held_ids()) is alone                               # une relève partie avant ne le ramène pas
