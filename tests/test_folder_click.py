"""Cliquer un dossier du menu montre toujours sa liste, même s'il est déjà choisi et qu'un message est ouvert."""
import os
import tempfile
import time

import testenv  # noqa: F401


def test_clicking_the_current_folder_closes_the_open_message():
    try:
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
    except Exception:
        return
    global _app
    _app = QApplication.instance() or QApplication([])
    os.environ["MINTMAIL_QT_NO_WEBENGINE"] = "1"
    from mintmail.qt.ui_widgets import KeyRole
    from mintmail.qt.window import MainWindow
    from mintmail.store import Cache, Config
    w = MainWindow(Config(os.path.join(tempfile.mkdtemp(), "c.json")), Cache(os.path.join(tempfile.mkdtemp(), "c.db")))
    w.set_layout("list")
    w.resize(1400, 900)
    w.show()

    def until(ok):
        end = time.time() + 8
        while time.time() < end and not ok():
            _app.processEvents()
            time.sleep(0.01)
        assert ok()

    def nav(key):
        it = next(w.folders.item(i) for i in range(w.folders.count()) if w.folders.item(i).data(KeyRole) == key)
        r = w.folders.visualItemRect(it)
        QTest.mouseClick(w.folders.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(r.left() + 90, r.center().y()))
        _app.processEvents()

    def first():
        until(lambda: w.model.rowCount() > 0 and w.list.visualRect(w.model.index(0)).height() > 0)
        QTest.mouseClick(w.list.viewport(), Qt.LeftButton, Qt.NoModifier, w.list.visualRect(w.model.index(0)).center())
        until(lambda: getattr(w, "shown", None) is not None)

    for key in ("inbox", "unread"):
        nav(key)
        first()
        assert w.shown is not None and w.listcol.isHidden()
        nav(key)
        assert w.view_key == key and w.shown is None and w.current is None and not w.listcol.isHidden() and w.right.isHidden()
    first()
    nav("archive")
    assert w.view_key == "archive" and w.shown is None and not w.listcol.isHidden()
    w.close()


def test_resting_connections_close_soon_but_actions_stay_quick():
    from mintmail.backend import IMAPBackend

    class Imap:
        def __getattr__(self, _n):
            return lambda *a, **k: ("OK", [b""])
    be = IMAPBackend({"id": "a", "email": "a@x.be", "imap_host": "h", "smtp_host": "h"}, "pw")
    now = time.time()

    def fill():
        for c in be._conns.values():
            c.imap, c.ts = Imap(), now
    fill()
    assert be.prune(40, now + 30, act=120) == 0
    assert be.prune(40, now + 60, act=120) == len(be._conns) - 1 and be._conns["act"].imap is not None
    assert be.prune(40, now + 130, act=120) == 1
    fill()
    assert be.prune(120, now + 60) == 0 and be.prune(120, now + 130) == len(be._conns)
