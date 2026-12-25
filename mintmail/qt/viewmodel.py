"""Logique de l'interface Qt SANS Qt : vues, lignes de liste, HTML du lecteur, synchronisation, lecture d'un message.
S'appuie uniquement sur le moteur (store, backend, offline, htmlsafe, util) : testable partout."""
import re
import sys
import threading
import time
from typing import Dict, List, Tuple

from ..backend import is_retryable, make_backend
from .. import activity as AC
from .. import pollplan as PP
from .. import mailevents as ME
from .. import throttle as TH
from ..htmlsafe import reader_csp, sanitize
from ..i18n import tr
from ..offline import OfflineMixin
from ..util import format_time, html_to_text, text_to_html

DEMO_ACCOUNT = {"id": "demo", "name": "Démo", "email": "demo@mintmail.local", "demo": True,
                "signature_html": "<i>Envoyé avec MintMail</i>"}

# (clé de vue du cache, libellé) — mêmes libellés que l'interface GTK, donc déjà traduits
VIEWS: List[Tuple[str, str]] = [
    ("inbox", tr("Boîte de réception")), ("unread", tr("Non lus")), ("starred", tr("Favoris")),
    ("pinned", tr("Épinglés")), ("snoozed", tr("Reportés")), ("drafts", tr("Brouillons")),
    ("sent", tr("Envoyés")), ("archive", tr("Archives")), ("spam", "Spam"), ("trash", tr("Corbeille")),
]
COUNTED = {"inbox", "unread", "drafts", "snoozed"}          # vues qui affichent un compteur (Cache.counts)


def accounts_of(config) -> List[dict]:
    return config["accounts"] or [DEMO_ACCOUNT]


def row_info(m) -> Dict:
    """Ce que la liste affiche pour un message (version allégée suffisante)."""
    info = {"id": m.id, "sender": m.display_sender, "email": m.sender_email or "", "subject": m.subject or "", "snippet": (m.snippet or "").replace("\n", " "),
            "time": format_time(m.date) if m.date else "", "unread": bool(m.unread), "starred": bool(m.starred),
            "pinned": bool(m.pinned), "attachments": bool(m.attachments)}
    n = int(getattr(m, "thread_count", 1) or 1)
    info["count"] = n if n > 1 else 0                                          # messages de la conversation (0 = message seul)
    if n > 1:
        info["unread"] = bool(getattr(m, "thread_unread", m.unread))          # un fil est en gras tant qu'un de ses messages est non lu
    return info


def older_folder(view_key) -> str:
    """Dossier à compléter par « messages plus anciens » pour cette vue ; "" si la vue n'est pas un dossier (favoris, reportés…)."""
    return view_key if view_key in ("inbox", "sent", "archive", "trash", "spam", "drafts") or str(view_key).startswith("f:") else ""


def list_view(cache, view="inbox", account="all", search="", limit=400, threads=False, category=None):
    """Messages d'une vue (cache.query), du plus récent au plus ancien ; threads=True : un message par conversation (le plus récent)."""
    return cache.query(view=view, account=account, search=search, limit=limit, threads=threads, category=category)


def inbox_groups(cache, config, account, key, threads, limit=400, accounts=None):
    """Boîte de réception avec groupes : (messages à afficher, non lus par groupe, groupeur). `key` : None = boîte principale
    (les groupes en mode « grouper » en sortent), 'all' = tout, ou un groupe (pinned, mine, invite, reply, notif, news)."""
    from .. import groups as G
    gr = G.Grouper(config, cache, accounts)
    if key == "all" and not threads:
        raw = cache.query("inbox", account, limit=limit, threads=False)
        shown = raw
    else:
        raw = cache.query("inbox", account, limit=2000, threads=threads)
        shown = G.filter_view(gr, raw, key)[:limit]
    unread = cache.query("inbox", account, unread_only=True, limit=2000, threads=False)
    gr.digest = G.digest(gr, raw) if key is None else {}
    return shown, gr.counts(unread), gr


def grouped(config, view, search="") -> bool:
    """Conversations affichées ? Comme en GTK : réglage « threads », jamais pendant une recherche ni dans Brouillons / Boîte d'envoi."""
    return bool(config.get("threads", True)) and not (search or "").strip() and view not in ("drafts", "outbox")


def expand_threads(cache, msgs, enabled=True):
    """Une action sur une conversation vaut pour tous ses messages du même dossier (le message cliqué reste en premier)."""
    if not (enabled and any(getattr(m, "thread_count", 1) > 1 for m in msgs)):
        return list(msgs)
    out, seen = [], set()
    for m in msgs:
        group = [m]
        if getattr(m, "thread_count", 1) > 1 and getattr(m, "thread_id", ""):
            group += [x for x in cache.thread_members(m.account, m.thread_id) if x.folder == m.folder and x.id != m.id]
        for x in group:
            if x.id not in seen:
                seen.add(x.id)
                out.append(x)
    return out


def counts(cache, account="all") -> Dict[str, int]:
    c = cache.counts(account)
    return {k: c.get(k, 0) for k in COUNTED}


def is_dmarc_report(msg) -> bool:
    """Rapport DMARC quotidien d'un fournisseur (Google, Microsoft, Yahoo…) : un objet normalisé et un fichier compressé, sans texte."""
    return bool(re.match(r"\s*(?:\[[^\]]*\]\s*)?report domain:.*report-id", msg.subject or "", re.I)) and bool(msg.attachments)


def empty_notice(msg) -> str:
    """Texte affiché quand un message n'en contient pas : une page blanche ressemble à une panne."""
    if (msg.text or "").strip() or (msg.html and (re.search(r"<(img|svg|video|object|embed)\b", msg.html, re.I) or html_to_text(msg.html).strip())):
        return ""
    lines = [tr("Ce message ne contient pas de texte.")]
    names = [str(a["filename"]) for a in msg.attachments or [] if a.get("filename")]
    if names:
        lines.append(tr("Contenu joint : %s") % ", ".join(names[:5]) + ("…" if len(names) > 5 else ""))
    if is_dmarc_report(msg):
        lines.append(tr("C'est un rapport automatique (DMARC) sur les e-mails envoyés au nom de votre domaine. Il n'y a rien à répondre."))
    return "\n\n".join(lines)


def render_html(msg, load_images=False, dark=False) -> str:
    """Page affichée par le lecteur : HTML assaini (liste blanche) + CSP stricte ; texte brut converti sinon. Même règles que le lecteur GTK."""
    empty = empty_notice(msg)
    if msg.html and not empty:
        body = sanitize(msg.html, keep_style=True, allow_remote_images=load_images)
        return ('<html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="' + reader_csp(load_images) + '">'
                '<meta name="viewport" content="width=device-width">'
                '<style>html{background:#fff;color:#111}body{margin:0;padding:18px 22px;'
                'font-family:system-ui,Arial,sans-serif;font-size:14px;word-wrap:break-word}'
                'img{max-width:100%%;height:auto}table{max-width:100%%;}pre{white-space:pre-wrap}'
                'blockquote{border-left:3px solid #ccc;margin-left:0;padding-left:12px;color:#555}'
                '</style></head><body>%s</body></html>' % body)
    bg, fg = ("#1f2229", "#e8eaed") if dark else ("#ffffff", "#1f2328")
    return ('<html><head><meta charset="utf-8"><style>html{background:%s;color:%s}body{margin:0;padding:18px 22px;'
            'font-family:system-ui,Arial,sans-serif;font-size:14px;line-height:1.6}a{color:#3b82f6}</style></head><body>%s</body></html>'
            % (bg, fg, text_to_html(empty or msg.text or "")))


def header_lines(msg) -> Dict[str, str]:
    return {"from": "%s <%s>" % (msg.sender_name, msg.sender_email) if msg.sender_name else msg.sender_email,
            "to": msg.to, "subject": msg.subject, "date": time.strftime("%d/%m/%Y %H:%M", time.localtime(msg.date)) if msg.date else ""}


def info_facts(msg, accounts, thread_count=0, level=0, waiting=None):
    """Lignes de la colonne « Informations » du lecteur : [(libellé, valeur)] — boîte, dossier, date complète, catégorie, pièces jointes, conversation."""
    from .. import groups as G
    from .. import priority as PR
    from ..util import format_full, human_size
    acc = next((a for a in accounts if a["id"] == msg.account), None)
    rows = []
    if acc:
        rows.append((tr("Boîte"), acc.get("email") or acc.get("name") or ""))
    folder = dict(VIEWS).get(msg.folder) or msg.folder
    if folder:
        rows.append((tr("Dossier"), folder))
    if msg.date:
        rows.append((tr("Reçu le") if msg.folder != "sent" else tr("Envoyé le"), format_full(msg.date)))
    cat = {"people": tr("Personnes"), "notif": G.label("notif"), "news": G.label("news")}.get(msg.category)
    if cat:
        rows.append((tr("Catégorie"), cat))
    atts = [a for a in msg.attachments or [] if isinstance(a, dict)]
    if atts:
        rows.append((tr("Pièces jointes"), "%d · %s" % (len(atts), human_size(sum(int(a.get("size") or 0) for a in atts)))))
    if thread_count > 1:
        rows.append((tr("Conversation"), tr("%d messages") % thread_count))
    if level:
        rows.append((tr("Priorité"), PR.label(level)))
    if waiting is not None:
        from .. import nudge as NU
        rows.append((tr("Réponse"), NU.waiting_text(waiting)))
    return rows


def recipients_text(msg, accounts) -> Dict[str, str]:
    """Destinataires affichés dans le lecteur : « À », « Cc » et la boîte (adresse du compte) qui a reçu le message."""
    from email.utils import getaddresses
    def fmt(h):
        out = []
        for name, addr in getaddresses([h or ""]):
            if addr:
                out.append("%s <%s>" % (name, addr) if name and name.lower() != addr.lower() else addr)
        return ", ".join(out)
    box = ""
    for a in accounts or []:
        if a.get("id") == msg.account:
            box = a.get("email", "") or ""
    return {"to": fmt(msg.to), "cc": fmt(getattr(msg, "cc", "")), "box": box}


SPECIAL = {"INBOX": "inbox", "Drafts": "drafts", "Sent": "sent", "Archive": "archive", "Spam": "spam", "Trash": "trash"}
LOGICAL = {"inbox", "sent", "drafts", "archive", "spam", "trash"}


def dest_of(entry) -> str:
    """Identifiant de destination d'un dossier : nom logique (sent, trash…) ou « f:<nom réel> » — identique à l'interface GTK."""
    return entry["special"] if entry.get("special") in LOGICAL else "f:" + entry["name"]


def _known(eng, account, folder):
    """{uid: id} des messages connus de ce dossier, SANS ceux déplacés ici à l'instant : un message envoyé vers la Corbeille garde encore l'UID de
    son dossier d'origine ; mêlé aux UID de la Corbeille, il prenait l'état lu / favori d'un autre message et masquait une copie de même numéro."""
    held = _held(eng)
    try:
        return eng.cache.uids(account, folder, exclude=held)
    except TypeError:                                              # cache sans ce paramètre (tests, anciens appels) : filtre après coup
        return {u: i for u, i in eng.cache.uids(account, folder).items() if i not in held}


def _held(eng):
    """Messages à ne pas recréer depuis une réponse du serveur (moteurs de test sans suivi : seulement les actions en attente)."""
    f = getattr(eng, "held_ids", None)
    return f() if f else (eng.pending_ids() if hasattr(eng, "pending_ids") else set())


class Engine(OfflineMixin):
    """Moteur sans interface : comptes, serveurs, actions en file, synchronisation. Une instance par fenêtre."""

    def __init__(self, config, cache):
        self.config, self.cache = config, cache
        self._backends: Dict[str, object] = {}
        self.folder_unread: Dict[tuple, int] = {}              # (compte, dossier) → non lus annoncés par le serveur
        self.watch_fn = None                                    # fonction(adresse) → cette machine doit-elle la surveiller ? (veille partagée, voir p2p)
        self.signal_fn = None                                   # fonction(boîtes changées, dossiers changés) : prévient les autres machines
        self.last_sync, self._slow, self._told = {}, {}, {}                     # compte → (heure, erreur) ; compte → heure jusqu'à laquelle ménager son serveur
        self.event_sink = None                                  # fonction(liste d'événements) : prévient vos autres machines (réseau local) tout de suite

    def accounts(self):
        return accounts_of(self.config)

    def backend(self, aid):
        if aid not in self._backends:
            acc = next((a for a in self.accounts() if a["id"] == aid), None)
            if acc is None:
                raise RuntimeError("compte introuvable")
            if not acc.get("demo") and acc.get("auth") != "oauth2" and not self.config.password(aid):
                if sys.platform == "darwin":
                    raise RuntimeError(tr("Mot de passe du compte « %s » introuvable : saisissez-le à nouveau dans Paramètres → Comptes.") % (acc.get("email") or aid))
                raise RuntimeError(tr("Mot de passe du compte « %s » introuvable : le trousseau est inaccessible depuis cet environnement (installez « keyring » dans le venv, ou créez-le avec --system-site-packages).") % (acc.get("email") or aid))
            self._backends[aid] = make_backend(acc, self.config)
        return self._backends[aid]

    def drop_backends(self):
        """Repart sur des connexions neuves. Les anciennes sont fermées EN FOND : fermer attend la fin de la relève en cours et la réponse de chaque serveur,
        ce qui figeait la fenêtre après l'ajout ou la modification d'une adresse."""
        import threading
        old, self._backends = list(self._backends.values()), {}

        def close(be):
            try:
                be.close()
            except Exception:
                pass
        for be in old:
            threading.Thread(target=close, args=(be,), daemon=True).start()

    # -- messages plus anciens, message d'origine, brouillons du serveur (à appeler hors du fil de l'interface)
    def load_older(self, folder, account="all", count=60):
        """Télécharge les messages suivants d'un dossier. Retourne (ajoutés, restants sur le serveur)."""
        added, left = [], 0
        for a in self.accounts():
            if account not in ("all", a["id"]) or a.get("demo"):
                continue
            msgs, more = self.backend(a["id"]).fetch_older(folder, _known(self, a["id"], folder), count)
            held = _held(self)
            added += [m for m in msgs if m.id not in held]
            left += more
        self.cache.upsert_many(added)
        return len(added), left

    def raw_message(self, msg) -> bytes:
        if msg.uid <= 0 or not msg.real_folder or not hasattr(self.backend(msg.account), "fetch_raw"):
            raise RuntimeError(tr("Ce message n'est pas encore sur le serveur."))
        return self.backend(msg.account).fetch_raw(msg)

    def push_draft(self, out, local_id, old=None) -> bool:
        """Range un brouillon sur le serveur puis retire la copie locale et la version précédente. En cas d'échec, la copie locale reste."""
        be = self.backend(out.account)
        if not hasattr(be, "save_draft") or not be.save_draft(out):
            return False
        self.cache.delete(local_id)
        if old is not None:
            self.drop_draft(old)
        self.sync(folders=("drafts",), only=[out.account])
        return True

    def drop_draft(self, msg):
        """Retire du serveur un brouillon envoyé, remplacé ou supprimé (par la file d'actions : rejoué plus tard si le réseau manque)."""
        return self.run_ops(self.delete_forever([msg]))

    # -- réception instantanée (IMAP IDLE)
    def start_push(self, on_change):
        """Un fil par compte IMAP : le serveur prévient dès qu'un message arrive (IDLE) et `on_change()` est appelé (depuis ce fil : ne touchez pas à l'interface).
        Sans effet pour les comptes de démonstration ou sans IDLE ; le relevé périodique reste le filet de sécurité."""
        import threading
        self.stop_push()
        self._push_stop = threading.Event()
        self._push_threads = []

        self.push_state = {}
        stop = self._push_stop                                  # propre à ce démarrage : un ancien fil ne suit jamais le nouveau signal

        def run(aid):
            be = None
            def state(st):
                if self.push_state.get(aid) != st:
                    who = self._who(aid)
                    AC.LOG.add(AC.OK if st == "ok" else AC.INFO if st == PP.OTHER else AC.WARN, (tr("Réception instantanée active : %s") % who) if st == "ok"
                               else (tr("%s : veillée par une autre de vos machines") % who) if st == PP.OTHER else tr("Réception instantanée de %s : %s") % (who, st), aid)
                    if st == "ok" and self.push_state.get(aid) is not None:      # reconnectée, ou veille reprise à une autre machine : rattraper ce qui a été manqué
                        self.push_state[aid] = st
                        on_change(aid)
                self.push_state[aid] = st
            class Until:                                         # s'arrête à la fermeture, ou dès qu'une autre machine doit veiller
                @staticmethod
                def is_set():
                    return stop.is_set() or not self.watches(aid)

                @staticmethod
                def wait(seconds):
                    end = time.time() + seconds
                    while time.time() < end and not Until.is_set():
                        stop.wait(min(3.0, max(0.05, end - time.time())))
                    return Until.is_set()
            while not stop.is_set():
                if not self.watches(aid):                        # une autre de vos machines veille : aucune connexion d'ici
                    state(PP.OTHER)
                    stop.wait(5)
                    continue
                try:
                    be = self.backend(aid)
                    if getattr(be, "demo", False) or not hasattr(be, "watch"):
                        return
                    try:
                        be.watch(lambda: on_change(aid), Until, state)
                    except TypeError:                                # moteur sans suivi d'état (démonstration, tests)
                        be.watch(lambda: on_change(aid), Until)
                except Exception as e:
                    state("erreur : %s" % str(e)[:80])
                if not stop.is_set() and self.watches(aid):
                    Until.wait(max(30, int(getattr(be, "cooldown_left", lambda: 0)())))      # mot de passe absent, réseau coupé, frein anti-blocage… : on réessaie plus tard
        for acc in self.accounts():
            if not acc.get("demo"):
                t = threading.Thread(target=run, args=(acc["id"],), daemon=True)
                t.start()
                self._push_threads.append(t)

    def push_summary(self):
        """Texte d'état de la réception instantanée, par compte (info-bulle du bouton de relevé)."""
        names = {a["id"]: a.get("name") or a["email"] for a in self.accounts()}
        st = getattr(self, "push_state", {})
        if not st:
            return tr("Réception instantanée : inactive")
        return tr("Réception instantanée :") + "\n" + "\n".join("%s %s" % ("✔" if v in ("ok", PP.OTHER) else "✖", names.get(k, k) + ("" if v == "ok" else " — " + (tr("veillée par une autre de vos machines") if v == PP.OTHER else v))) for k, v in sorted(st.items()))

    # -- veille partagée : une seule machine surveille chaque adresse, les autres attendent son signal
    def watches(self, aid) -> bool:
        acc = next((a for a in self.accounts() if a["id"] == aid), None)
        try:
            return acc is None or self.watch_fn is None or bool(self.watch_fn(acc.get("email", "")))
        except Exception:
            return True

    def able(self):
        """Adresses que cette machine relève sans erreur : seules celles-là peuvent lui être confiées."""
        return [a["email"] for a in self.accounts() if not a.get("demo") and a.get("email") and not self.last_sync.get(a["id"], (0, ""))[1]]

    def ids_of(self, emails):
        want = {str(e).lower() for e in emails or ()}
        return [a["id"] for a in self.accounts() if (a.get("email") or "").lower() in want]

    def tell(self, changed=(), folders=()):
        """Prévient les autres machines des boîtes (identifiants de compte) qui viennent de changer, si c'est bien à nous de les surveiller."""
        if self.signal_fn is None:
            return
        mail = {a["id"]: a.get("email", "") for a in self.accounts()}
        pick = lambda ids: [mail[i] for i in ids if mail.get(i) and self.watches(i)]
        c, f = pick(changed), pick(folders)
        if c or f:
            for i in changed:
                self._told[i] = time.time()
            self.signal_fn(c, f)

    def read_unread(self, aid, folders):
        """Télécharge TOUS les non lus de ces dossiers, aussi anciens soient-ils (réseau) : après un classement, aucun ne doit manquer dans « Non lus »."""
        for f in folders:
            kn = _known(self, aid, f)
            msgs, flags, present, _min = self.backend(aid).sync(f, kn, limit=60, unseen=True)
            held = _held(self)
            self.cache.upsert_many([m for m in msgs if m.id not in held])
            self._apply_flags(kn, flags)
            gone = [mid for uid, mid in kn.items() if present is not None and uid not in present]
            if gone:
                self.cache.delete_many(gone)

    def tell_all(self, aid):
        """Prévient les autres machines d'un changement fait D'ICI (classement), que cette boîte soit surveillée par nous ou non."""
        mail = next((a.get("email") for a in self.accounts() if a["id"] == aid), "")
        if self.signal_fn is not None and mail:
            self._told[aid] = time.time()
            self.signal_fn([mail], [mail])

    def due(self, now=None):
        """Comptes dont la relève complète de contrôle est arrivée à échéance."""
        now = time.time() if now is None else now
        st = getattr(self, "push_state", {})
        out = []
        for a in self.accounts():
            if a.get("demo"):
                out.append(a["id"])
                continue
            state = st.get(a["id"]) if self.watches(a["id"]) else PP.OTHER
            wait = PP.interval(a, state, self.config.get("refresh_minutes"), now < self._slow.get(a["id"], 0))
            if now - self.last_sync.get(a["id"], (0, ""))[0] >= wait:
                out.append(a["id"])
        return out

    def rest(self):
        """Ferme les connexions inutilisées (en fond) ; plus vite pour les boîtes veillées ailleurs."""
        for aid, be in list(self._backends.items()):
            if hasattr(be, "prune"):
                be.prune(40, act=120 if self.watches(aid) else 45)       # les contrôles périodiques ne laissent pas de seconde connexion ouverte

    def stop_push(self):
        ev = getattr(self, "_push_stop", None)
        if ev is not None:
            ev.set()

    # -- lecture
    def open_message(self, mid):
        """Message complet ; s'il était non lu : marqué lu ici et sur le serveur (action en file, rejouée hors ligne si besoin)."""
        m = self.cache.get(mid)
        if m is not None and m.unread:
            self.cache.update_many([mid] + self.twins([m]), unread=False)
            self.op_enqueue("flags", [m], seen=True)
            m.unread = False
        return m

    def set_unread(self, mid, unread):
        m = self.cache.get(mid)
        if m is not None:
            self.set_flag([m], "unread", unread)

    # -- réseau (à appeler hors du fil de l'interface)
    def flush(self):
        """Rejoue les actions en attente. Retourne (réussies, erreurs, hors_ligne).
        Même verrou que run_ops : la relève automatique et un geste de la personne ne peuvent plus envoyer la même action deux fois
        (le second envoi échouait, le message était annoncé « refusé » puis restauré : il fallait supprimer deux fois)."""
        return self.run_ops([]) if self.cache.ops_count() else ([], [], False)

    def sync(self, folders=("inbox", "sent"), limit=60, only=None):
        """Nouveaux messages, drapeaux et suppressions du serveur. Retourne (nombre de nouveaux messages non lus, erreurs).
        only : identifiants de comptes à relever (relevé rapide déclenché par le serveur) ; None : tous.
        Les comptes sont relevés EN PARALLÈLE : un serveur lent ou en panne ne retarde plus les autres, et `on_progress` (si défini) est appelé dès qu'une boîte
        a reçu du nouveau, pour que l'interface l'affiche sans attendre la fin. Chaque erreur est précédée de l'adresse de la boîte concernée."""
        from concurrent.futures import ThreadPoolExecutor
        accounts = [a for a in self.accounts() if only is None or a["id"] in only]

        def one(a):
            fresh, errors = 0, []
            before = bool(self.last_sync.get(a["id"], (0, ""))[0])
            who = a.get("email") or a.get("name") or a["id"]
            key = ("sync", a["id"])
            AC.LOG.start(key, tr("Relève de %s…") % who, a["id"])
            try:
                be = self.backend(a["id"])
            except Exception as e:
                self.last_sync[a["id"]] = (time.time(), str(e))
                AC.LOG.finish(key, AC.ERR, "%s : %s" % (who, e), a["id"])
                return 0, ["%s : %s" % (who, e)]
            changed = False
            n_new = n_gone = n_held = 0
            for f in folders:
                try:
                    kn = _known(self, a["id"], f)
                    msgs, flags, present, minuid = be.sync(f, kn, limit=limit)
                except Exception as e:
                    errors.append("%s : %s" % (who, e))
                    if not getattr(e, "cooldown", False):          # frein anti-blocage : déjà signalé une fois, inutile de le répéter par dossier
                        AC.LOG.add(AC.ERR, "%s (%s) : %s" % (who, f, str(e)[:100]), a["id"])
                    if getattr(e, "cooldown", False):
                        break
                    continue
                if not any(x["id"] == a["id"] for x in self.accounts()):
                    break                          # boîte retirée pendant la relève : ne pas ramener ses messages
                held = _held(self)                 # déplacés / supprimés ICI (en attente, ou à l'instant) : calculé APRÈS la réponse du serveur, qui peut dater d'avant le geste
                kept = [m for m in msgs if m.id not in held]
                n_held += len(msgs) - len(kept)
                msgs = kept
                self.cache.upsert_many(msgs)
                self._apply_flags(kn, flags)
                known = set(kn.values())
                n_new += sum(1 for m in msgs if m.id not in known)
                changed = changed or bool(msgs)
                if present is not None:
                    gone = [mid for uid, mid in kn.items() if uid >= minuid and uid not in present]
                    if gone:
                        self.cache.delete_many(gone)
                        n_gone += len(gone)
                        changed = True
                if kn or before:                       # boîte vidée : ses nouveaux messages comptent aussi (seule la toute première relève est muette)
                    fresh += sum(1 for m in msgs if m.unread and m.folder == "inbox")
            if n_held:
                AC.LOG.add(AC.INFO, AC.count_text(n_held, tr("%d message supprimé ou déplacé ici : le serveur le liste encore, il n'est pas ramené"),
                                                  tr("%d messages supprimés ou déplacés ici : le serveur les liste encore, ils ne sont pas ramenés")), a["id"])
            self.last_sync[a["id"]] = (time.time(), errors[0].split(" : ", 1)[-1] if errors else "")      # état montré dans Paramètres → Comptes
            if any(TH.classify(x) == TH.BUSY for x in errors):
                self._slow[a["id"]] = time.time() + 7200                       # le serveur trouve qu'on insiste : deux heures de cadence réduite
            if not errors:
                AC.LOG.finish(key, AC.OK, AC.sync_summary(who, n_new, n_gone, 0), a["id"])
            else:
                AC.LOG.finish(key)
            if changed and time.time() - self._told.get(a["id"], 0) > 20:       # trouvé par la relève de contrôle : les autres machines l'apprennent aussi
                self.tell(changed=[a["id"]])
            if changed and getattr(self, "on_progress", None):
                try:
                    self.on_progress()
                except Exception:
                    pass
            return fresh, errors

        if not accounts:
            return 0, []
        with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as pool:
            results = list(pool.map(one, accounts))
        return sum(r[0] for r in results), [e for r in results for e in r[1]]

    def _apply_flags(self, kn, flags):
        """Lu / favori lus sur le serveur. L'épingle n'est pas touchée ici (gérée par l'interface GTK jusqu'à l'étape suivante)."""
        pending = {i for op in self.cache.ops_pending(limit=1000) for it in op["payload"].get("items", []) for i in [it["id"]]}
        ups: Dict[tuple, list] = {}
        for uid, fl in flags.items():
            mid = kn.get(uid)
            if mid and mid not in pending:          # une action locale en attente prime sur l'état du serveur
                ups.setdefault((fl[0], fl[1]), []).append(mid)
        for (unread, starred), ids in ups.items():
            self.cache.update_many(ids, unread=unread, starred=starred)

    # -- dossiers
    def folder_entries(self, aid):
        """Dossiers du compte connus (relevés sur le serveur), sinon les six dossiers de base."""
        ents = (self.config.get("folders") or {}).get(aid)
        return ents or [{"name": n, "label": n, "depth": 0, "special": k, "selectable": True} for n, k in SPECIAL.items()]

    def nav_folders(self):
        """Dossiers de rangement (hors dossiers spéciaux, déjà dans les vues) : [(destination, libellé, profondeur, compte)]."""
        out, many = [], len(self.accounts()) > 1
        for a in self.accounts():
            for e in self.folder_entries(a["id"]):
                if e.get("selectable", True) and e.get("special") not in LOGICAL:
                    label = e.get("label") or e["name"]
                    out.append((dest_of(e), ("%s › %s" % (a.get("name") or a["email"], label)) if many else label, e.get("depth", 0), a["id"]))
        return out

    def move_targets(self, aid):
        """Destinations proposées pour déplacer un message de ce compte : [(destination, libellé)]."""
        return [(dest_of(e), e.get("label") or e["name"]) for e in self.folder_entries(aid) if e.get("selectable", True)]

    def refresh_folder_counts(self):
        """Non lus de chaque dossier de rangement, relevés sur le serveur (réseau : en fond). Retourne True si un chiffre a changé."""
        changed = False
        for a in self.accounts():
            if a.get("demo"):
                continue
            names = [e["name"] for e in self.folder_entries(a["id"]) if e.get("selectable", True)][:60]
            try:
                status = self.backend(a["id"]).folder_status(names)
            except Exception:
                continue
            for name, (_n, unseen) in status.items():
                if self.folder_unread.get((a["id"], name)) != unseen:
                    self.folder_unread[(a["id"], name)], changed = unseen, True
        return changed

    def live_check(self):
        """Veille légère (STATUS : boîte de réception et envoyés de chaque boîte, toutes en parallèle) : retourne les boîtes dont l'état a changé depuis le dernier
        passage (message arrivé, supprimé, déplacé, lu ailleurs). Complète IDLE (perdu, bloqué par un pare-feu, serveur sans IDLE) : le changement est vu en quelques secondes."""
        from concurrent.futures import ThreadPoolExecutor
        sigs = self.__dict__.setdefault("_live_sigs", {})
        st, now = getattr(self, "push_state", {}), time.time()
        full = now - self.__dict__.get("_live_full", 0) >= 170                 # les boîtes à réception instantanée ne sont revérifiées que de temps en temps
        if full:
            self._live_full = now
        accounts = [a for a in self.accounts() if not a.get("demo") and self.watches(a["id"]) and now >= self._slow.get(a["id"], 0)
                    and (full or st.get(a["id"]) != "ok")]

        def one(a):
            names = {"INBOX"} | {e["name"] for e in self.folder_entries(a["id"]) if e.get("special") == "sent" and e.get("selectable", True)}
            try:
                return a["id"], self.backend(a["id"]).folder_signature(sorted(names))
            except Exception:
                return a["id"], None
        if not accounts:
            return []
        with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as pool:
            results = list(pool.map(one, accounts))
        changed = []
        for aid, sig in results:
            if sig is None:
                continue
            if aid in sigs and sigs[aid] != sig:
                changed.append(aid)
            sigs[aid] = sig
        return changed

    def run_absence(self, limit=40):
        """Réponses d'absence : pour chaque message reçu pendant l'absence sur une boîte concernée, une seule réponse par expéditeur.
        Retourne le nombre de réponses envoyées ; un échec d'envoi n'est pas noté (nouvel essai à la synchronisation suivante)."""
        from .. import absence as AB
        from . import composing as C
        a = AB.settings(self.config)
        if AB.state(a) != "active":
            return 0
        log = AB.prune(self.config.get("absence_log"), a)
        sent = 0
        accounts = self.accounts()
        for acc in AB.targets(a, accounts):
            own = AB.own_addresses(self.config, acc)
            for msg in self.cache.query("inbox", acc["id"], limit=200):
                if sent >= limit or not AB.should_reply(a, msg, own, self.config, log):
                    continue
                out = C.absence_outgoing(self.config, accounts, a, msg)
                if out is None:
                    continue
                try:
                    self.backend(acc["id"]).send(out)
                except Exception:                                   # hors ligne, refus : on réessaiera
                    continue
                log[AB.log_key(msg)] = time.time()                 # noté tout de suite : jamais deux réponses au même expéditeur
                sent += 1
        self.config["absence_log"] = log
        self.config.save()
        return sent

    def sync_changed_folders(self, budget=8, only=None):
        """Tous les dossiers de toutes les boîtes (Archive, Spam, Corbeille, vos dossiers…) : interroge l'état de chacun (STATUS, léger) ; un dossier jamais lu
        ou dont l'état a changé (tri fait sur un autre poste) est relu en entier — messages récents et TOUS les non lus ; ceux partis ailleurs disparaissent d'ici.
        `budget` dossiers relus au plus par passage, pour ne pas retarder la boîte de réception : le reste suit aux passages suivants.
        Retourne True si le cache a changé."""
        sigs, changed = self.__dict__.setdefault("_folder_sigs", {}), False
        seen, moved = self.__dict__.setdefault("_folders_seen", set()), []     # premier passage : toujours, même si une autre machine veille
        for a in self.accounts():
            if a.get("demo") or (only is not None and a["id"] not in only) or (only is None and a["id"] in seen and not self.watches(a["id"])):
                continue
            if time.time() < self._slow.get(a["id"], 0) and a["id"] in seen:
                continue
            known = a["id"] in seen
            seen.add(a["id"])
            prone = PP.is_prone(a)
            ents = [e for e in self.folder_entries(a["id"]) if e.get("selectable", True) and not (prone and PP.is_virtual(e.get("path") or e["name"]))]
            ents = ents[:PP.plan([a], getattr(self, "push_state", {}))["max_folders"]]
            logical = {e["name"]: dest_of(e) for e in ents}
            warned = self.__dict__.setdefault("_spam_warned", set())
            if ents and "spam" not in logical.values() and a["id"] not in warned:
                warned.add(a["id"])
                AC.LOG.add(AC.WARN, tr("%s : le serveur ne propose aucun dossier Spam. Sur Gmail : Paramètres → Libellés → Spam → « Afficher dans IMAP », puis relancez MintMail.") % (a.get("email") or a["id"]), a["id"])
            try:
                be = self.backend(a["id"])
                status = be.folder_signature(list(logical))
            except Exception:
                continue
            for name, sig in status.items():
                key, lg = (a["id"], name), logical[name]
                self.folder_unread[key] = sig[1]
                if sigs.get(key) == sig:
                    continue
                if lg in ("inbox", "sent"):                                 # déjà relevés par la synchronisation principale (et IDLE pour la boîte de réception)
                    sigs[key] = sig
                    continue
                if budget <= 0:
                    continue
                budget -= 1
                try:
                    kn = _known(self, a["id"], lg)
                    msgs, flags, present, _min = be.sync(lg, kn, limit=60, unseen=(lg != "drafts"))      # un brouillon est toujours « lu »
                except Exception as e:
                    ew = self.__dict__.setdefault("_folder_err", {})
                    if ew.get(key) != str(e)[:60]:                               # une seule ligne par erreur : le journal montre pourquoi un dossier (Spam…) reste vide
                        ew[key] = str(e)[:60]
                        AC.LOG.add(AC.WARN, tr("%s — dossier %s illisible : %s") % (a.get("email") or a["id"], lg.split(":", 1)[-1], str(e)[:100]), a["id"])
                    continue                                                 # on réessaiera au prochain passage
                sigs[key] = sig
                held = _held(self)
                msgs = [m for m in msgs if m.id not in held]
                self.cache.upsert_many(msgs)
                self._apply_flags(kn, flags)
                gone = [mid for uid, mid in kn.items() if present is not None and uid not in present]
                if gone:
                    self.cache.delete_many(gone)
                changed = changed or bool(msgs or gone or flags)
                if known and only is None and a["id"] not in moved:
                    moved.append(a["id"])
                if msgs or gone:
                    AC.LOG.add(AC.INFO, tr("%s — dossier %s : %d nouveau(x), %d retiré(s) du serveur") % (a.get("email") or a["id"], lg.split(":", 1)[-1], len(msgs), len(gone)), a["id"])
        if moved:
            self.tell(folders=moved)
        return changed

    def refresh_folders(self):
        """Relit l'arborescence sur le serveur (fond). Retourne True si elle a changé."""
        tree, changed = dict(self.config.get("folders") or {}), False
        for a in self.accounts():
            if a.get("demo"):
                continue
            try:
                ents = self.backend(a["id"]).list_folders()
            except Exception:
                continue
            if ents and ents != tree.get(a["id"]):
                tree[a["id"]], changed = ents, True
        if changed:
            self.config["folders"] = tree
            self.config.save()
        return changed

    # -- actions sur des messages (cache d'abord, serveur ensuite : rien n'est perdu hors ligne)
    def twins(self, msgs):
        """Autres exemplaires des mêmes messages sur Gmail : un message y porte plusieurs étiquettes et paraît dans plusieurs dossiers, mais il est unique.
        Ailleurs, deux exemplaires sont deux messages distincts : on n'y touche pas."""
        out = []
        for a in self.accounts():
            if "gmail" in a.get("imap_host", "") or "googlemail" in a.get("imap_host", ""):
                mine = [m for m in msgs if m.account == a["id"]]
                if mine:
                    out += self.cache.same_message(a["id"], mine)
        return out

    def move(self, msgs, dest):
        """Déplace dans le cache tout de suite ; retourne les identifiants d'actions à exécuter (finish_move, en fond)."""
        if dest in ("trash", "spam"):                        # Gmail le retire de toutes ses étiquettes : ici aussi, sinon il fallait le supprimer une fois par étiquette
            others = self.twins(msgs)
            if others:
                self.cache.delete_many(others)
                self.mark_gone(others)
        self.cache.update_many([m.id for m in msgs], folder=dest, snoozed_until=0.0)
        self.mark_gone([m.id for m in msgs])
        self.emit_events("move", msgs, dest)
        AC.LOG.add(AC.INFO, tr("Déplacé ici : %s → %s (envoi au serveur…)") % (AC.count_text(len(msgs), tr("%d message"), tr("%d messages")), self.folder_label(dest)))
        extra = {"notjunk": True} if dest == "inbox" and all(m.folder == "spam" for m in msgs) else {}
        return self.op_enqueue("move", msgs, dest=dest, **extra)

    @staticmethod
    def folder_label(dest):
        for key, label in VIEWS:
            if key == dest:
                return label
        return str(dest).split(":", 1)[-1]

    GONE_TTL = 180.0                  # secondes : un message déplacé / supprimé ici n'est pas ramené par une relève dont la réponse date d'avant le geste

    def mark_gone(self, ids):
        """Note ces messages comme « partis d'ici à l'instant » (protège contre une relève en cours qui les listait encore)."""
        now = time.time()
        recent = self.__dict__.setdefault("_recent_gone", {})
        for i in ids:
            recent[i] = now
        for k in [k for k, t in recent.items() if now - t > self.GONE_TTL * 4]:
            recent.pop(k, None)

    def held_ids(self, now=None):
        """Messages à ne pas (re)créer depuis une réponse du serveur : visés par une action en attente, ou déplacés / supprimés depuis moins de GONE_TTL secondes."""
        now = time.time() if now is None else now
        recent = self.__dict__.get("_recent_gone", {})
        return self.pending_ids() | {i for i, t in list(recent.items()) if now - t <= self.GONE_TTL}

    def pending_ids(self):
        """Identifiants des messages visés par une action locale pas encore exécutée sur le serveur (déplacement, suppression)."""
        try:
            return {it["id"] for op in self.cache.ops_pending(limit=2000) if op["kind"] in ("move", "delete") for it in op["payload"].get("items", [])}
        except Exception:
            return set()

    def finish_move(self, msgs, dest, op_ids):
        """Exécute le déplacement sur le serveur (les actions rapprochées partent ensemble) ; si tout va bien, remplace les copies locales par celles du serveur
        (bon UID, bon dossier). Retourne (erreurs, hors_ligne)."""
        _ok, errors, offline = self.run_ops(op_ids)
        if errors:
            self.__dict__.pop("_folder_sigs", None)          # refusé : tous les dossiers sont relus, les autres exemplaires reviennent
        left = {o["id"] for o in self.cache.ops_pending(limit=2000)}
        if not errors and not offline and not (left & set(op_ids)):
            real = []
            for m in msgs:
                try:
                    if not self.backend(m.account).demo:
                        real.append(m.id)
                except Exception:
                    pass
            if real:
                dests = self.__dict__.setdefault("_resync_dests", set())
                dests.add(dest)
                who = self.__dict__.setdefault("_resync_aids", set())
                who.update(m.account for m in msgs)
                lock = self.__dict__.setdefault("_resync_lock", threading.Lock())
                if lock.acquire(blocking=False):                  # une seule relecture à la fois : les suivantes y sont intégrées
                    try:
                        while dests:
                            todo, dests_copy = ("inbox",) + tuple(sorted(dests)), set(dests)
                            dests.difference_update(dests_copy)
                            aids, self._resync_aids = sorted(who), set()        # seulement les boîtes concernées : pas de relève générale pour un déplacement
                            who = self._resync_aids
                            self.sync(folders=todo, only=aids)
                    finally:
                        lock.release()
                self.cache.delete_many(self._replaced(msgs, real))   # après la relecture : le message ne disparaît jamais de l'écran entre les deux
        return errors, offline

    def _replaced(self, msgs, ids):
        """Parmi ces copies locales, celles dont la vraie copie est arrivée. Une relecture ratée (réseau) ne fait pas disparaître le message."""
        if len(ids) > 40:
            return ids
        keep = {m.id for m in msgs if getattr(m, "message_id", "") and not set(self.cache.find_ids_by_message_id(m.account, m.message_id)) - {m.id}}
        return [i for i in ids if i not in keep]

    def delete_forever(self, msgs):
        moved = self.held_ids()                              # déplacés ici à l'instant (ex. Corbeille) : la copie arrivée là-bas a un autre UID
        for m in msgs:
            if m.id in moved and getattr(m, "folder", ""):
                m.moved_to = m.folder
        self.cache.delete_many([m.id for m in msgs])
        self.mark_gone([m.id for m in msgs])
        self.emit_events("delete", msgs)
        AC.LOG.add(AC.INFO, AC.count_text(len(msgs), tr("%d message à supprimer définitivement : envoi au serveur…"), tr("%d messages à supprimer définitivement : envoi au serveur…")))
        return self.op_enqueue("delete", msgs)

    def run_ops(self, op_ids):
        """Envoie au serveur TOUTES les actions en attente, regroupées, une exécution à la fois (les gestes rapprochés ne s'attendent plus les uns les autres)."""
        lock = self.__dict__.setdefault("_ops_lock", threading.Lock())
        with lock:
            return self.op_run(self.cache.ops_pending(limit=2000))

    # -- événements vers les autres machines (lu, favori, épingle, déplacement, suppression)
    def emit_events(self, kind, msgs, dest=""):
        sink = self.event_sink
        if sink is None:
            return
        try:
            emails = {a["id"]: a.get("email", "") for a in self.accounts()}
            evs = [ME.make(kind, m, emails.get(m.account, ""), dest) for m in msgs]
            evs = [e for e in evs if e]
            if evs:
                sink(evs)
        except Exception:
            pass

    def apply_mail_events(self, events, now=None) -> int:
        """Applique au cache local les événements reçus d'une autre machine. Ne renvoie RIEN au serveur ni aux autres machines (pas de boucle) :
        la machine d'origine a déjà envoyé l'action au serveur. Retourne le nombre de messages modifiés."""
        ids_of = {a.get("email", "").lower(): a["id"] for a in self.accounts()}
        done = 0
        for ev in ME.newest_per_message(ME.sanitize(events, now)):
            aid = ids_of.get(ev["acct"])
            ids = self.cache.find_ids_by_message_id(aid, ev["mid"]) if aid else []
            if not ids:
                continue
            kind, what = ME.as_change(ev)
            if kind == "prio":
                self.cache.set_priority_by_message_id(aid, ev["mid"], what)
            elif kind == "flag":
                self.cache.update_many(ids, **{what[0]: what[1]})
            elif kind == "move":
                self.cache.update_many(ids, folder=what, snoozed_until=0.0)
                self.mark_gone(ids)
            else:
                self.cache.delete_many(ids)
                self.mark_gone(ids)
            done += len(ids)
        return done

    def set_priority(self, msgs, level):
        """Votre priorité (1 haute, 0 normale, -1 basse) pour ces messages : enregistrée ici et prévenue aux autres machines. Rien n'est envoyé au serveur."""
        from .. import priority as PR
        level = PR.clamp(level)
        self.cache.set_priority(msgs, level)
        self.emit_events({1: "prio_high", 0: "prio_normal", -1: "prio_low"}[level], msgs)

    def set_flag(self, msgs, field, value):
        """field : starred (favori), unread (non lu) ou pinned (épingle, aussi enregistrée sur la boîte). Retourne les actions à exécuter."""
        self.cache.update_many([m.id for m in msgs] + self.twins(msgs), **{field: bool(value)})
        self.emit_events({("unread", False): "read", ("unread", True): "unread", ("starred", True): "star", ("starred", False): "unstar",
                          ("pinned", True): "pin", ("pinned", False): "unpin"}[(field, bool(value))], msgs)
        if field == "starred":
            return self.op_enqueue("flags", msgs, flagged=bool(value))
        if field == "unread":
            return self.op_enqueue("flags", msgs, seen=not value)
        if field == "pinned":
            return self.op_enqueue("flags", msgs, pinned=bool(value))
        raise ValueError(field)

    # -- envoi
    def default_account(self, msg=None, current="all"):
        if msg and any(a["id"] == msg.account for a in self.accounts()):
            return msg.account
        return current if current != "all" and any(a["id"] == current for a in self.accounts()) else self.accounts()[0]["id"]

    def queue_send(self, out, delay=0, scheduled=False):
        """Met le message dans la boîte d'envoi (délai d'annulation, ou date programmée). Retourne son identifiant."""
        import uuid
        oid = uuid.uuid4().hex
        wait = delay if scheduled else self.config["undo_seconds"]
        self.cache.outbox_add(oid, time.time() + wait, out)
        return oid

    def undo_send(self, oid):
        """Annule un envoi pas encore parti ; retourne le message (pour le rouvrir) ou None s'il est déjà parti."""
        out = next((o for i, _t, o, _n in self.cache.outbox_list() if i == oid), None)
        self.cache.outbox_remove(oid)
        return out

    def process_outbox(self):
        """Envoie les messages dont l'heure est venue (à appeler hors du fil de l'interface). Retourne [(état, message, erreur)] avec
        état « sent », « retry » (hors ligne : conservé, nouvel essai dans 1 min) ou « failed »."""
        events = []
        for oid, out in self.cache.outbox_parked():          # refusés pendant que MintMail était fermé : rouverts dans le rédacteur, rien n'est renvoyé seul
            if self.cache.outbox_claim(oid):
                self.cache.outbox_remove(oid)
                events.append(("failed", out, Exception(tr("envoi refusé pendant que MintMail était fermé"))))
        for oid, out in self.cache.outbox_due():
            if not self.cache.outbox_claim(oid):
                continue                    # pris par l'envoi différé en tâche de fond (minuterie) : pas de double envoi
            try:
                be = self.backend(out.account)
                be.last_refused = []
                be.send(out)
            except Exception as e:
                if is_retryable(e) and self.cache.outbox_tries(oid) < 10:
                    self.cache.outbox_reschedule(oid, time.time() + 60)
                    events.append(("retry", out, e))
                else:
                    self.cache.outbox_remove(oid)
                    events.append(("failed", out, e))
                continue
            self.cache.outbox_remove(oid)
            acc = next((a for a in self.accounts() if a["id"] == out.account), {})
            if be.demo:
                import uuid
                from ..models import Message
                from ..util import html_to_text
                t = html_to_text(out.html)
                self.cache.upsert(Message(id="demo|SENT|%s" % uuid.uuid4().hex[:8], account=out.account, folder="sent", uid=0,
                                          sender_name=acc.get("name", ""), sender_email=acc.get("email", ""), to=out.to, subject=out.subject,
                                          date=time.time(), snippet=t[:150], text=t, html=out.html, unread=False))
            else:
                self.sync(folders=("sent",))
            refused = getattr(be, "last_refused", None) or []
            events.append(("sent", out, Exception(tr("refusé pour : %s") % ", ".join(refused)[:150]) if refused else None))
        return events

    def snooze(self, msgs, ts):
        """Reporte des messages jusqu'à ts (ils quittent la boîte puis y reviennent à l'heure dite)."""
        if msgs and ts > time.time():
            self.cache.update_many([m.id for m in msgs], snoozed_until=ts)
