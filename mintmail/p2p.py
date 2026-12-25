"""Synchronisation automatique entre vos machines MintMail du même réseau local.

Tout ce qui configure MintMail est synchronisé (voir syncdata.py) : comptes avec mots de passe, signatures, IA (clé
comprise), modèles de réponse rapide, règles, blocages, recherches, apparence. Les suppressions se propagent aussi.
Le courrier n'est pas échangé (chaque machine le synchronise avec son serveur).

Sécurité — des identifiants circulant, le canal est authentifié ET chiffré :
- code de jumelage commun (12 caractères minimum), jamais transmis : PBKDF2-HMAC-SHA256 (600 000 itérations) ;
- authentification mutuelle par défi/réponse HMAC-SHA256 avec nonces (anti-rejeu) ;
- clés de session dérivées des nonces ; chiffrement par flux HMAC-SHA256 en mode compteur + étiquette HMAC-SHA256
  (chiffrer puis authentifier), numéro de séquence lié à chaque trame (rejet des trames altérées, rejouées ou
  réordonnées). Uniquement la bibliothèque standard : aucune dépendance.
Limites : pas de confidentialité persistante (un code compromis permet de déchiffrer un trafic enregistré) ; le code
doit rester secret et fort — utilisez « Générer ». Réseau local de confiance recommandé.
"""
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import socket
import threading
import time
from typing import Any, Dict, List, Optional

from . import mailevents, netutil, syncdata
from .netutil import local_ip   # noqa: F401  (compatibilité : importé depuis ce module par les réglages)
from .store import P2P_MIN_SECRET
from .i18n import tr

PROTOCOL = 3
MAX_LINE = 4096
MAX_FRAME = 8 * 1024 * 1024
WATCH_TTL = 80.0          # une machine muette depuis ce temps ne veille plus (les échanges ont lieu toutes les 30 s)
CONN_DEADLINE = 30.0      # durée TOTALE maximale d'un échange (un pair qui goutte à goutte ne monopolise pas un emplacement)
MAX_PEERS = 64
MIN_SECRET = P2P_MIN_SECRET


def _cut(sock) -> None:
    """Coupe une connexion depuis un autre thread : shutdown() réveille la lecture bloquée (close() seul ne le fait pas)."""
    for op in (lambda: sock.shutdown(socket.SHUT_RDWR), sock.close):
        try:
            op()
        except OSError:
            pass


def derive_key(secret: str) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), b"mintmail-p2p-v3", 600_000)


def reachable(host: str) -> bool:
    """Adresse d'un réseau local ou privé (y compris VPN / Tailscale en 100.64/10) : jamais une adresse publique."""
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False


def _xor(data: bytes, ks: bytes) -> bytes:
    return (int.from_bytes(data, "big") ^ int.from_bytes(ks, "big")).to_bytes(len(data), "big") if data else b""


class SecureChannel:
    """Trames chiffrées + authentifiées au-dessus d'un fichier binaire (chiffrer puis authentifier)."""

    def __init__(self, f, key: bytes, nc: bytes, ns: bytes, initiator: bool):
        def sub(label):
            return hmac.new(key, label + b"|" + nc + b"|" + ns, hashlib.sha256).digest()
        c_enc, c_mac, s_enc, s_mac = sub(b"c2s-enc"), sub(b"c2s-mac"), sub(b"s2c-enc"), sub(b"s2c-mac")
        self.f = f
        self.send_enc, self.send_mac, self.recv_enc, self.recv_mac = (
            (c_enc, c_mac, s_enc, s_mac) if initiator else (s_enc, s_mac, c_enc, c_mac))
        self.send_seq = self.recv_seq = 0

    @staticmethod
    def _stream(key: bytes, seq: int, n: int) -> bytes:
        # nombre de blocs calculé une fois (la somme recalculée à chaque bloc rendait les grosses trames quadratiques) ; flux inchangé octet pour octet
        prefix = seq.to_bytes(8, "big")
        return b"".join(hmac.new(key, prefix + i.to_bytes(4, "big"), hashlib.sha256).digest() for i in range(-(-n // 32)))[:n]

    def _tag(self, key: bytes, seq: int, hdr: bytes, ct: bytes) -> bytes:
        return hmac.new(key, seq.to_bytes(8, "big") + hdr + ct, hashlib.sha256).digest()

    def send(self, obj: Any) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        if len(data) > MAX_FRAME:
            raise ValueError("trame trop grande")
        ct = _xor(data, self._stream(self.send_enc, self.send_seq, len(data)))
        hdr = len(ct).to_bytes(4, "big")
        self.f.write(hdr + ct + self._tag(self.send_mac, self.send_seq, hdr, ct))
        self.f.flush()
        self.send_seq += 1

    def _read(self, n: int) -> bytes:
        b = self.f.read(n)
        if b is None or len(b) != n:
            raise ValueError("connexion interrompue")
        return b

    def recv(self) -> Any:
        hdr = self._read(4)
        n = int.from_bytes(hdr, "big")
        if n > MAX_FRAME:
            raise ValueError("trame trop grande")
        ct, tag = self._read(n), self._read(32)
        if not hmac.compare_digest(tag, self._tag(self.recv_mac, self.recv_seq, hdr, ct)):
            raise ValueError("authentification de la trame échouée")
        pt = _xor(ct, self._stream(self.recv_enc, self.recv_seq, n))
        self.recv_seq += 1
        return json.loads(pt.decode("utf-8"))


class SyncEngine:
    """Découverte UDP, échange chiffré TCP, fusion « dernière modification gagnante » entièrement automatique."""

    def __init__(self, config, cache=None, on_update=None, apply_cb=None):
        self.config, self.cache, self.on_update, self.apply_cb = config, cache, on_update, apply_cb
        self.events_cb = None                           # fonction(événements, nœud) appelée à la réception d'événements de messagerie (lu, déplacé…)
        self._events = mailevents.Queue(self._deliver_events)
        # veille partagée : par adresse, la machine allumée depuis le plus longtemps surveille le serveur et prévient les autres
        self.able_cb = None                             # fonction() → adresses que CETTE machine sait relever en ce moment
        self.signal_cb = None                           # fonction({"changed": [...], "folders": [...]}) à la réception d'un signal
        self._since, self._watch = time.time(), {}      # {instance: {"since", "able", "at"}}
        self._node_id = config.get("p2p_node_id")
        if not self._node_id:
            self._node_id = secrets.token_hex(4).upper()
            config["p2p_node_id"] = self._node_id
            config.save()
        secret = str(config.get("p2p_secret") or "")
        self._key: Optional[bytes] = derive_key(secret) if len(secret) >= MIN_SECRET else None
        self._enabled = bool(config.get("p2p_enabled", False))
        self._tcp_port = int(config.get("p2p_port", 54322))
        self._disc_port = int(config.get("p2p_disc_port", 54321))
        self._static = list(config.get("p2p_static_peers") or [])
        self._lock = threading.RLock()
        self._peers: Dict[str, Dict[str, Any]] = {}
        self._stop = threading.Event()
        self._running = False
        self._udp: Optional[socket.socket] = None
        self._srv: Optional[socket.socket] = None
        self._last_fp: Optional[str] = None
        self._sync_lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(4)
        self.last_error, self.last_sync, self.last_summary = "", 0.0, ""
        self._instance = secrets.token_hex(4)           # distingue NOS annonces des autres (même si deux machines partagent un identifiant)
        self._own = netutil.own_addresses()
        self._own_at = time.time()
        self._started_at = 0.0
        self._last_scan = 0.0
        self.stats = {"sent": 0, "received": 0, "foreign": set(), "filtered": set(), "send_errors": 0, "scanned": 0}

    # ------------------------------------------------------------ état public
    def is_enabled(self) -> bool:
        return self._enabled

    def can_run(self) -> bool:
        return self._enabled and self._key is not None

    def node_id(self) -> str:
        return self._node_id

    def peers(self) -> List[Dict[str, str]]:
        with self._lock:
            return [{"node_id": p.get("node") or k, "host": p["host"], "port": str(p["port"]),
                     "last_seen": str(p["last_seen"]), "via": p.get("via", "annonce")} for k, p in self._peers.items()]

    def state_label(self) -> str:
        if not self._enabled:
            return tr("Désactivée")
        if self._key is None:
            return tr("Code de jumelage requis (%d caractères minimum)") % MIN_SECRET
        with self._lock:
            n = len(self._peers)
        base = tr("Active — appareil %s — %d pair(s)") % (self._node_id[:6], n)
        if self.last_error:
            return base + " — " + self.last_error
        if self.last_sync:
            return base + tr(" — synchronisé à ") + time.strftime("%H:%M:%S", time.localtime(self.last_sync))
        if n == 0 and self._started_at and time.time() - self._started_at > 30:
            return base + tr(" — aucune machine vue (voir Paramètres → Synchronisation)")
        return base

    def short_label(self) -> str:
        """Libellé compact du pied de barre latérale (sans dépendre du texte traduit de state_label)."""
        if not self._enabled:
            return ""
        if self._key is None:
            return tr("code de jumelage requis")
        with self._lock:
            n = len(self._peers)
        out = "%s — %s" % (self._node_id[:6], tr("%d pair(s)") % n)
        if self.last_error:
            return out + " — " + self.last_error
        if self.last_sync:
            return out + " · " + time.strftime("%H:%M", time.localtime(self.last_sync))
        if n == 0 and self._started_at and time.time() - self._started_at > 30:
            return out + " — " + tr("aucune machine vue")
        return out

    def diagnostics(self) -> Dict[str, Any]:
        """Tout ce qu'il faut pour comprendre pourquoi deux machines ne se voient pas."""
        secret = str(self.config.get("p2p_secret") or "")
        return {
            "enabled": self._enabled, "code_len": len(secret), "code_bits": code_strength(secret), "code_ok": self._key is not None,
            "udp_bound": self._udp is not None, "tcp_bound": self._srv is not None,
            "disc_port": self._disc_port, "tcp_port": self._tcp_port, "own_ips": sorted(self._own - {"127.0.0.1"}),
            "broadcasts": netutil.broadcast_targets(), "sent": self.stats["sent"], "received": self.stats["received"],
            "send_errors": self.stats["send_errors"], "foreign_versions": sorted(self.stats["foreign"]),
            "filtered": sorted(self.stats["filtered"]), "scanned": self.stats["scanned"], "peers": self.peers(),
        }

    def local_items(self):
        return syncdata.local_items(self.config, cache=self.cache)

    # --------------------------------------------------------------- cycle de vie
    def start(self) -> bool:
        if self._running or not self.can_run():
            return False
        self._stop.clear()
        self._running = True
        self._started_at = time.time()
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            u.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            u.bind(("", self._disc_port))
            u.settimeout(1.0)
            self._udp = u
        except OSError as e:
            self._udp = None
            self.last_error = tr("découverte automatique indisponible (%s)") % e.strerror
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("", self._tcp_port))
            s.listen(4)
            s.settimeout(1.0)
            self._srv = s
        except OSError as e:
            self._srv = None
            self.last_error = tr("port TCP %d indisponible (%s)") % (self._tcp_port, e.strerror)
        for spec in self._static:
            host, _, port = spec.partition(":")
            if host:
                with self._lock:
                    self._peers["static:" + spec] = {"host": host, "port": int(port) if port.isdigit() else self._tcp_port,
                                                     "last_seen": time.time()}
        for target in (self._discovery_loop, self._server_loop, self._periodic_loop):
            threading.Thread(target=target, daemon=True, name="mintmail-p2p").start()
        threading.Timer(1.0, self._auto_sync).start()    # premier échange dès le démarrage
        return True

    def stop(self) -> None:
        self._stop.set()
        self._running = False
        for sock in (self._udp, self._srv):
            try:
                if sock:
                    sock.close()
            except OSError:
                pass
        self._udp = self._srv = None
        with self._lock:
            self._peers.clear()

    # ---------------------------------------------------------------- découverte
    def _announce_bytes(self) -> bytes:
        return ("MINTMAIL/%d %s %d %s" % (PROTOCOL, self._node_id, self._tcp_port, self._instance)).encode()

    def _send_announces(self):
        u = self._udp
        if u is None:
            return
        for target in netutil.broadcast_targets():
            try:
                u.sendto(self._announce_bytes(), (target, self._disc_port))
                self.stats["sent"] += 1
            except OSError:
                self.stats["send_errors"] += 1

    def _handle_announce(self, data: bytes, addr) -> Optional[str]:
        """Traite une annonce reçue ; retourne la clé du pair ajouté (ou None). Répond en unicast à un pair nouveau."""
        parts = data.decode("utf-8", "replace").split()
        if not parts or not parts[0].startswith("MINTMAIL/"):
            return None
        self.stats["received"] += 1
        host = addr[0]
        if parts[0] != "MINTMAIL/%d" % PROTOCOL:
            if len(self.stats["foreign"]) < 20:
                self.stats["foreign"].add(parts[0].split("/", 1)[1][:8] if "/" in parts[0] else "?")   # machine d'une autre version
            return None
        if len(parts) < 3 or not parts[2].isdigit() or not 1024 <= int(parts[2]) <= 65535:
            return None                        # port hors plage (une annonce falsifiée ne peut pas viser un port système)
        instance = parts[3] if len(parts) > 3 else None
        if time.time() - self._own_at > 30:
            self._own, self._own_at = netutil.own_addresses(), time.time()
        if instance == self._instance or (instance is None and host in self._own):
            return None   # notre propre annonce (ou diffusion bouclée)
        if not reachable(host):
            if len(self.stats["filtered"]) < 50:
                self.stats["filtered"].add(host)
            return None
        key = "%s:%s" % (host, parts[2])
        with self._lock:
            if key not in self._peers and len(self._peers) >= MAX_PEERS:
                return None                    # table bornée : une inondation d'annonces ne consomme pas la mémoire
        with self._lock:
            first = key not in self._peers
            self._peers[key] = {"host": host, "port": int(parts[2]), "last_seen": time.time(), "node": parts[1], "via": "annonce"}
        if first:
            try:
                if self._udp is not None:   # réponse directe : le pair nous voit même si nos diffusions ne lui parviennent pas
                    self._udp.sendto(self._announce_bytes(), (host, self._disc_port))
            except OSError:
                pass
            threading.Thread(target=self._auto_sync, daemon=True).start()
        return key

    def _discovery_loop(self):
        last_announce = 0.0
        while not self._stop.is_set():
            u = self._udp
            if u is None:
                self._stop.wait(2)
                self._check_local_changes()
                continue
            now = time.time()
            with self._lock:
                alone = not self._peers
            if now - last_announce > (3 if alone else 15):
                last_announce = now
                self._send_announces()
            self._check_local_changes()
            try:
                data, addr = u.recvfrom(256)
            except socket.timeout:
                continue
            except OSError:
                break
            self._handle_announce(data, addr)

    def _periodic_loop(self):
        ticks = 0
        while not self._stop.wait(10):
            ticks += 1
            with self._lock:
                alone = not self._peers
            if alone and time.time() - self._started_at > 20 and time.time() - self._last_scan > 180:
                self.scan_now()          # personne vu : sonde le réseau local (la diffusion peut être filtrée)
            if ticks % 3 == 0:
                self._auto_sync()

    def scan_now(self) -> int:
        """Recherche active : sonde le port de synchro sur les réseaux locaux et vérifie l'authentification (code commun)."""
        if not self.can_run():
            return 0
        self._last_scan = time.time()
        hosts = netutil.scan_candidates()
        found, lock = [], threading.Lock()
        queue = list(hosts)

        def worker():
            while True:
                with lock:
                    if not queue or self._stop.is_set():
                        return
                    host = queue.pop()
                try:
                    socket.create_connection((host, self._tcp_port), timeout=0.3).close()
                except OSError:
                    continue
                peer = {"host": host, "port": self._tcp_port, "last_seen": time.time(), "via": "recherche"}
                if self._exchange(peer) >= 0:      # n'est retenu que si la machine connaît notre code de jumelage
                    with self._lock:
                        self._peers["%s:%d" % (host, self._tcp_port)] = peer
                    with lock:
                        found.append(host)
        threads = [threading.Thread(target=worker, daemon=True) for _ in range(48)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        self.stats["scanned"] = len(hosts)
        return len(found)

    def _check_local_changes(self):
        """Détecte toute modification locale (compte ajouté, signature, réglage…) et synchronise aussitôt."""
        try:
            fp = syncdata.fingerprint(self.local_items())
        except Exception:
            return
        if self._last_fp is not None and fp != self._last_fp:
            threading.Thread(target=self._auto_sync, daemon=True).start()
        self._last_fp = fp

    # ------------------------------------------------------------------ protocole
    def _mac(self, tag: bytes, a: str, b: str, node: str) -> str:
        return hmac.new(self._key, b"|".join([tag, a.encode(), b.encode(), node.encode()]), hashlib.sha256).hexdigest()

    @staticmethod
    def _read_line(f) -> dict:
        line = f.readline(MAX_LINE + 1)
        if not line or len(line) > MAX_LINE:
            raise ValueError("message vide ou trop long")
        obj = json.loads(line.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("message invalide")
        return obj

    @staticmethod
    def _write_line(f, obj: dict):
        f.write(json.dumps(obj).encode("utf-8") + b"\n")
        f.flush()

    def _server_loop(self):
        while not self._stop.is_set():
            s = self._srv
            if s is None:
                self._stop.wait(2)
                continue
            try:
                conn, _addr = s.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            if not self.accepts(_addr):
                conn.close()                  # jamais d'inconnu d'Internet : réseau local, VPN ou bouclage uniquement
                continue
            if not self._slots.acquire(blocking=False):
                conn.close()
                continue
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    @staticmethod
    def accepts(addr) -> bool:
        """Adresse d'origine autorisée à ouvrir une connexion de synchronisation."""
        return reachable(addr[0])

    def _handle(self, conn):
        deadline = threading.Timer(CONN_DEADLINE, lambda: _cut(conn))
        deadline.daemon = True
        deadline.start()
        try:
            conn.settimeout(10.0)
            f = conn.makefile("rwb")
            hello = self._read_line(f)
            nc, node_c = str(hello.get("nc", "")), str(hello.get("node", ""))
            if hello.get("t") != "hello" or hello.get("v") != PROTOCOL or not re.fullmatch(r"[0-9a-f]{32}", nc):
                return
            ns = secrets.token_hex(16)
            self._write_line(f, {"t": "challenge", "node": self._node_id, "ns": ns,
                                 "ps": self._mac(b"S", nc, ns, self._node_id)})
            auth = self._read_line(f)
            if auth.get("t") != "auth" or not hmac.compare_digest(str(auth.get("pc", "")), self._mac(b"C", ns, nc, node_c)):
                return   # code de jumelage différent : rejet silencieux
            chan = SecureChannel(f, self._key, nc.encode(), ns.encode(), initiator=False)
            msg = chan.recv()
            if msg.get("t") == "events":                      # événements de messagerie en direct : appliqués puis acquittés (pas d'échange de réglages)
                n = 0
                if self.events_cb:
                    n = int(self.events_cb(msg.get("events"), node_c) or 0)
                chan.send({"t": "ack", "n": n})
                return
            self._note_watch(msg.get("watch"))
            if msg.get("t") == "signal":                      # « telle boîte a changé », ou « je m'en vais »
                if self.signal_cb and not (msg.get("watch") or {}).get("bye"):
                    self.signal_cb({k: [str(x)[:200].lower() for x in msg.get(k) or [] if isinstance(x, str)][:64] for k in ("changed", "folders")})
                chan.send({"t": "ack", "n": 0})
                return
            mine = self.local_items()
            chan.send({"t": "items", "items": syncdata.to_wire(mine), "watch": self._watch_info()})
            if msg.get("t") == "items":
                self._merge(mine, msg.get("items"), node_c)
        except (OSError, ValueError):
            pass
        finally:
            deadline.cancel()
            self._slots.release()
            try:
                conn.close()
            except OSError:
                pass

    def _exchange(self, peer: Dict[str, Any]) -> int:
        sock = None
        deadline = None
        try:
            sock = socket.create_connection((peer["host"], int(peer["port"])), timeout=4.0)
            deadline = threading.Timer(CONN_DEADLINE, lambda: _cut(sock))
            deadline.daemon = True
            deadline.start()
            sock.settimeout(10.0)
            f = sock.makefile("rwb")
            nc = secrets.token_hex(16)
            self._write_line(f, {"t": "hello", "v": PROTOCOL, "node": self._node_id, "nc": nc})
            ch = self._read_line(f)
            ns, node_s = str(ch.get("ns", "")), str(ch.get("node", ""))
            if ch.get("t") != "challenge" or not hmac.compare_digest(str(ch.get("ps", "")), self._mac(b"S", nc, ns, node_s)):
                self.last_error = tr("code de jumelage différent sur « %s »") % node_s[:6]
                return -1
            self._write_line(f, {"t": "auth", "pc": self._mac(b"C", ns, nc, self._node_id)})
            chan = SecureChannel(f, self._key, nc.encode(), ns.encode(), initiator=True)
            mine = self.local_items()
            chan.send({"t": "items", "items": syncdata.to_wire(mine), "watch": self._watch_info()})
            reply = chan.recv()
            self._note_watch(reply.get("watch"))
            self.last_error = ""
            self.last_sync = time.time()
            if reply.get("t") == "items":
                return self._merge(mine, reply.get("items"), node_s)
            return 0
        except (OSError, ValueError):
            return -1
        finally:
            if deadline:
                deadline.cancel()
            if sock:
                sock.close()

    # ------------------------------------------------------------------ veille partagée des boîtes
    def _watch_info(self, bye=False) -> dict:
        try:
            able = [] if bye else sorted({str(x).lower() for x in (self.able_cb() if self.able_cb else [])})[:64]
        except Exception:
            able = []
        return {"id": self._instance, "since": round(self._since, 3), "able": able, "bye": bool(bye)}

    def _note_watch(self, info) -> None:
        """Retient ce qu'une autre machine sait relever. Une version plus ancienne n'en dit rien : elle n'est jamais choisie pour veiller."""
        if not isinstance(info, dict) or not re.fullmatch(r"[0-9a-f]{8}", str(info.get("id", ""))) or info["id"] == self._instance:
            return
        with self._lock:
            if info.get("bye"):
                self._watch.pop(info["id"], None)
            elif isinstance(info.get("since"), (int, float)) and isinstance(info.get("able"), list) and (info["id"] in self._watch or len(self._watch) < MAX_PEERS):
                self._watch[info["id"]] = {"since": float(info["since"]), "able": {str(x).lower() for x in info["able"][:64]}, "at": time.time()}

    def watches(self, email: str) -> bool:
        """Cette machine doit-elle surveiller cette adresse ? Oui si elle est seule, ou allumée depuis plus longtemps que les autres machines capables de le faire."""
        if not self._running or not self.can_run():
            return True
        me, email, now = (self._since, self._instance), (email or "").lower(), time.time()
        with self._lock:
            return not any((w["since"], i) < me for i, w in self._watch.items() if now - w["at"] < WATCH_TTL and email in w["able"])

    def others(self) -> int:
        """Nombre d'autres machines qui partagent la veille en ce moment."""
        now = time.time()
        with self._lock:
            return sum(1 for w in self._watch.values() if now - w["at"] < WATCH_TTL)

    def signal(self, changed=(), folders=(), bye=False) -> None:
        """Prévient les autres machines, en fond : boîtes changées, dossiers changés, ou départ (elles reprennent la veille tout de suite)."""
        if not self._running or not self.can_run() or not (bye or self.others()):
            return
        with self._lock:
            peers = list(self._peers.values())
        frame = {"t": "signal", "changed": sorted(changed), "folders": sorted(folders), "watch": self._watch_info(bye)}
        threads = [threading.Thread(target=self._send_frame, args=(p, frame), daemon=True) for p in peers]
        for t in threads:
            t.start()
        if bye:                                          # à la fermeture : laisser partir le message, sans retenir la fenêtre
            for t in threads:
                t.join(0.8)

    # ------------------------------------------------------------------ événements de messagerie
    def push_events(self, events) -> None:
        """Prévient tout de suite les autres machines (lu, favori, épingle, déplacé, supprimé). Sans effet si la synchro est inactive ; ne bloque jamais."""
        if self.can_run():
            self._events.push(events)

    def _deliver_events(self, events) -> None:
        with self._lock:
            peers = list(self._peers.values())
        threads = [threading.Thread(target=self._send_events, args=(p, events), daemon=True) for p in peers]
        for t in threads:
            t.start()
        for t in threads:
            t.join(12)

    def _send_events(self, peer: Dict[str, Any], events) -> bool:
        ok = self._send_frame(peer, {"t": "events", "events": events})     # une machine plus ancienne répond par ses réglages : sans importance
        if ok:
            self.stats["events_sent"] = self.stats.get("events_sent", 0) + len(events)
        return ok

    def _send_frame(self, peer: Dict[str, Any], frame: dict) -> bool:
        """Envoie un message court à une machine, sur un canal authentifié et chiffré."""
        sock = deadline = None
        try:
            sock = socket.create_connection((peer["host"], int(peer["port"])), timeout=3.0)
            deadline = threading.Timer(CONN_DEADLINE, lambda: _cut(sock))
            deadline.daemon = True
            deadline.start()
            sock.settimeout(8.0)
            f = sock.makefile("rwb")
            nc = secrets.token_hex(16)
            self._write_line(f, {"t": "hello", "v": PROTOCOL, "node": self._node_id, "nc": nc})
            ch = self._read_line(f)
            ns, node_s = str(ch.get("ns", "")), str(ch.get("node", ""))
            if ch.get("t") != "challenge" or not hmac.compare_digest(str(ch.get("ps", "")), self._mac(b"S", nc, ns, node_s)):
                return False
            self._write_line(f, {"t": "auth", "pc": self._mac(b"C", ns, nc, self._node_id)})
            chan = SecureChannel(f, self._key, nc.encode(), ns.encode(), initiator=True)
            chan.send(frame)
            chan.recv()                                        # accusé de réception
            return True
        except (OSError, ValueError):
            return False
        finally:
            if deadline:
                deadline.cancel()
            if sock:
                try:
                    sock.close()
                except OSError:
                    pass

    def _merge(self, mine: dict, remote_wire: Any, node: str) -> int:
        """Fusion « dernière modification gagnante » : applique ce qui est plus récent côté pair."""
        wins = syncdata.merge_items(mine, remote_wire)
        if not wins:
            return 0
        res = self.apply_cb(wins) if self.apply_cb else syncdata.apply_items(self.config, wins, self.cache)
        res = res or {"count": len(wins), "kinds": {}}
        self.last_summary = syncdata.describe(res)
        if self.on_update:
            try:
                self.on_update(res)
            except Exception:
                pass
        return int(res.get("count", len(wins)))

    def sync_now(self) -> dict:
        """Échange avec tous les pairs connus. Retourne {applied, peers_checked, failed}."""
        out = {"applied": 0, "peers_checked": 0, "failed": 0}
        if not self.can_run():
            return out
        with self._lock:
            peers = list(self._peers.values())
        for p in peers:
            n = self._exchange(p)
            out["peers_checked"] += 1
            if n < 0:
                out["failed"] += 1
            else:
                out["applied"] += n
        return out

    def _auto_sync(self):
        if not self._sync_lock.acquire(blocking=False):
            return
        try:
            self.sync_now()
        finally:
            self._sync_lock.release()


_COMMON = ("password", "motdepasse", "azerty", "qwerty", "123456", "abcdef", "mintmail", "saec", "linux", "admin", "bonjour", "soleil", "welcome")


def code_strength(code: str) -> int:
    """Estimation prudente (bits) de la robustesse d'un code de jumelage : taille de l'alphabet utilisé × caractères distincts,
    avec pénalités pour les mots courants, les suites, les répétitions et les codes composés de lettres seules (mots de dictionnaire).
    Heuristique : le bouton « Générer » produit ~96 bits."""
    import math
    code = code or ""
    if not code:
        return 0
    pool = 0
    for rx, n in ((r"[a-z]", 26), (r"[A-Z]", 26), (r"[0-9]", 10), (r"[^A-Za-z0-9]", 32)):
        if re.search(rx, code):
            pool += n
    bits = len(set(code)) * math.log2(max(pool, 2))
    low = code.lower()
    if any(w in low for w in _COMMON):
        bits -= 25
    if re.search(r"(.)\1{2,}", code) or re.search(r"(0123|1234|2345|3456|4567|5678|6789|abcd|bcde|cdef)", low):
        bits -= 20
    if code.isalpha() and (code[1:] == code[1:].lower()):      # lettres seules en minuscules (ou Majuscule initiale) : mot de dictionnaire probable
        bits -= 20
    return max(0, int(bits))


def generate_code() -> str:
    """Code de jumelage aléatoire (~120 bits), qui satisfait toujours code_is_acceptable : majuscules, minuscules, chiffres, symboles."""
    alphabet = {"l": "abcdefghjkmnpqrstuvwxyz", "u": "ABCDEFGHJKLMNPQRSTUVWXYZ", "d": "23456789", "s": "-_!#$%&*+=?"}
    while True:
        chars = [secrets.choice(alphabet[k]) for k in "luds" * 2]
        allchars = "".join(alphabet.values())
        chars += [secrets.choice(allchars) for _ in range(12)]
        secrets.SystemRandom().shuffle(chars)
        code = "".join(chars)
        if code_is_acceptable(code):
            return code


def code_is_acceptable(code: str) -> bool:
    return len(code or "") >= MIN_SECRET and code_strength(code) >= 64
