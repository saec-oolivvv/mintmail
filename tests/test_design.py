"""Apparence : textes lisibles dans tous les styles, lignes de hauteurs différentes, boutons au survol, tuiles de groupes, bandeau d'accueil."""
import datetime
import os
import sys
import tempfile
import time

import testenv  # noqa: F401
from mintmail.qt import theme as T
from mintmail.themes import ACCENTS, STYLES


def test_texts_are_readable_in_every_style_and_accent():
    for style in STYLES:
        for mode in ("light", "dark"):
            for accent in [None] + [c for _n, c in ACCENTS]:
                t = T.resolve({"style": style, "theme": mode, "accent": accent})
                assert T.contrast(t["ink"], t["card"]) >= 4.5, (style, mode, accent, t["ink"])
            for bg in ("card", "panel", "side"):
                assert T.contrast(t["text"], t[bg]) >= 7 and T.contrast(t["dim"], t[bg]) >= 3, (style, mode, bg)
    assert T.readable("pas une couleur", "#ffffff") == "pas une couleur"


def _window():
    try:
        from PySide6.QtWidgets import QApplication
    except Exception:
        return None
    global _app
    _app = QApplication.instance() or QApplication([])
    os.environ["MINTMAIL_QT_NO_WEBENGINE"] = "1"
    from mintmail.models import Message
    from mintmail.qt.window import MainWindow
    from mintmail.store import Cache, Config
    cfg, cache = Config(os.path.join(tempfile.mkdtemp(), "c.json")), Cache(os.path.join(tempfile.mkdtemp(), "c.db"))
    cfg["layout"], cfg["layout_spark"] = "list", True
    cache.upsert_many([Message(id="d%d" % i, account="demo", folder="inbox", sender_name="Ami %d" % i, sender_email="ami%d@x.be" % i, subject="Sujet %d" % i,
                               date=time.time() - i * 86400 * 3, snippet="x", text="x", category="people", unread=i == 0) for i in range(4)])
    w = MainWindow(cfg, cache)
    w.resize(1400, 860)
    w.show()
    for _ in range(20):
        _app.processEvents()
    return w


def test_first_row_of_a_period_keeps_its_full_height():
    w = _window()
    if w is None:
        return
    d = w.delegate
    heads = [i for i in range(w.model.rowCount()) if d._head(w.model.index(i))]
    assert heads, "aucun titre de période"
    for i in range(w.model.rowCount()):
        h = w.list.visualRect(w.model.index(i)).height()
        assert h == d.row_h() + (d.HEAD if i in heads else 0), (i, h)            # écrasée auparavant : toutes les lignes prenaient la hauteur de la première


def test_quick_buttons_act_on_the_row_without_opening_it():
    w = _window()
    if w is None:
        return
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    row = next(i for i, m in enumerate(w.model.msgs) if m.id == "d1")
    rect = w.list.visualRect(w.model.index(row))
    inner = rect.adjusted(0, w.delegate.HEAD if w.delegate._head(w.model.index(row)) else 0, 0, 0)
    boxes = dict(w.delegate._quick_boxes(inner))
    assert set(boxes) == {"archive", "trash", "pin"} and all(inner.contains(b) for b in boxes.values())
    QTest.mousePress(w.list.viewport(), Qt.LeftButton, Qt.NoModifier, boxes["trash"].center())
    QTest.mouseRelease(w.list.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(rect.left() + 60, inner.center().y()))
    assert w.cache.get("d1").folder == "inbox"                                   # relâché ailleurs : rien
    QTest.mouseClick(w.list.viewport(), Qt.LeftButton, Qt.NoModifier, boxes["trash"].center())
    assert w.cache.get("d1").folder == "trash" and getattr(w, "shown", None) is None and w.current is None
    w.view_key = "trash"
    w.reload()
    assert w.delegate.quick == ()                                                 # ni dans la Corbeille, ni dans le Spam, ni dans les Brouillons


def test_a_swipe_started_on_a_quick_button_is_still_a_swipe():
    w = _window()
    if w is None:
        return
    import test_qt_widgets as W
    row = next(i for i, m in enumerate(w.model.msgs) if m.id == "d2")
    rect = w.list.visualRect(w.model.index(row))
    inner = rect.adjusted(0, w.delegate.HEAD if w.delegate._head(w.model.index(row)) else 0, 0, 0)
    log = []
    w.list.swiped.disconnect()
    w.list.swiped.connect(lambda r, a: log.append((r, a)))
    start = dict(w.delegate._quick_boxes(inner))["pin"].center()
    W._drag(w.list, start, [-40, -90, -130])
    assert len(log) == 1 and log[0][0] == row and log[0][1] != "pin" or log == [(row, w.config["swipe"]["left"])], log
    W._drag(w.list, start, [-40, -90, -2])                                      # revenu au départ : rien, pas même le bouton
    assert len(log) == 1, log


def test_banner_follows_the_hour_the_view_and_the_setting():
    try:
        from mintmail.qt import ui_hero as H
    except Exception:
        return
    assert [H.moment(h) for h in (3, 8, 14, 20, 23)] == ["night", "morning", "day", "evening", "night"]
    assert [H.greeting(h) for h in (3, 8, 14, 20)] == ["Bonsoir", "Bonjour", "Bon après-midi", "Bonsoir"]
    assert H.summary(0, 0) == "Tout est lu" and H.summary(1, 1) == "1 message non lu  ·  1 reçu aujourd'hui" and H.summary(5, 3).startswith("5 messages")
    w = _window()
    for h in (3, 8, 14, 20):
        w.hero._now = lambda h=h: datetime.datetime(2026, 12, 25, h)
        assert not w.hero.grab().isNull()
    assert not w.hero.isHidden() and w.title_row.isHidden() and "1 message non lu" in w.hero.sub
    w.search.setText("sujet")
    assert w.hero.isHidden() and not w.title_row.isHidden()
    w.search.setText("")
    w.config["hero"] = False
    w.reload()
    assert w.hero.isHidden()


def test_group_tiles_fill_the_row_and_wrap():
    w = _window()
    if w is None:
        return
    g = w.group_rows
    one = lambda n: {"n": n, "unread": 1, "senders": ["A"], "keys": ["a@x.be"]}
    g.update_rows({"notif": one(3), "news": one(2), "pinned": one(1)}, "Aujourd'hui")
    for width, cols in ((1200, 3), (720, 2), (340, 1)):
        g.resize(width, 200)
        g._arrange()
        assert g._cols[0] == cols, (width, g._cols)
    assert g.grid.count() == 3


def test_file_tiles_know_common_types_and_remove_the_right_file():
    w = _window()
    if w is None:
        return
    from PySide6.QtGui import QImage
    from mintmail.qt import ui_tiles as TL
    assert [TL.file_look(n)[2] for n in ("a.PDF", "b.xlsx", "c.tar", "d.eml", "sans", "e.exe")] == ["pdf", "sheet", "archive", "mail", "", ""]
    d = tempfile.mkdtemp()
    paths = [os.path.join(d, n) for n in ("un.pdf", "deux.png", "un nom de fichier vraiment très long pour une tuile.docx")]
    open(paths[0], "wb").write(b"x" * 21_000_000)
    img = QImage(300, 100, QImage.Format_RGB32)
    img.fill(0x336699)
    img.save(paths[1])
    open(paths[2], "wb").write(b"x")
    c = w.compose(to="b@x.be", attachments=paths)
    tiles = lambda: [c.att_lay.itemAt(i).widget() for i in range(c.att_lay.count()) if isinstance(c.att_lay.itemAt(i).widget(), TL.FileTile)]
    assert len(tiles()) == 3 and c.size_lbl.text() and "ef4444" in c.size_lbl.styleSheet()          # plus de 20 Mo : signalé en rouge
    assert TL.FileTile._thumb(paths[1]) is not None and TL.FileTile._thumb(paths[2]) is None
    tiles()[0].close_btn.click()
    assert c.attachments == paths[1:] and len(tiles()) == 2 and "ef4444" not in c.size_lbl.styleSheet()
    c._discard()


def test_rare_options_live_in_one_menu_that_names_what_is_active():
    w = _window()
    if w is None:
        return
    c = w.compose(to="b@x.be", subject="s")
    assert "·" not in c.opt_btn.text() and not c.receipt_btn.isChecked()
    c.receipt_btn.setChecked(True)
    c._set_priority(1)
    assert "Accusé de lecture" in c.opt_btn.text() and "Priorité" in c.opt_btn.text()
    sent = []
    w.queue_send = lambda out, *a: sent.append(out)
    c.do_send(0)
    assert sent[0].request_receipt and sent[0].priority == 1 and not sent[0].pgp_sign


def _settings():
    w = _window()
    if w is None:
        return None, None
    from mintmail.qt.settings_window import SettingsDialog
    w.config["accounts"] = [{"id": "a%d" % i, "email": "adresse%d@x.be" % i, "name": "Adresse %d" % i, "imap_host": "h", "smtp_host": "h", "has_password": True} for i in range(9)]
    return w, SettingsDialog(w)


def test_settings_search_finds_pages_by_their_content():
    w, d = _settings()
    if w is None:
        return
    shown = lambda: [d.nav.item(r).text() for r in range(d.nav.count()) if not d.nav.item(r).isHidden() and d.nav.item(r).data(0x100) is not None]
    assert len(shown()) == 18 and all(not d.nav.item(r).icon().isNull() for r in range(d.nav.count()) if d.nav.item(r).data(0x100) is not None)
    d.find.setText("ACCUSE lecture")
    assert "Apparence" in shown() and len(shown()) < 18
    d.find.setText("signatures")
    d._first_found()
    assert d.nav.currentItem().text() == "Signatures"                          # le titre passe avant les pages qui en parlent
    d.find.setText("zzzz introuvable")
    assert shown() == [] and all(d.nav.item(r).isHidden() for r in range(d.nav.count()))
    d.find.setText("")
    assert len(shown()) == 18


def test_account_cards_show_each_state_and_server_fields_open_when_needed():
    w, d = _settings()
    if w is None:
        return
    from mintmail.qt import ui_tiles as TL
    e = w.engine
    e.last_sync, e.push_state = {"a0": (time.time(), ""), "a1": (time.time(), "mot de passe refusé")}, {"a2": "ok", "a3": "connexion refusée"}
    st = [TL.account_state(e, "a%d" % i) for i in range(5)]
    assert [s for s, _t in st] == ["ok", "bad", "ok", "bad", "wait"] and st[1][1] == "mot de passe refusé"
    for width, cols in ((1100, 3), (700, 2), (330, 1)):
        d.acc_list.resize(width, 100)
        d.acc_list.fit()
        assert d.acc_list.height() >= TL.CARD_H * -(-9 // cols), (width, d.acc_list.height())    # les neuf adresses sans défiler
    assert not d.acc_list.grab().isNull()
    assert d.srv_card.isHidden()
    d._add_account()
    d.f_preset.setCurrentIndex(d.f_preset.count() - 1)
    d.f_email.setText("moi@inconnu.example")
    d.f_ihost.setText("")
    d._collect()
    assert not d.srv_card.isHidden()


def test_style_and_accent_pickers_apply_at_once():
    w, d = _settings()
    if w is None:
        return
    from mintmail.qt import ui_tiles as TL
    s, a = d.findChild(TL.StylePicker), d.findChild(TL.AccentPicker)
    s.picked.emit("papier")
    assert w.config["style"] == "papier" and w.t["style"] == "papier"
    a.picked.emit("#ec4899")
    assert w.config["accent"] == "#ec4899" and w.t["accent"] == "#ec4899"
    assert not s.grab().isNull() and not a.grab().isNull() and os.path.exists(T.CHECK)
    s.picked.emit("aurora")


def test_long_check_boxes_wrap_in_a_small_window():
    w, d = _settings()
    if w is None:
        return
    from PySide6.QtWidgets import QCheckBox
    d.resize(900, 600)                                                       # la plus petite taille permise
    _app.setStyleSheet(T.build_qss(w.t) + "\nQWidget { font-size: 15px; }")               # texte plus large, comme avec les polices d'autres systèmes
    d.show()
    d.open_page("look")
    for _ in range(10):
        _app.processEvents()
    page = d.stack.currentWidget()
    assert page.widget().width() <= page.viewport().width() + 1, (page.widget().width(), page.viewport().width())
    assert any("\n" in b.text() for b in page.findChildren(QCheckBox))
    d.close()
    w.apply_theme()


def test_mistyped_user_name_is_caught_and_saving_lifts_the_pause():
    from mintmail.backend import IMAPBackend
    from mintmail.qt import accounts as A
    from mintmail.store import Config
    bad = A.username_typo
    assert bad("support@exemple.eu", "suport@exemple.eu") and bad("a.b@exemple.eu", "a.b@exmeple.eu")
    assert not bad("support@exemple.eu", "support@exemple.eu") and not bad("support@exemple.eu", "") and not bad("support@exemple.eu", "exemple1234")
    assert not bad("support@exemple.eu", "compta@exemple.eu") and not bad("support@exemple.eu", "Support@Exemple.eu ")
    cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
    acc = {"id": "pause1", "email": "support@exemple.eu", "username": "suport@exemple.eu", "imap_host": "h", "smtp_host": "h"}
    assert A.save_account(cfg, None, dict(acc), "secret") == ""
    IMAPBackend.BREAKER.failed("pause1", "auth", "x")
    assert IMAPBackend.BREAKER.left("pause1", "x") > 0
    assert A.save_account(cfg, None, dict(acc, username="support@exemple.eu"), "") == ""      # même mot de passe, identifiant corrigé
    assert IMAPBackend.BREAKER.left("pause1", "x") == 0
