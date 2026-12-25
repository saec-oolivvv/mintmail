"""Bandeau d'accueil : calendrier des saisons et des fêtes, décors, animation qui se repose."""
import datetime as dt
import time

import testenv  # noqa: F401
from mintmail import seasons as S

D = dt.date


def test_easter_is_right():
    known = {2000: (4, 23), 2008: (3, 23), 2011: (4, 24), 2024: (3, 31), 2025: (4, 20), 2026: (4, 5), 2027: (3, 28), 2038: (4, 25)}
    assert all(S.easter(y) == D(y, *md) for y, md in known.items())
    assert all(S.easter(y).weekday() == 6 and D(y, 3, 22) <= S.easter(y) <= D(y, 4, 25) for y in range(1950, 2100))


def test_feasts_come_and_go_on_their_dates():
    k = lambda *a: S.period(D(*a)).key
    assert [k(2026, 12, 3), k(2026, 12, 4), k(2026, 12, 6), k(2026, 12, 7), k(2026, 12, 10), k(2026, 12, 26)] == ["winter", "nicolas", "nicolas", "winter", "christmas", "christmas"]
    assert [k(2026, 12, 27), k(2027, 1, 6), k(2027, 1, 7), k(2027, 2, 11), k(2027, 2, 14), k(2027, 2, 15)] == ["newyear", "newyear", "winter", "winter", "valentine", "winter"]
    assert [k(2027, 3, 18), k(2027, 3, 19), k(2027, 3, 29), k(2027, 3, 30), k(2027, 5, 1)] == ["spring", "easter", "easter", "spring", "mayday"]
    assert [k(2026, 7, 14), k(2026, 10, 24), k(2026, 10, 31), k(2026, 11, 1)] == ["summer", "autumn", "halloween", "autumn"]
    assert S.period(D(2026, 12, 25), feasts=False) == ("winter", "")


def test_words_match_the_day():
    w = lambda *a: S.period(D(*a)).text
    assert w(2026, 12, 25) == "joyeux Noël" and w(2026, 12, 24) == "bon réveillon" and w(2026, 12, 12) == "joyeuses fêtes"
    assert w(2026, 12, 27) == "plus que 5 jours avant 2027" and w(2026, 12, 30) == "plus que 2 jours avant 2027" and w(2026, 12, 31) == "demain, 2027"
    assert w(2027, 1, 1) == "bonne année 2027" and w(2027, 3, 20) == "" and w(2027, 3, 28) == "joyeuses Pâques" and w(2027, 6, 1) == ""


def _hero(when, options=(True, True)):
    try:
        from PySide6.QtWidgets import QApplication
    except Exception:
        return None
    global _app
    _app = QApplication.instance() or QApplication([])
    from mintmail.qt import theme as T, ui_hero as H
    t = T.resolve({"theme": "dark"})
    h = H.Hero(lambda: t, now=lambda: when, options=lambda: options)
    h.resize(1300, 112)
    h.set_state("Boîte de réception", 3, 1)
    return h


def test_every_day_of_the_year_has_a_scene_that_paints_and_never_covers_the_text():
    from mintmail.qt import ui_decor as DE
    day, seen = D(2026, 1, 1), {}
    while day.year == 2026:
        seen.setdefault(S.period(day).key, day)
        day += S.DAY
    assert set(seen) == set(DE.DECORS)
    for key, day in seen.items():
        with_, without = (_hero(dt.datetime(day.year, day.month, day.day, 14), o) for o in ((True, True), (False, False)))
        if with_ is None:
            return
        a, b = with_.grab().toImage(), without.grab().toImage()
        assert a != b, key
        # sous le texte (premier quart), le fond reste sombre et uni : aucune neige ni fleur derrière les mots
        left = [a.pixelColor(x, y).lightness() for x in range(24, 38) for y in range(12, 100, 4)]
        assert max(left) - min(left) < 60 and max(left) < 175, (key, min(left), max(left))


def test_scenery_moves_then_rests_and_obeys_the_settings():
    h = _hero(dt.datetime(2026, 12, 25, 20))
    if h is None:
        return
    first = h.grab().toImage()
    h._t += 2.0
    assert h.grab().toImage() != first                                        # la neige a bougé
    h.isVisible = lambda: True
    h.window = lambda: type("W", (), {"isActiveWindow": lambda self: True})()
    h.wake()
    assert h._timer.isActive()
    h._until = time.monotonic() - 1
    h._tick()
    assert not h._timer.isActive()                                            # au repos après un moment : pas d'usure de batterie
    h._options = lambda: (True, False)
    h.wake()
    assert not h._timer.isActive()                                            # animation refusée
    h._options = lambda: (False, True)
    assert h.period().key == "" and h.period().text == ""


def test_narrow_banner_keeps_only_the_text():
    from mintmail.qt import ui_decor as DE
    h = _hero(dt.datetime(2026, 12, 25, 20))
    if h is None:
        return
    calls, orig = [], DE.paint
    DE.paint = lambda *a: calls.append(a[1])
    try:
        h.resize(480, 112)
        h.grab()
        assert calls == []
        h.resize(900, 112)
        h.grab()
        assert calls == ["christmas"]
    finally:
        DE.paint = orig
