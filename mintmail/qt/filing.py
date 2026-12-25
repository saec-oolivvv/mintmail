"""« Classer les messages » : tous ceux d'un expéditeur, d'un domaine, d'une conversation ou d'un objet, dans un dossier créé au besoin, avec ou sans sous-dossiers,
pour ceux déjà reçus et pour les prochains. Logique pure, sans Qt. Le tri se fait SUR LE SERVEUR : les messages jamais téléchargés sont classés aussi."""
import datetime
import re
from typing import Dict, List, NamedTuple, Optional, Tuple

from ..ai_engine import sanitize_folder_name
from ..i18n import tr
from ..util import normalize_subject
from . import assistant as AS
from . import automation as AU
from .viewmodel import dest_of

SEP = " › "
PUBLIC = ("gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "yahoo.fr", "icloud.com", "me.com", "msn.com", "skynet.be", "proximus.be",
          "telenet.be", "orange.fr", "free.fr", "gmx.net", "gmx.de", "web.de", "protonmail.com", "proton.me", "laposte.net", "wanadoo.fr", "sfr.fr")     # i18n: skip — messageries grand public


class Job(NamedTuple):
    aid: str                        # boîte concernée
    kind: str                       # sender | domain | thread | subject
    text: str                       # adresse, @domaine, identifiant de conversation ou mots de l'objet
    folder: str                     # chemin affiché (« Clients › Dupont »)
    split: str = "none"             # none | year | month | sender
    past: bool = True               # classer ceux de la boîte de réception
    archive: bool = False           # … et ceux des archives
    future: bool = True             # et les prochains (règle)


def kinds(msg) -> List[Tuple[str, str]]:
    who, dom = msg.sender_name or msg.sender_email, msg.sender_email.lower().split("@")[-1]
    out = [("sender", tr("Tous les messages de %s") % who)]
    if dom and dom not in PUBLIC:                          # « tout gmail.com » n'aurait pas de sens
        out.append(("domain", tr("Tout le domaine @%s") % dom))
    return out + [("subject", tr("Ceux dont l'objet contient…")), ("thread", tr("Cette conversation seulement"))]


def splits(kind) -> List[Tuple[str, str]]:
    out = [("none", tr("Tout ensemble")), ("year", tr("Un sous-dossier par année")), ("month", tr("Un sous-dossier par mois"))]
    return out + ([("sender", tr("Un sous-dossier par expéditeur"))] if kind in ("domain", "subject") else [])


def text_for(kind, msg) -> str:
    return {"sender": msg.sender_email.lower(), "domain": "@" + msg.sender_email.lower().split("@")[-1], "thread": getattr(msg, "thread_id", "") or msg.message_id,
            "subject": normalize_subject(msg.subject)}[kind]


def suggest(engine, kind, msg) -> str:
    """Dossier proposé : celui où cet expéditeur est déjà rangé, sinon un dossier du même nom, sinon un nouveau nom lisible."""
    text = text_for(kind, msg)
    for r in reversed(engine.config["rules"]):
        if r.get("action") == "move" and r.get("text", "").lower() == text.lower():
            return r.get("folder", "")
    if kind == "domain":
        parts = text[1:].split(".")
        name = parts[-3] if len(parts) > 2 and parts[-2] in ("co", "com", "org", "gov", "ac") else parts[-2] if len(parts) > 1 else parts[0]
        name = name[:1].upper() + name[1:]
    elif kind == "sender":
        name = msg.sender_name or msg.sender_email.split("@")[0]
    else:
        name = normalize_subject(msg.subject)
    name = sanitize_folder_name(re.sub(r"[\"'<>]", "", name))[:40].strip() or tr("À classer")
    for path in paths(engine, msg.account):
        if path.split(SEP)[-1].lower() == name.lower():
            return path
    return name


def paths(engine, aid) -> List[str]:
    """Dossiers de rangement de cette boîte (chemins affichés), sans les dossiers spéciaux."""
    return [e.get("path") or e.get("label") or e["name"] for e in engine.folder_entries(aid) if e.get("selectable", True) and not e.get("special")]


def clean_path(text) -> str:
    """Chemin tapé à la main (« Clients / Dupont » ou « Clients › Dupont ») remis en forme ; "" s'il ne contient aucun nom utilisable."""
    return SEP.join(p for p in (sanitize_folder_name(x) for x in re.split(r"[›/>\\]", text or "")) if p)


def exists(engine, aid, path) -> bool:
    return clean_path(path).lower() in {clean_path(p).lower() for p in paths(engine, aid)}


def ensure_path(engine, aid, path) -> Optional[Dict]:
    """Entrée du dossier, parents compris ; crée ce qui manque (réseau)."""
    entry, done = None, []
    for name in clean_path(path).split(SEP):
        done.append(name)
        want = SEP.join(done).lower()
        found = next((e for e in engine.folder_entries(aid) if e.get("selectable", True) and (e.get("path") or e.get("label") or e["name"]).lower() == want), None)
        entry = found or AS.create_folder(engine, aid, name, entry)
        if entry is None:
            return None
    return entry


def sub_name(split, when: datetime.date, sender="") -> str:
    if split == "year":
        return "%04d" % when.year
    if split == "month":
        return "%04d-%02d" % (when.year, when.month)
    if split == "sender":
        return sanitize_folder_name(sender) or tr("Sans nom")
    return ""


def rule_of(job: Job) -> Optional[dict]:
    """Règle pour les prochains messages. « exact » : adresse ou domaine entier (jamais anna@ dans joanna@) ; « show » : reste non lu, donc visible dans « Non lus »."""
    if job.kind == "thread":
        return None                                        # une conversation n'a pas de texte stable à surveiller
    r = {"field": "subject" if job.kind == "subject" else "from", "text": job.text, "action": "move", "folder": job.folder, "show": True}
    if job.kind != "subject":
        r["exact"] = True
    if job.split != "none":
        r["split"] = job.split
    return r


def set_rule(engine, job: Job) -> bool:
    """Ajoute la règle ; remplace un ancien classement du même expéditeur (sinon deux dossiers se disputeraient ses messages)."""
    r = rule_of(job)
    if r is None:
        return False
    old = engine.config["rules"]
    engine.config["rules"] = [x for x in old if not (x.get("action") == "move" and x.get("field") == r["field"] and x.get("text", "").lower() == r["text"].lower())] + [r]
    engine.config.save()
    return True


def sources(job: Job) -> List[str]:
    return ["inbox"] * bool(job.past) + ["archive"] * bool(job.archive)


def _known_ids(engine, job) -> List[str]:
    """Message-ID d'une conversation, d'après le cache (le serveur, lui, ne connaît pas les fils)."""
    return [m.message_id for m in engine.cache.thread_members(job.aid, job.text) if m.message_id] if job.kind == "thread" else []


def count(engine, job: Job) -> int:
    """Combien de messages sont concernés, sur le serveur (réseau)."""
    where = sources(job)
    return sum(len(x) for x in engine.backend(job.aid).find_matching(where, job.kind, job.text, _known_ids(engine, job)).values()) if where else 0


def run(engine, job: Job) -> Dict:
    """Exécute le classement (réseau, en fond). La règle est posée d'abord : un message qui arrive pendant le tri est déjà pris en compte."""
    path = clean_path(job.folder)
    if not path:
        raise ValueError(tr("Donnez un nom au dossier."))
    job = job._replace(folder=path)
    base = ensure_path(engine, job.aid, path)
    if base is None:
        raise ValueError(tr("Donnez un nom au dossier."))
    ruled, moved, dests = bool(job.future) and set_rule(engine, job), 0, {base["name"]}
    where = sources(job)
    if where:
        be = engine.backend(job.aid)
        found = be.find_matching(where, job.kind, job.text, _known_ids(engine, job))
        for real, items in found.items():
            by = {}
            for uid, when, sender in items:
                by.setdefault(sub_name(job.split, when, sender), []).append(uid)
            for sub, uids in sorted(by.items()):
                target = ensure_path(engine, job.aid, path + SEP + sub) if sub else base
                if target is not None and target["name"] != real:
                    moved += be.move_uids(real, uids, target["name"])
                    dests.add(target["name"])
        # le cache suit : la boîte (messages partis) et les dossiers d'arrivée (messages et état non lu)
        folders = [dest_of(e) for e in engine.folder_entries(job.aid) if e["name"] in dests]
        engine.sync(folders=tuple(where) + tuple(folders), only=[job.aid])
        engine.read_unread(job.aid, folders)
    engine.tell_all(job.aid)
    return {"moved": moved, "folder": path, "rule": ruled, "dest": dest_of(base)}


def result_text(res) -> str:
    n = res["moved"]
    text = (tr("1 message classé dans « %s »") % res["folder"]) if n == 1 else tr("%d messages classés dans « %s »") % (n, res["folder"])
    return text + (". " + tr("Les prochains suivront, toujours visibles dans « Non lus ».") if res["rule"] else "")
