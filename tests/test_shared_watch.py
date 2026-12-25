"""Veille partagée : une seule machine surveille chaque adresse, les autres se taisent, le relais se prend tout seul ; cadence allégée."""
import os
import tempfile
import threading
import time

import testenv  # noqa: F401
from mintmail import p2p as P
from mintmail import pollplan as PP
from mintmail import throttle as TH
from mintmail.backend import BackendError, IMAPBackend
from mintmail.qt import viewmodel as V
from mintmail.store import Cache, Config

CODE = "Zq7!veille-partagee-92"
BOX = {"id": "a1", "email": "Moi@exemple.be", "imap_host": "mail.exemple.be", "smtp_host": "h", "has_password": True}


def wait_for(fn, seconds=12.0):
    end = time.time() + seconds
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.05)
    return False


def _node(tcp, peers=(), able=("moi@exemple.be",)):
    c = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
    c.data.update(p2p_enabled=True, p2p_secret=CODE, p2p_port=tcp, p2p_disc_port=tcp + 100, p2p_static_peers=["127.0.0.1:%d" % x for x in peers])
    e = P.SyncEngine(c)
    e.able_cb, e.heard = (lambda: list(able)), []
    e.signal_cb = e.heard.append
    return e


def test_exactly_one_machine_watches_and_the_relay_is_automatic():
    ports = (55711, 55712, 55713)
    nodes = [_node(x, [y for y in ports if y != x]) for x in ports]
    who = lambda mail="moi@exemple.be": [i for i, e in enumerate(nodes) if e._running and e.watches(mail)]
    try:
        assert nodes[0].watches("moi@exemple.be")                             # seule (pas encore démarrée) : elle veille
        for e in nodes:
            time.sleep(0.02)
            e._since = time.time()
            assert e.start()
        sync = lambda: [e.sync_now() for e in nodes if e._running]
        sync()
        assert wait_for(lambda: who() == [0] and all(e.others() == 2 for e in nodes)), who()     # la plus ancienne, et elle seule
        nodes[0].signal(["moi@exemple.be"], [])
        assert wait_for(lambda: all({"changed": ["moi@exemple.be"], "folders": []} in e.heard for e in nodes[1:])) and nodes[0].heard == []
        # adresse refusée sur la machine qui veille : la suivante s'en charge, les autres adresses ne bougent pas
        nodes[0].able_cb = lambda: ["autre@exemple.be"]
        nodes[1].able_cb = nodes[2].able_cb = lambda: ["moi@exemple.be", "autre@exemple.be"]
        sync()
        assert who("autre@exemple.be") == [0] and 1 in who() and 2 not in who()
        nodes[0].able_cb = lambda: ["moi@exemple.be", "autre@exemple.be"]
        sync()
        assert who() == [0]
        # fermeture normale : relais immédiat ; coupure brutale : après un délai
        nodes[0].signal(bye=True)
        nodes[0].stop()
        assert wait_for(lambda: who() == [1], 3), who()
        for w in nodes[2]._watch.values():
            w["at"] -= P.WATCH_TTL + 1
        assert nodes[2].watches("moi@exemple.be")
    finally:
        for e in nodes:
            e.stop()


def test_older_versions_and_forged_data_never_take_the_watch():
    e = _node(55721)
    e._running = True
    for bad in (None, "x", {}, {"id": "zz", "since": 0, "able": ["moi@exemple.be"]}, {"id": "ab" * 4, "since": "0", "able": ["moi@exemple.be"]}, {"id": e._instance, "since": 0, "able": ["moi@exemple.be"]}):
        e._note_watch(bad)
    assert e.others() == 0 and e.watches("moi@exemple.be")
    e._note_watch({"id": "ab" * 4, "since": 1.0, "able": ["MOI@exemple.be"]})
    assert not e.watches("moi@exemple.be") and e.watches("inconnue@exemple.be")
    e._running = False
    assert e.watches("moi@exemple.be")                                        # liaison coupée : chacun pour soi


def _engine(accounts=(BOX,)):
    c = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
    c["accounts"] = [dict(a) for a in accounts]
    return V.Engine(c, Cache(os.path.join(tempfile.mkdtemp(), "c.db")))


class Box:
    """Boîte minimale qui compte ce qu'on lui demande."""
    demo = False

    def __init__(self):
        self.watching = self.syncs = self.status = 0
        self.fail = None

    def watch(self, on_change, stop, on_state=None):
        self.watching += 1
        try:
            on_state("ok")
            while not stop.is_set():
                time.sleep(0.02)
        finally:
            self.watching -= 1

    def sync(self, folder, known, limit=60, unseen=False):
        self.syncs += 1
        if self.fail:
            raise self.fail
        return [], {}, set(), 0

    def folder_signature(self, names):
        self.status += 1
        return {"INBOX": (1, 0, 2)}


def test_a_follower_holds_no_connection_and_takes_over_with_a_catch_up():
    eng, box, mine, changes = _engine(), Box(), [False], []
    eng._backends["a1"] = box
    eng.watch_fn = lambda mail: mine[0]
    orig, threading.Event.wait = threading.Event.wait, lambda self, t=None: orig(self, min(t, 0.05) if t else t)
    try:
        eng.start_push(changes.append)
        assert wait_for(lambda: eng.push_state.get("a1") == PP.OTHER) and box.watching == 0
        assert eng.live_check() == [] and box.status == 0                     # ni surveillance, ni interrogation
        mine[0] = True
        assert wait_for(lambda: box.watching == 1 and changes == ["a1"])      # reprise de la veille : on rattrape tout de suite
        mine[0] = False
        assert wait_for(lambda: box.watching == 0 and eng.push_state["a1"] == PP.OTHER)
    finally:
        eng.stop_push()
        threading.Event.wait = orig
    from mintmail.qt.ui_tiles import account_state
    assert account_state(eng, "a1")[0] == "ok" and "autre" in account_state(eng, "a1")[1]


def test_full_checks_are_rare_and_slow_down_when_the_server_complains():
    eng, box = _engine(), Box()
    eng._backends["a1"] = box
    eng.config["refresh_minutes"], now = 1, time.time()
    assert eng.due(now) == ["a1"]                                             # jamais relevée
    eng.sync(folders=("inbox",))
    late = lambda minutes: eng.due(time.time() + minutes * 60) == ["a1"]
    assert not late(2) and late(4)                                            # sans réception instantanée : 3 minutes au moins, même réglée sur 1
    eng.push_state = {"a1": "ok"}
    assert not late(14) and late(16)
    eng.watch_fn = lambda mail: False
    assert not late(29) and late(31)
    eng.watch_fn, box.fail = None, BackendError("[ALERT] Too many simultaneous connections")
    assert TH.classify(str(box.fail)) == TH.BUSY
    eng.sync(folders=("inbox",))
    assert not late(29) and late(31) and eng.able() == []                     # le serveur se plaint : deux fois moins souvent, et une autre machine peut essayer
    eng.push_state = {}
    assert eng.live_check() == [] and box.status == 0


def test_signals_reach_only_followers_and_never_echo():
    eng, sent = _engine(), []
    eng.signal_fn = lambda c, f: sent.append((c, f))
    eng.tell(changed=["a1"])
    eng.watch_fn = lambda mail: False
    eng.tell(changed=["a1"], folders=["a1"])                                  # pas à nous de veiller : silence
    assert sent == [(["Moi@exemple.be"], [])]
    assert eng.ids_of(["MOI@EXEMPLE.BE", "x@y.z"]) == ["a1"]


def test_idle_connections_are_given_back_without_waiting():
    be = IMAPBackend(dict(BOX), "pw")

    class I:
        out = 0

        def logout(self):
            I.out += 1
    now = time.time()
    for k, age in (("sync", 10), ("act", 300), ("meta", 300)):
        be._conns[k].imap, be._conns[k].ts = I(), now - age
    held, free = threading.Event(), threading.Event()

    def busy():
        with be._conns["meta"].lock:
            held.set()
            free.wait(5)
    threading.Thread(target=busy, daemon=True).start()
    held.wait(2)
    t0 = time.time()
    assert be.prune(120) == 1 and time.time() - t0 < 0.5                      # l'occupée est laissée tranquille, la récente aussi
    free.set()
    assert be._conns["act"].imap is None and be._conns["sync"].imap is not None and I.out == 1


def test_window_checks_only_what_is_due_and_obeys_signals():
    try:
        from PySide6.QtWidgets import QApplication
    except Exception:
        return
    global _app
    _app = QApplication.instance() or QApplication([])
    os.environ["MINTMAIL_QT_NO_WEBENGINE"] = "1"
    from mintmail.qt.window import MainWindow
    w = MainWindow(Config(os.path.join(tempfile.mkdtemp(), "c.json")), Cache(os.path.join(tempfile.mkdtemp(), "c.db")))
    calls, told = [], []
    w.sync = lambda quiet=False, only=None: calls.append(only)
    w.engine.due = lambda: []
    w._on_timer()
    w.engine.due = lambda: ["a1"]
    w._on_timer()
    assert calls == [["a1"]]
    w.engine.ids_of, w.engine.tell = (lambda mails: ["a1"] if mails else []), (lambda changed=(), folders=(): told.append(list(changed)))
    w._background = lambda fn, tag=None: fn() if tag is None else None
    w._busy = False
    w._on_peer({"changed": ["moi@exemple.be"], "folders": []})
    w._push_run()
    assert told == [[]]                                                       # annoncé par une autre machine : jamais renvoyé
    w._busy = False
    w._on_push("a1")
    w._push_run()
    assert told[-1] == ["a1"]                                                 # annoncé par le serveur : les autres sont prévenues
