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
