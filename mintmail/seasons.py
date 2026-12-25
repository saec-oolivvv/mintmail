"""Période de l'année pour le bandeau d'accueil, SANS Qt : saisons, fêtes à date fixe et fêtes mobiles (Pâques calculé), message qui va avec."""
import datetime
from typing import NamedTuple, Optional

from .i18n import tr

DAY = datetime.timedelta(days=1)


class Period(NamedTuple):
    key: str                 # décor à dessiner
    text: str                # petite phrase ajoutée à la salutation ; "" : rien


def easter(year: int) -> datetime.date:
    """Dimanche de Pâques (calendrier grégorien, algorithme de Meeus)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return datetime.date(year, month, day + 1)


def season(d: datetime.date) -> str:
    """Saison météorologique (hémisphère nord)."""
    return ("winter", "spring", "summer", "autumn")[(d.month % 12) // 3]


def _countdown(d: datetime.date) -> str:
    year, days = d.year + 1, (datetime.date(d.year + 1, 1, 1) - d).days
    return (tr("demain, %d") % year) if days == 1 else tr("plus que %d jours avant %d") % (days, year)


def feast(d: datetime.date) -> Optional[Period]:
    """Fête du moment, ou None. Les fêtes se suivent sans se chevaucher : la première qui convient gagne."""
    md, e = (d.month, d.day), easter(d.year)
    if md == (12, 24):
        return Period("christmas", tr("bon réveillon"))
    if md == (12, 25):
        return Period("christmas", tr("joyeux Noël"))
    if (12, 10) <= md <= (12, 26):
        return Period("christmas", tr("joyeuses fêtes"))
    if (12, 27) <= md <= (12, 31):
        return Period("newyear", _countdown(d))
    if md <= (1, 6):
        return Period("newyear", tr("bonne année %d") % d.year)
    if (12, 4) <= md <= (12, 6):
        return Period("nicolas", tr("bonne Saint-Nicolas"))
    if (2, 12) <= md <= (2, 14):
        return Period("valentine", tr("bonne Saint-Valentin") if md == (2, 14) else "")
    if e - 9 * DAY <= d <= e + DAY:
        return Period("easter", tr("joyeuses Pâques") if d >= e else "")
    if md == (5, 1):
        return Period("mayday", tr("bon 1er mai"))
    if (10, 25) <= md <= (10, 31):
        return Period("halloween", tr("joyeux Halloween") if md == (10, 31) else "")
    return None


def period(d: datetime.date, feasts: bool = True) -> Period:
    return (feast(d) if feasts else None) or Period(season(d), "")
