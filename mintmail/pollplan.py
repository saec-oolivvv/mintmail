"""Cadence de la veille des boîtes : assez vive pour voir un changement en quelques secondes, assez douce pour ne pas déclencher les limites des fournisseurs
(Gmail : 15 connexions simultanées, débit et nombre de commandes par jour ; erreurs 429 « trop de requêtes »). Pur, sans Qt."""
PRONE = ("gmail.", "googlemail.", "google.", "outlook.", "office365.", "hotmail.", "live.", "yahoo.", "icloud.", "me.com")     # i18n: skip — fournisseurs qui limitent vite
VIRTUAL = ("all mail", "tous les messages", "important", "starred", "suivis", "alle berichten", "todos los mensajes", "chats")   # i18n: skip — vues Gmail qui doublent d'autres dossiers


def is_prone(account) -> bool:
    host = ((account or {}).get("imap_host") or "").lower()
    return any(p in host for p in PRONE)


def is_virtual(folder_name) -> bool:
    low = (folder_name or "").lower()
    return low.startswith("[gmail]") and low.rsplit("/", 1)[-1] in VIRTUAL        # seulement les vues du dossier système de Gmail, jamais vos propres dossiers


MINUTE = 60


def plan(accounts, push_state=None):
    """{'live': ms, 'folders': ms, 'max_folders': n} : veille légère (STATUS boîte + envoyés) des boîtes SANS réception instantanée, passage sur tous les dossiers,
    plafond de dossiers interrogés. Fournisseur à limites → cadence plus douce."""
    real = [a for a in accounts or [] if not a.get("demo")]
    st = push_state or {}
    idle_ok = bool(real) and all(st.get(a.get("id")) in ("ok", OTHER) for a in real)
    prone = any(is_prone(a) for a in real)
    live = 180_000 if idle_ok else 60_000
    folders = 300_000
    if prone:
        live, folders = 120_000 if not idle_ok else 240_000, 600_000
    return {"live": live, "folders": folders, "max_folders": 30 if prone else 80}


OTHER = "autre"                      # i18n: skip — état d'une boîte veillée par une autre de vos machines


def interval(account, state, refresh_minutes=5, slow=False) -> int:
    """Secondes entre deux relèves complètes d'une boîte. Le serveur prévient déjà (IDLE), ou une autre machine le fait : simple contrôle de sécurité.
    slow : le serveur s'est plaint récemment (trop de connexions) → deux fois moins souvent."""
    if state == OTHER:
        base = 30 * MINUTE
    elif state == "ok":
        base = 15 * MINUTE
    else:
        base = max(10 if is_prone(account) else 3, int(refresh_minutes or 5)) * MINUTE
    return base * (2 if slow else 1)
