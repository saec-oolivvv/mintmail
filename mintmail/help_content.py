"""Contenu de l'aide intégrée de MintMail (données pures, sans interface) : sections, raccourcis, options de ligne de commande,
recherche. Les tests vérifient que l'aide reste alignée sur le code (raccourcis, options, pages de paramètres)."""
import re
from typing import Dict, List, Tuple

# {version}, {config}, {data}, {log} sont remplacés à l'affichage.

SHORTCUTS_HELP: List[Tuple[str, str]] = [
    ("C", "Nouveau message"), ("R", "Répondre"), ("A", "Répondre à tous"), ("F", "Transférer"),
    ("E", "Archiver"), ("# / Suppr", "Supprimer"), ("S", "Favori"), ("P", "Épingler"),
    ("U", "Marquer lu / non lu"), ("H", "Reporter à demain 8 h"), ("J / K", "Message suivant / précédent"),
    ("/  ou  Ctrl+F", "Rechercher"), ("Ctrl+K", "Palette de commandes"), ("Ctrl+A", "Tout sélectionner"),
    ("!", "Signaler comme spam"), ("B", "Menu Bloquer (adresse / domaine)"), ("\\", "Basculer colonnes / liste seule"),
    ("X", "Mode sélection"), ("Ctrl+J", "Assistant IA"), ("F11", "Plein écran"),
    ("? … (recherche)", "Poser une question à l'IA"), ("Ctrl+,", "Ouvrir les paramètres"), ("Ctrl+R", "Actualiser"), ("Ctrl+P", "Imprimer le message (ou l'enregistrer en PDF : palette Ctrl+K)"),
    ("Échap", "Annuler la sélection / la recherche"), ("V", "Déplacer vers un dossier"), ("T", "Aujourd'hui (agenda, priorités, tâches)"),
    ("Ctrl+N", "Nouveau message"), ("Ctrl+Maj+,", "Paramètres dans une fenêtre séparée"), ("F1", "Aide"),
    ("Ctrl++ / Ctrl+-", "Agrandir / réduire le texte des messages"), ("Ctrl+0", "Taille normale du texte"), ("Ctrl+B", "Barre latérale réduite / étendue"),
]

CLI_OPTIONS: List[Tuple[str, str]] = [
    ("mintmail", "Lance l'application."),
    ("mintmail --help", "Affiche cette liste d'options."),
    ("mintmail --version", "Affiche la version installée."),
    ("mintmail --settings", "Ouvre directement les paramètres. Avec --window : dans une fenêtre séparée."),
    ("mintmail mailto:adresse@exemple.be", "Ouvre la rédaction pour cette adresse (MintMail sait gérer les liens mailto:)."),
    ("mintmail --diagnose", "Rapport complet SANS secret (système, Python, Qt, modules, données, synchro, trousseau, journal), "
                            "enregistré dans {data}/diagnostic.txt."),
    ("mintmail --backup", "Crée une sauvegarde .zip des réglages et du cache (mots de passe exclus : ils restent dans le trousseau). Sans nom de fichier : dans {data}/backups/. Le fichier est lisible par vous seul."),
    ("mintmail --restore sauvegarde.zip", "Restaure une sauvegarde. L'état actuel est d'abord sauvegardé dans {data}/backups/before-restore-<date>.zip : la restauration est annulable."),
    ("mintmail --safe-mode", "Démarre sans synchronisation entre machines, alertes, sons ni absence automatique, sans rien modifier dans vos réglages. Répare aussi une base endommagée (mise de côté, jamais supprimée). MintMail y passe tout seul après 3 démarrages ratés de suite."),
    ("mintmail --reset", "Met de côté (sans rien supprimer) la configuration et le cache : MintMail repart propre."),
    ("mintmail --remove-local-install", "Liste les anciennes installations qui masquent le paquet ; avec --yes, les met de côté "
                                        "dans ~/mintmail-sauvegarde-<date>/. À lancer avec le chemin complet : /usr/bin/mintmail."),
    ("mintmail --send-due", "Envoie, sans interface, les messages programmés ou en attente dont l'heure est venue "
                            "(appelé chaque minute par la minuterie utilisateur mintmail-outbox)."),
    ("mintmail --check-pins", "Vérifie, pour chaque compte, si le serveur GARDE les épingles (étiquette Gmail ou mot-clé IMAP) : connexion, nombre de messages épinglés et essai réversible sur le message le plus récent. "
                              "Avec --no-test : lecture seule."),
    ("mintmail --qt", "Force l'interface Qt (c'est déjà l'interface par défaut dès que PySide6 est installé) et indique ce qui manque sinon."),
    ("mintmail --install-qt", "Installe l'interface Qt (PySide6) dans le venv privé de MintMail, sans droits administrateur, avec le détail à l'écran. Le paquet .deb le fait déjà tout seul ; sans paquet, MintMail le lance en arrière-plan au premier démarrage."),
    ("mintmail --test-login", "Essaie la connexion IMAP de chaque compte (trois variantes) et affiche la réponse exacte du serveur ; sur Mac, teste aussi l'écriture dans le trousseau. N'affiche jamais un mot de passe."),
    ("mintmail --check-update", "Cherche une mise à jour et affiche le résultat détaillé (version, dépôt, signature, cause d'une erreur) : sans interface, sans rien installer. "
                                "Code de sortie : 0 à jour, 10 mise à jour disponible, 1 erreur."),
]

SECTIONS: List[Dict] = [
    {"id": "start", "title": "Premiers pas", "items": [
        ("L'état de vos adresses",
         "Paramètres → Comptes : chaque adresse est une carte. Point vert : relevée, avec l'heure. Point rouge : en erreur, avec la raison. Les adresses de serveur sont repliées sous « Réglages du serveur » ; elles s'ouvrent seules pour un fournisseur inconnu."),
        ("Ajouter votre compte mail",
         "Paramètres (⚙ ou Ctrl+,) → Comptes → « ＋ Ajouter un compte ».\n"
         "• Choisissez le fournisseur : les serveurs IMAP/SMTP se remplissent seuls (Gmail, Outlook, Yahoo, iCloud, OVH, Infomaniak…). "
         "Autre fournisseur : saisissez les serveurs et les ports à la main.\n"
         "• Cliquez « Tester la connexion » (IMAP + SMTP) puis « Enregistrer ». La première synchronisation démarre aussitôt.\n"
         "• Gmail, Yahoo, iCloud : créez un « mot de passe d'application » dans la sécurité du compte et utilisez-le à la place du mot de "
         "passe habituel — ou, pour Gmail et Outlook, choisissez le fournisseur « OAuth » (voir « Connexion Google / Microsoft »).\n"
         "• Plusieurs comptes : ajoutez-les tous ; la barre latérale montre un cercle coloré par compte et la boîte unifiée les réunit."),
        ("Connexion Google / Microsoft (OAuth, sans mot de passe)",
         "Paramètres → Comptes → fournisseur « Gmail — connexion Google (OAuth) » ou « Outlook / Microsoft 365 — connexion Microsoft (OAuth) ».\n"
         "• MintMail ne peut pas créer cet identifiant à votre place : Google et Microsoft exigent que ce soit vous, connecté à votre compte (ne donnez "
         "JAMAIS vos identifiants à un programme ou à un assistant pour cela). Au premier clic sur « Se connecter », un assistant vous guide en 2 à 4 "
         "étapes ; chaque bouton « Ouvrir ↗ » ouvre la bonne page de la console. Google : projet « MintMail », « Google Calendar API » activée, écran de "
         "consentement « Externe » avec les portées https://mail.google.com/ et calendar.events, vous comme utilisateur test, puis « Publier » ; "
         "identifiant de type « Application de bureau ». Microsoft : inscription d'application « client public » avec l'URI http://localhost.\n"
         "• À faire UNE FOIS : l'identifiant saisi se synchronise avec vos autres machines (Synchronisation P2P).\n"
         "• Plusieurs postes ou une équipe : un fichier /etc/mintmail/oauth-clients.json de la forme "
         "{\"google\": {\"client_id\": \"…\", \"client_secret\": \"…\"}} est utilisé par tous les utilisateurs de la machine, sans aucune saisie "
         "(un exemple est installé dans /usr/share/doc/mintmail/oauth-clients.json.example ; le paquet peut aussi l'embarquer).\n"
         "• Pour le courrier seul, sans rien créer chez Google : choisissez le fournisseur Gmail classique avec un « mot de passe d'application » "
         "(compte Google → Sécurité → validation en 2 étapes → mots de passe d'application) : 1 minute, mais pas d'agenda.\n"
         "• « Se connecter » ouvre la page du fournisseur dans votre navigateur ; MintMail ne voit jamais votre mot de passe. Il garde un jeton "
         "révocable à tout moment depuis votre compte Google ou Microsoft, stocké comme un mot de passe (trousseau) et synchronisé avec vos autres machines.\n"
         "• « Reconnecter » renouvelle le jeton si le fournisseur l'a révoqué.\n"
         "• Google, important : tant que l'écran de consentement est en mode « Test », Google fait EXPIRER le jeton au bout de 7 jours (il faut se "
         "reconnecter). Pour un usage personnel durable, passez l'application en « En production » dans la console Google Cloud : un écran « application "
         "non validée » s'affiche une fois, à accepter (jusqu'à 100 utilisateurs, aucune validation nécessaire)."),
        ("Mode démonstration",
         "Sans compte configuré, MintMail affiche des messages d'exemple pour essayer l'interface (dossiers, IA, rédaction). "
         "Ajouter un vrai compte remplace automatiquement la démo."),
        ("Découvrir la fenêtre",
         "• Barre latérale : vues intelligentes (Boîte de réception, Non lus, Favoris, Épinglés, Reportés, Brouillons), comptes et leurs dossiers, "
         "recherches enregistrées, voyant de synchronisation entre machines (⇄) en pied. Avec plusieurs boîtes mail, chacune apparaît sous "
         "« Boîte de réception » et « Envoyés » avec ses non lus (un clic n'affiche qu'elle ; le chevron replie la liste).\n"
         "• « Non lus » réunit les messages non lus de la boîte de réception ET de tous vos dossiers de rangement et archives (règles, IA, rangement manuel), "
         "sauf Spam, Corbeille, Envoyés et Brouillons : un message important rangé dans un dossier ne passe pas inaperçu. MintMail relit ces dossiers "
         "en arrière-plan, environ chaque minute, sans télécharger ce qui est déjà lu. Un message que vous ouvrez dans « Non lus » y reste affiché "
         "(liste et lecteur) tant que vous ne passez pas à un autre ; il en sort seulement à ce moment-là, ou si vous agissez dessus (archiver, supprimer…).\n"
         "• Liste des messages au centre, lecteur à droite. Les séparateurs se déplacent à la souris et la position est retenue.\n"
         "• Un clic ouvre toujours le message. Le mode sélection (touche X ou bouton) affiche des cases à cocher pour agir sur plusieurs messages.\n"
         "• Menu ☰ : palette de commandes, paramètres (aussi en fenêtre séparée), clair / sombre, tout marquer comme lu, journal d'erreurs, à propos.\n"
         "• Fenêtre étroite : la barre latérale se replie et le lecteur passe en pleine largeur (bouton Retour). F11 : plein écran."),
        ("Disposition de la liste et du lecteur",
         "Paramètres → Gestes & disposition : colonnes (liste à gauche, lecteur à droite), liste en haut / lecteur en bas, ou liste seule. "
         "Par défaut (comme Spark), la liste occupe toute la largeur et le message s'ouvre au clic : la barre d'actions passe alors en haut du message, la flèche ← (ou Échap) revient à la liste. "
         "La touche \\ bascule rapidement entre colonnes et liste seule. Le panneau latéral peut être réduit en rail d'icônes."),
    ]},
    {"id": "read", "title": "Lire et organiser", "items": [
        ("Classer tous les messages d'un expéditeur",
         "Clic droit → Classer. Choisissez : tous les messages de cette personne, tout son domaine, ceux qui ont le même objet, ou cette conversation. MintMail propose un dossier et le crée s'il n'existe pas ; écrivez « Clients › Dupont » pour un sous-dossier. Vous pouvez aussi répartir par année, par mois ou par expéditeur. Le nombre de messages concernés s'affiche avant de valider, et le tri porte aussi sur les messages jamais téléchargés. « Classer aussi les prochains » range les suivants tout seul. Un nouveau message non lu reste toujours visible dans « Non lus », avec l'alerte habituelle, même si une autre règle voulait le marquer lu. Clic droit → Classer → « Gérer mes classements » pour en retirer un."),
        ("Messages plus anciens",
         "MintMail télécharge d'abord les messages les plus récents. Sous la liste, « Charger les messages plus anciens » va chercher les 60 suivants de chaque boîte affichée. Le bouton disparaît quand tout est là."),
        ("Message d'origine",
         "Clic droit → Plus → « Afficher le message d'origine » : le message complet avec ses en-têtes, à copier ou à enregistrer en fichier .eml. « Transférer en pièce jointe » l'envoie intact, par exemple pour signaler une arnaque."),
        ("La liste des messages",
         "Chaque ligne montre l'expéditeur, l'objet, un aperçu (ou le résumé IA ✨ s'il existe), l'heure, une barre colorée de priorité "
         "(rouge : important ou suspect, bleue : non lu) et des pastilles (pièce jointe, favori, épingle, nombre de messages d'une conversation). "
         "La liste se charge par pages et en continu : descendez pour afficher les messages plus anciens (jusqu'aux plus vieux du serveur)."),
        ("Conversations",
         "Les messages d'un même fil sont regroupés en UNE ligne avec le nombre de messages. Ouvrir la ligne affiche le dernier message ; "
         "« Conversation · N autres messages » au-dessus du corps liste les précédents (cliquez pour les lire). Archiver, supprimer, marquer, "
         "reporter ou ranger une conversation vaut pour tous ses messages du même dossier. Ouvrir une conversation la marque lue.\n"
         "Désactivation : Paramètres → Gestes & disposition → « Regrouper en conversations ». Les résultats de recherche restent à plat."),
        ("Catégories",
         "Comme dans Spark, la boîte de réception range automatiquement vos messages en groupes : Épinglés, Attribués à moi (vous êtes le seul destinataire d'une vraie personne, ou une tâche ou une relance est posée dessus), Invitations reçues, Réponses aux invitations, Notifications et Newsletters. En haut de la boîte unifiée, une rangée par groupe (Épinglés, Notifications, Newsletters, Invitations…) affiche son nombre de non lus et seulement les noms des expéditeurs ; un clic ouvre le groupe, « Principal » en revient. Sous les rangées, la liste est découpée par période : Aujourd'hui, Hier, La semaine dernière, puis chaque mois, puis chaque année.\n• Paramètres → Groupes : pour chaque groupe, « Grouper » (pastille à part) ou « Afficher tout dans la boîte principale », et un interrupteur général.\n• Chaque boîte mail peut avoir ses propres réglages (carte « Boîte mail » de la même page) : regrouper ou non, et mode de chaque groupe."),
        ("Priorités des messages",
         "Trois niveaux : haute ❗, normale, basse ⬇. Dans la rédaction, le bouton « Priorité » (drapeau, en bas) marque votre message : le destinataire voit l'urgence si son logiciel la gère (en-têtes X-Priority et Importance).\n• Sur un message reçu : clic droit → Priorité, ou Ctrl+K → « Priorité : haute ». Votre choix prime sur celui de l'expéditeur, il est partagé avec vos autres machines mais jamais envoyé au serveur.\n• La marque ❗ / ⬇ apparaît dans la liste ; la colonne Informations indique le niveau.\n• Tri « Par priorité » de la boîte de réception : votre niveau d'abord, puis la priorité estimée par l'IA, puis la date."),
        ("Accusés de lecture",
         "Dans la rédaction, le bouton « Accusé » (œil) demande un accusé de lecture (Paramètres → Apparence → Accusés de lecture pour le demander d'office). Quand le destinataire lit votre message et que son logiciel envoie l'accusé, un œil 👁 apparaît sur le message dans « Envoyés » (infobulle : qui, quand) et, si vous le souhaitez, une notification vous prévient.\n• Quand on vous demande un accusé, MintMail vous propose de l'envoyer, ne l'envoie jamais, ou l'envoie toujours (réglage).\n• Limite : seul le logiciel du destinataire décide d'envoyer l'accusé (Gmail n'en envoie pas). MintMail n'utilise aucune image espion."),
        ('Intégrations (Teams, Slack, notes…)',
         "Comme dans Spark, envoyez un message vers vos autres outils : clic droit sur un message, ou palette Ctrl+K (« Envoyer vers… »). Paramètres → Intégrations :\n• Microsoft Teams et Slack : collez l'adresse du webhook entrant de votre canal.\n• Notes Markdown (dossier) et Obsidian : le message est enregistré en note ; Obsidian l'ouvre dans votre coffre.\n• Bear (Mac) : « Ouvrir dans Bear ».\n• Todoist : une tâche est créée (jeton d'API, projet facultatif). Notion : une page est ajoutée à votre base (jeton et identifiant de la base).\n• Bouton « Envoyer un test » pour vérifier. Rien n'est envoyé sans votre geste ; les clés et adresses sont gardées dans le trousseau du système, et seules des adresses HTTPS publiques sont acceptées."),
        ("Dossiers de vos boîtes",
         "Tous les dossiers IMAP de chaque compte sont visibles dans la barre latérale (arborescence repliable, nombre de non lus). "
         "• Cliquez un dossier pour le parcourir ; le bouton « anciens messages » charge plus loin dans l'historique.\n"
         "• Déplacer : touche V, menu clic droit ou ☰, palette (« Déplacer vers… »), ou l'IA.\n"
         "• Créer, renommer, supprimer un dossier ou un sous-dossier : clic droit sur un dossier ou un compte.\n"
         "• Les dossiers spéciaux (Envoyés, Brouillons, Archives, Spam, Corbeille) sont reconnus quelle que soit la langue du serveur."),
        ("Favoris, épingles, reports, relances",
         "• Favori (S) : étoile synchronisée avec le serveur. Épingle (P) : garde le message en haut de la liste ; elle est AUSSI enregistrée sur la boîte (mot-clé IMAP), donc visible sur vos autres postes à leur prochaine synchronisation. "
         "Sur Gmail, c'est une ÉTIQUETTE « MintMail-Epingles », visible dans Gmail (web et mobile) ; sur un serveur IMAP standard, un mot-clé IMAP, invisible dans la plupart des messageries web mais vu par vos autres postes MintMail. Si le serveur ne peut pas la garder, MintMail vous prévient au premier essai et l'épingle reste sur ce poste seulement ; « mintmail --check-pins » donne le verdict exact. "
         "Palette → « Envoyer mes épingles vers la boîte » envoie celles faites avant la 1.13.2.\n"
         "• Reporter (H = demain 8 h, ou clic droit → Reporter) : le message disparaît puis revient en haut de la boîte à l'heure choisie "
         "(plus tard aujourd'hui, demain, ce week-end, lundi, la semaine prochaine…).\n"
         "• « Me rappeler si pas de réponse » (menu ⋯ du lecteur ou clic droit) : MintMail vous prévient si le destinataire n'a pas répondu après 3 jours."),
        ("Rechercher",
         "Ctrl+F ou / : la recherche est instantanée sur l'objet, l'expéditeur, les destinataires et le corps des messages téléchargés.\n"
         "Opérateurs combinables : from:marie · is:unread · is:starred · has:attachment (ex. « from:marie facture is:unread »).\n"
         "• « 🔎 Chercher aussi sur le serveur » (sous la recherche, ou palette) interroge tout le serveur, même les messages jamais "
         "téléchargés, et ajoute les résultats à la liste.\n"
         "• Recherche en langage naturel : commencez par « ? » (ex. « ? les mails non lus de Marie cette semaine ») — l'IA traduit votre phrase en critères.\n"
         "• « Enregistrer la recherche » en fait une vue permanente dans la barre latérale."),
        ("Actions sur plusieurs messages",
         "Mode sélection (X) → cochez ou Ctrl+A, puis archiver (E), supprimer, marquer, déplacer (V), spam (!)… Une barre d'actions groupées s'affiche. "
         "Les actions sont instantanées ; un bandeau « Annuler » reste disponible quelques secondes."),
        ("Gestes de balayage (swipe)",
         "Faites glisser une ligne à la souris, au pavé tactile ou au doigt. Par défaut : droite = archiver, droite longue = supprimer, "
         "gauche = reporter, gauche longue = lu/non lu. Personnalisable dans Paramètres → Gestes & disposition (archiver, supprimer, "
         "reporter, lu, favori, épingle, spam, bloquer, rien) et inversion du sens pour le pavé tactile."),
        ('Recherche avancée',
         "Dans la barre de recherche : mots libres, plus des filtres combinables — from:nom, is:unread, is:read, is:starred, is:pinned, has:attachment, after:2026-11-01, before:2026-12-01 (dates AAAA-MM-JJ ; after: inclus, before: exclu). Exemple : facture from:ovh after:2026-01-01 has:attachment. Les mêmes critères sont envoyés au serveur pour chercher aussi dans les messages que MintMail n'a pas encore téléchargés."),
        ('Bulle de réponse et flèches du clavier',
         "• Sous le message, la bulle de réponse accepte plusieurs lignes (Entrée = nouvelle ligne, Ctrl+Entrée = envoyer), propose « Répondre à tous » quand il y a d'autres destinataires, et « Agrandir » pour continuer dans la fenêtre de rédaction complète avec le texte déjà saisi.\n• Flèches ↑/↓ (comme Spark) : elles déplacent seulement la surbrillance ; Entrée ouvre le message. Réglable dans Paramètres → Gestes & disposition (« Flèches ↑/↓ : surligner sans ouvrir »)."),
        ('Attribuer et partager',
         "Menu ⋯ du message, clic droit ou palette :\n• Attribuer à… : choisissez la personne, un mot d'introduction et une échéance. MintMail prépare le transfert (que vous relisez avant d'envoyer), crée la tâche « Attribué à … » avec son échéance (visible dans Aujourd'hui) et vous relance si la personne n'a pas répondu sous 3 jours.\n• Partager… : transfère le message pour information, avec votre mot d'introduction. Rien ne part sans que vous validiez la fenêtre de rédaction."),
    ]},
    {"id": "today", "title": "Aujourd'hui, tâches et créneaux", "items": [
        ("Page « Aujourd'hui » (touche T)",
         "Touche T, menu ☰ → Aujourd'hui, ou palette. Une seule fenêtre pour démarrer la journée :\n"
         "• 📅 Agenda du jour (Google Agenda, si activé : Paramètres → Agenda). Option : Paramètres → Apparence → « Ouvrir la page Aujourd'hui au lancement ».\n"
         "• ⚡ À traiter en priorité : vos messages NON LUS que le tri IA juge importants (clic = ouvre le message). Sans IA, le tri se limite à des indices simples.\n"
         "• ☑ Tâches ouvertes, en retard d'abord (cochez pour terminer, ✉ pour ouvrir le message d'origine) et un champ pour en ajouter une.\n"
         "• ⏳ En attente de réponse : vos relances programmées (« Me rappeler si pas de réponse »).\n"
         "• ✨ Brouillons de réponse préparés par l'IA, à relire (voir plus bas)."),
        ("Tâches et échéances",
         "• Créer : clic droit sur un message → « ✔ Ajouter aux tâches… », ou « ✨ Ajouter les N tâche(s) détectée(s) » (celles trouvées par l'analyse IA du message), "
         "ou palette → « Nouvelle tâche… », ou le champ de la page Aujourd'hui.\n"
         "• L'échéance est lue dans le texte, en français, anglais, néerlandais, allemand ou espagnol (« tomorrow », « morgen », « übermorgen », « en 3 días », « 15 november », « by friday »…). Exemples en français : « demain », « après-demain », « avant vendredi », « ce vendredi », « le 15/11 », « avant le 20 novembre », "
         "« dans 3 jours », « dans 2 semaines », « la semaine prochaine », « fin de semaine », « fin du mois », « le 20 ». Un nom de jour désigne sa prochaine occurrence "
         "(aujourd'hui exclu, sauf « ce lundi »). Aucune date trouvée : la tâche n'a pas d'échéance. Les heures (« à 14 h ») ne sont pas lues.\n"
         "• Une tâche déjà ajoutée pour le même message n'est jamais dupliquée. Les tâches se synchronisent entre vos machines (la modification la plus récente l'emporte)."),
        ("Proposer des créneaux (d'après Google Agenda)",
         "Clic droit sur un message → « 📅 Proposer des créneaux (agenda) » → 30 min / 1 h / 1 h 30. MintMail lit votre agenda, trouve 3 créneaux libres sur des jours "
         "ouvrables DIFFÉRENTS et ouvre la réponse avec le texte « Je vous propose les créneaux suivants : … » à relire et envoyer.\n"
         "Règles fixes : lundi–vendredi, de 9h00 à 17h30, à partir de dans 2 heures, sur les 15 prochains jours ; les événements « occupés » (y compris les journées entières) "
         "bloquent, les événements marqués « disponible » non. Le texte suit la langue de l'interface. Nécessite Google Agenda activé (Paramètres → Agenda) ; l'option n'apparaît pas sinon."),
        ("Brouillons de réponse préparés par l'IA (optionnel)",
         "Paramètres → IA → « Préparer des brouillons de réponse (messages importants) » (désactivé par défaut).\n"
         "• Quand arrive un message que l'IA juge important, de type « personne », qui attend une réponse (moins de 3 jours), MintMail prépare un brouillon dans Brouillons "
         "(3 par passage au maximum). Il n'est JAMAIS envoyé : vous l'ouvrez, le relisez, le corrigez, puis vous envoyez.\n"
         "• Le brouillon imite votre style d'après quelques-uns de vos messages envoyés : ces extraits sont donc envoyés au fournisseur d'IA (jamais avec Ollama).\n"
         "• L'IA a pour consigne de ne rien inventer : toute information manquante est marquée [À COMPLÉTER : …] — relisez avant d'envoyer, un modèle peut se tromper.\n"
         "• Les brouillons préparés apparaissent aussi dans la page Aujourd'hui (touche T)."),
    ]},
    {"id": "context", "title": "Clic droit, palette et raccourcis", "items": [
        ("Menu clic droit sur un message",
         "• Répondre, Répondre à tous, Transférer, ✨ Répondre avec l'IA.\n"
         "• Archiver, Supprimer, Marquer lu/non lu, Favori, Épingler, Reporter, Déplacer vers un dossier.\n"
         "• Signaler comme spam, Mettre l'expéditeur en spam, Bloquer l'expéditeur, Voir tous ses messages, Ajouter aux contacts, "
         "Se désabonner (si le message le propose).\n"
         "• Section ✨ IA : Ranger dans le dossier suggéré (ou « selon vos habitudes », ou « Suggérer un dossier… »), Classer tous les messages de "
         "l'expéditeur, Classer ma boîte de réception, Toujours ranger cet expéditeur dans ce dossier (règle), Répondre avec l'IA ▸ (adaptée, accepter, "
         "refuser poliment, demander des précisions, autre créneau, ton formel, ton amical, très courte), Résumer la conversation, Résumer / analyser, "
         "Traduire, Ajouter à l'agenda (si un rendez-vous est détecté), Demander à l'assistant à propos de ce message.\n"
         "Si l'IA n'est pas activée, la section propose « Activer l'IA »."),
        ("Barre du lecteur",
         "Répondre, Répondre à tous, Transférer, Archiver, Supprimer, ✨ Répondre avec l'IA, Spam ▾ et Bloquer ▾ (ce message, l'adresse ou tout le "
         "domaine — avec l'adresse réelle écrite dans le choix), Déplacer, Reporter, Favori, Épingler, et le menu ⋯ (lu/non lu, spam, blocage, "
         "débloquer, rappel de relance, etc.).\n"
         "Au-dessus de la liste, le bouton ⋯ « Plus d'actions » ouvre le menu façon Spark : Répondre, Envoyer à nouveau (nouveau message prérempli), Bloquer, Déplacer, Marquer comme spam, Imprimer, Copier en Markdown, Envoyer vers vos intégrations, Toutes les actions (palette). Le bouton « Par date / Par priorité » trie la boîte de réception (la priorité vient de l'IA). Une pastille « N e-mails sont mis de côté » ouvre les messages reportés."),
        ("Palette de commandes (Ctrl+K)",
         "Tapez quelques lettres pour retrouver une action : répondre, archiver, déplacer vers un dossier, spam / bloquer l'expéditeur ou son domaine, "
         "se désabonner, résumer, traduire, ouvrir les contacts ou les identités, agenda et nouvel événement, boîte d'envoi, chercher sur le serveur, changer de vue, de style, "
         "de disposition, d'affichage… Entrée exécute, Échap ferme."),
        ('Raccourcis personnalisables',
         "Paramètres → Raccourcis : la liste complète des actions (messages, navigation, rédaction, application). Cliquez dans la colonne « Raccourci » puis tapez la combinaison voulue ; une touche déjà prise par une autre action est refusée. La croix désactive l'action, la flèche remet la valeur d'origine, « Tout remettre à la valeur d'origine » rétablit tout. Les raccourcis de rédaction ne valent que dans la fenêtre de rédaction."),
        ("Tous les raccourcis clavier",
         "@SHORTCUTS@"),
    ]},
    {"id": "write", "title": "Rédiger et envoyer", "items": [
        ("Options d'un message",
         "Le bouton « Options » de la rédaction réunit l'accusé de lecture, la priorité et, si gpg est installé, la signature et le chiffrement. Le bouton nomme ce qui est actif. Les fichiers joints apparaissent en vignettes, avec leur poids total en bas de la fenêtre."),
        ("Brouillons sur tous vos appareils",
         "« Enregistrer » range le brouillon dans le dossier Brouillons de votre boîte : vous pouvez le finir sur votre téléphone, et inversement. Il disparaît partout une fois le message envoyé. Pendant l'écriture, une copie est gardée sur cet ordinateur toutes les 20 secondes : une coupure ne fait plus perdre le texte."),
        ("Orthographe",
         "Les mots inconnus sont soulignés pendant la frappe. Clic droit sur le mot : suggestions, ou « Ajouter au dictionnaire ». La langue est reconnue d'après votre texte ; la citation et la signature ne sont pas vérifiées. Tout se fait sur votre machine, avec le correcteur du système (enchant-2, hunspell ou aspell) et ses dictionnaires. Sous Windows et macOS, rien n'est souligné tant que l'un d'eux n'est pas installé. Clic droit → « Vérifier l'orthographe » pour couper."),
        ("Relancer un message resté sans réponse",
         "Dans « Envoyés », ouvrez le message : la colonne Informations indique « aucune réponse depuis N jour(s) ». Clic droit → « Relancer (sans réponse) » (ou Ctrl+K → « Relancer ») ouvre un nouveau message dans le même fil : mêmes destinataires, objet « Re : … », un court rappel courtois à adapter, et votre message d'origine cité en dessous. Une réponse reçue (même sous un autre fil, avec le même objet) supprime l'indication."),
        ("Nouveau message, réponse, transfert",
         "C ou Ctrl+N : nouveau message. R / A / F : répondre, répondre à tous, transférer (le message cité est repris). Les adresses se "
         "complètent dès la première lettre, par nom, adresse ou société (sans tenir compte des accents), d'après votre carnet ET tous vos messages reçus ou envoyés ; "
         "plusieurs destinataires se séparent par une virgule, chacun est complété à son tour, et tout destinataire à qui vous écrivez entre dans le carnet. Cc et Cci s'affichent à la demande. "
         "Fermer la rédaction avec du contenu propose d'enregistrer un brouillon."),
        ("Réponse rapide",
         "Sous chaque message : quatre réponses toutes faites (« Merci ! », « OK, bien reçu 👍 »…) et un champ « Réponse rapide… » qui "
         "envoie une réponse courte sans ouvrir la rédaction. Le bouton ✨ développe votre phrase en réponse complète avec l'IA."),
        ("Signatures HTML",
         "Paramètres → Signatures : une signature par compte (mise en forme, liens, images), aperçu en direct. Elle est insérée automatiquement ; "
         "changer de compte dans le champ « De » change la signature."),
        ("Identités d'envoi (alias)",
         "Paramètres → Identités d'envoi : ajoutez une adresse supplémentaire (alias) rattachée à un compte, avec son nom affiché et sa signature. "
         "Elle apparaît dans le champ « De » de la rédaction (« · alias »). Quand un message reçu était adressé à un alias, la réponse part "
         "automatiquement de cet alias. Le serveur du compte doit autoriser l'alias."),
        ("Modèles de réponse",
         "Paramètres → Modèles de réponse : textes prêts à insérer (accusé de réception, proposition de rendez-vous…). Ils se synchronisent entre vos machines."),
        ("Envoi annulable et envoi différé",
         "• Après « Envoyer », un bandeau « Annuler » reste affiché quelques secondes (3 à 30 s, Paramètres → Apparence).\n"
         "• « Envoyer plus tard » (horloge) : choisissez ce soir, demain, lundi ou une date précise.\n"
         "• Les messages programmés partent même fenêtre fermée : une minuterie utilisateur (mintmail-outbox) lance « mintmail --send-due » chaque "
         "minute. Si elle n'est pas encore active dans votre session : systemctl --user daemon-reload && systemctl --user enable --now mintmail-outbox.timer.\n"
         "• Un double envoi est impossible (réservation atomique entre la fenêtre et la minuterie).\n"
         "• Palette → « Boîte d'envoi » : voir les messages en attente ou programmés, « Envoyer maintenant » ou « Annuler l'envoi »."),
        ("Pièces jointes à l'envoi",
         "Bouton trombone, ou glissez des fichiers depuis votre gestionnaire de fichiers sur la fenêtre de rédaction (zone des pièces jointes). "
         "Le total s'affiche ; au-delà de 20 Mo il passe en rouge : la plupart des serveurs refusent plus de 20-25 Mo."),
        ("✨ Aide à l'écriture",
         "Menu « ✨ IA » de la rédaction : rédiger à partir d'une idée, améliorer le texte, corriger l'orthographe, raccourcir, développer, ton plus "
         "formel, ton plus amical, traduire, suggérer un objet. L'opération s'applique à la sélection, sinon à tout votre texte (signature et "
         "citation exclues). Relisez toujours avant d'envoyer."),
    ]},
    {"id": "ai", "title": "Intelligence artificielle", "items": [
        ("Activer l'IA et choisir le fournisseur",
         "Paramètres → ✨ Intelligence artificielle. L'IA est désactivée par défaut.\n"
         "• NVIDIA (cloud) : collez votre clé API (nvapi-…), elle est stockée dans le trousseau du système.\n"
         "• Ollama (local) : tout reste sur votre machine, aucune clé. Installez Ollama, lancez « ollama serve » et téléchargez un modèle "
         "(« ollama pull llama3.2 »), puis cliquez « Détecter les modèles installés ».\n"
         "• Autre service compatible OpenAI : adresse (https://… ; http:// seulement sur cette machine ou le réseau local), modèle, clé facultative.\n"
         "« Tester la connexion » vérifie le tout. Le fournisseur, l'adresse et le modèle se synchronisent entre vos machines (la clé aussi, chiffrée)."),
        ("Confidentialité",
         "Une fois l'IA activée, le texte des messages traités est envoyé au fournisseur choisi (jamais avec Ollama). Réglage « Confidentialité » : "
         "texte complet (meilleurs résultats) ou minimal (500 premiers caractères). Les résultats sont gardés en cache local ; « Vider le cache IA » les "
         "efface. L'IA ne fait JAMAIS d'action sans votre accord : elle propose, vous confirmez."),
        ("Résumé de chaque message",
         "À l'ouverture, un encadré ✨ RÉSUMÉ affiche : une phrase de synthèse, les points clés, les tâches à faire, l'indication URGENT / peu important, "
         "et une alerte ⚠ si le message ressemble à de l'hameçonnage. Sans IA, un résumé local simple est affiché. Interrupteur « Analyser chaque "
         "message à l'ouverture » dans les réglages ; sinon, clic droit → Résumer / analyser. Pas de barre de boutons : toutes les actions sont dans le clic droit."),
        ("Assistant (Ctrl+J)",
         "Un panneau conversationnel capable d'AGIR sur votre boîte. Exemples :\n"
         "• « Résume ma boîte » · « Quels messages sont urgents ? »\n"
         "• « Classe mes derniers emails dans des dossiers »\n"
         "• « Crée un dossier Factures et range mes factures dedans »\n"
         "• « Archive les newsletters déjà lues » · « Mets en spam les mails promotionnels »\n"
         "• « Bloque le domaine exemple.com » · « Crée une règle pour les notifications GitHub »\n"
         "• « Rédige une relance polie à Marie » · « Ouvre les paramètres de l'IA »\n"
         "L'assistant affiche un plan d'actions (« 12 messages seront archivés »…). Vous validez ligne par ligne ou « Tout exécuter ». "
         "Les actions possibles : archiver, supprimer, spam, lu/non lu, favori, épingle, reporter, déplacer (le dossier est créé s'il manque), classer, "
         "créer un dossier, créer une règle, bloquer un expéditeur, rédiger, ouvrir une page de paramètres, résumer."),
        ("Classement par l'IA dans des dossiers",
         "• Dans l'assistant : « classe mes emails » ; ou clic droit → ✨ Classer tous les messages de l'expéditeur / Classer ma boîte de réception.\n"
         "• L'IA propose un dossier par message : un dossier existant en priorité, sinon un nouveau nom court (6 nouveaux dossiers au maximum). "
         "Elle suit vos habitudes de rangement, la langue de l'interface.\n"
         "• Rien n'est déplacé ni créé avant votre validation (ligne par ligne ou en bloc). Les dossiers manquants sont créés sur le serveur au moment de valider.\n"
         "• Pour un seul message : ✨ Ranger dans « … » (suggéré par l'analyse, ou « selon vos habitudes »), ou « Suggérer un dossier… »."),
        ("Vos habitudes de rangement",
         "Quand vous rangez des messages à la main dans un dossier, MintMail retient « expéditeur → dossier » (en local seulement). Dès la 2e fois, "
         "il suggère ce dossier (« selon vos habitudes ») ; à la 3e, il propose de créer une règle automatique. Paramètres → IA → « Oublier mes habitudes de rangement » efface tout."),
        ("Tri automatique",
         "• Tri : les nouveaux messages reçoivent une priorité (barre colorée, pastille « Important ») et les suspects sont signalés « Suspect ». Chaque fonction a son interrupteur dans les réglages de l'IA."),
        ("Absence du bureau et vacances",
         "Paramètres → Messagerie → Absence : choisissez le type (absence du bureau ou vacances), la période (dates ou nombre de jours), cochez la ou les boîtes mail concernées "
         "(par défaut toutes), vérifiez le message proposé (variables {debut} {fin} {retour} {jours}) puis activez.\n"
         "• Chaque réponse part de la boîte qui a reçu le message, avec SA signature (celle de l'alias si on vous a écrit sur un alias).\n"
         "• Une seule réponse par expéditeur et par absence ; jamais aux newsletters, notifications, listes de diffusion, robots ni expéditeurs bloqués ; option « seulement mes contacts ».\n"
         "• MintMail doit rester ouvert : les réponses partent à la synchronisation suivante. L'absence s'arrête seule le lendemain de la date de fin."),
        ("Importer ses boîtes depuis un autre logiciel",
         "Paramètres → Comptes → « Importer depuis un autre logiciel… ».\n"
         "• Thunderbird et Evolution : MintMail retrouve vos boîtes sur cet ordinateur (lecture seule), avec nom, signature et alias.\n"
         "• Outlook, Spark, Apple Mail, Gmail, autres : collez vos adresses e-mail, MintMail retrouve les serveurs (Gmail et Outlook se connectent par « Se connecter »).\n"
         "• Les mots de passe ne sont jamais importés (chaque logiciel les chiffre) : saisissez-les ensuite dans chaque compte.\n"
         "• Contacts : « Importer des contacts (CSV / vCard) » accepte les exports d'Outlook, Google Contacts, Spark et Apple."),
        ('Traduction des messages',
         "Quand un message est écrit dans une autre langue que la vôtre, un bandeau propose « Traduire en … » (désactivable : Paramètres → Apparence → Langue). Dans la rédaction, en répondant à un message étranger, le menu ✨ propose « Traduire mon texte en … » dans la langue de l'expéditeur. La langue est reconnue localement ; le texte n'est envoyé à l'IA qu'à votre demande (IA à configurer dans Paramètres → IA)."),
        ("Traduction, questions, agenda",
         "Clic droit → Traduire ce message (dans la langue réglée). Assistant ou « ? » : posez une question sur le message ouvert. "
         "Si l'IA détecte un rendez-vous : « Ajouter à l'agenda » (voir « Invitations et agenda »)."),
        ("Langue et ton",
         "Paramètres → IA : langue de l'IA (français, anglais, néerlandais, allemand, espagnol) et ton des rédactions (neutre, formel, amical)."),
        ("Limites à connaître",
         "Les modèles peuvent se tromper : vérifiez les résumés, les classements et les brouillons. Un petit modèle local est plus lent et moins précis "
         "qu'un grand modèle cloud. Une erreur de réseau ou de clé s'affiche en clair, sans bloquer le reste de MintMail."),
    ]},
    {"id": "filters", "title": "Spam, blocage, règles, désabonnement", "items": [
        ("Spam et blocage",
         "• Signaler comme spam (!) : déplace le message dans Spam.\n"
         "• Spam ▾ / Bloquer ▾ (lecteur) ou menu clic droit : choisissez le message seul, l'adresse de l'expéditeur, ou tout son domaine (@exemple.com). "
         "Tous les messages concernés sont déplacés aussitôt, et les prochains aussi (spam → Spam, bloqué → Corbeille).\n"
         "• Touche B : menu Bloquer. Débloquer : menu ⋯ du lecteur ou Paramètres → Filtres & blocage. Un bandeau Annuler reste disponible.\n"
         "• Les listes (bloqués, spam) se gèrent dans Paramètres → Filtres & blocage et se synchronisent entre vos machines."),
        ("Ce n'est pas du spam",
         "Un bon message est tombé dans Spam ? Ouvrez-le (dossier Spam) :\n"
         "• Bouton « ✔ Pas du spam » dans le lecteur (ou menu ⋯, clic droit, Spam ▾, palette Ctrl+K) : le message retourne en boîte de réception, "
         "ainsi que TOUS les messages du dossier Spam envoyés par la même adresse (variante : tout le domaine). Un bandeau Annuler reste disponible.\n"
         "• Le serveur est prévenu : le message perd son marquage « indésirable » ($Junk) et reçoit « non-spam » ($NotJunk), puis quitte le dossier Spam "
         "(sur Gmail, il perd l'étiquette Spam). Hors ligne, l'action est conservée et envoyée au retour du réseau.\n"
         "• L'expéditeur sort de la liste « envoyés en spam » : ses prochains messages ne sont plus reclassés dans Spam.\n"
         "• ✨ L'IA vous le suggère : dans le dossier Spam, quand elle juge un message légitime, la carte de résumé propose « Ce n'est pas du spam » "
         "et, si un dossier convient, « Pas du spam, ranger dans … » (tous les messages de l'expéditeur y vont alors). Elle apparaît aussi dans le clic droit, "
         "et vous pouvez écrire à l'assistant : « ce n'est pas du spam »."),
        ("Règles automatiques",
         "Paramètres → Filtres & blocage → Règles : « Si l'expéditeur / l'objet / le destinataire contient … alors » archiver, supprimer, spam, "
         "marquer lu, favori, épingler, ou ranger dans le dossier … Elles s'appliquent aux nouveaux messages (et « Appliquer maintenant » à la boîte). "
         "Une règle peut aussi naître du clic droit (« Toujours ranger… ») ou de l'assistant."),
        ("Se désabonner",
         "Quand un message contient un lien de désabonnement (newsletters), le bouton « Désabonner » apparaît sous l'en-tête, et la commande existe dans "
         "le clic droit et la palette. • Désabonnement en un clic (RFC 8058) : MintMail envoie la demande directement, de façon sécurisée (HTTPS), après votre confirmation. "
         "• Sinon par e-mail : le message de désabonnement est envoyé pour vous. • Sinon la page du service s'ouvre dans le navigateur. "
         "Ensuite, MintMail propose « Mettre en spam » si des messages arrivent encore."),
        ("Images distantes et hameçonnage",
         "Les images distantes (pixels espions) sont bloquées par défaut : bandeau « Images distantes bloquées » → Afficher, ou réglage global dans Apparence. "
         "Le HTML des messages est nettoyé (pas de scripts). Les messages suspects sont signalés."),
        ('Règles sur le serveur (Sieve) et import Thunderbird',
         "Paramètres → Filtres & blocage :\n• « Envoyer au serveur (Sieve) » : vos règles (et l'absence, voir Absence) sont installées sur le serveur, qui les applique même MintMail fermé. Il faut un serveur avec Sieve (ManageSieve, port 4190) et un mot de passe ; Gmail, Microsoft, iCloud et Yahoo n'en ont pas : MintMail doit y rester ouvert.\n• « Importer de Thunderbird… » : reprend vos filtres simples (une condition « contient » : de, objet, à/cc ; actions ranger, lu, favori, supprimer). Les filtres à conditions multiples, désactivés ou aux autres actions sont ignorés et comptés.\n• La règle « Épingler » n'existe pas en Sieve : elle reste appliquée par MintMail seulement."),
    ]},
    {"id": "attach", "title": "Pièces jointes, invitations, contacts, agenda", "items": [
        ("Pièces jointes reçues",
         "Sous l'en-tête : une pastille par fichier (miniature pour les images, nom, taille).\n"
         "• Clic : aperçu intégré des images et des fichiers texte (txt, csv, json, md, log…), sinon ouverture avec l'application par défaut (PDF, Office…).\n"
         "• Clic droit : Ouvrir, Aperçu, Enregistrer sous…, Copier le chemin.\n"
         "• « ⬇ Tout enregistrer » (2 fichiers ou plus) copie tout dans un dossier sans rien écraser.\n"
         "• Glisser une pastille vers le gestionnaire de fichiers ou le bureau copie le fichier.\n"
         "• Sécurité : les programmes et scripts (.exe, .sh, .desktop, .AppImage…) ne sont jamais ouverts depuis MintMail (enregistrement seulement) ; les fichiers HTML, SVG et Office avec macros demandent une confirmation."),
        ("Invitations",
         "Un message contenant une invitation (fichier .ics) affiche un encadré 📅 avec le titre, la date et le lieu :\n"
         "• Accepter / Peut-être / Refuser envoient la réponse iCalendar à l'organisateur (compris par Outlook, Google, Apple…), depuis l'adresse qui "
         "a reçu l'invitation.\n"
         "• « Ajouter à l'agenda » : envoi à Google Agenda s'il est activé (sans doublon si vous cliquez deux fois), sinon à votre agenda CalDAV, "
         "sinon ouverture du .ics dans l'agenda de votre système.\n"
         "• Avec Google Agenda activé, MintMail vérifie à l'ouverture si le créneau est libre : « ✔ Vous êtes libre » ou « ⚠ Conflit avec … (14:00–15:00) ».\n"
         "Une annulation d'événement est signalée."),
        ("Contacts",
         "Paramètres → Contacts : fiches (nom, e-mail, téléphone, société, notes), recherche, import et export vCard (.vcf). Les fiches manuelles "
         "se synchronisent entre vos machines ; les correspondants repérés automatiquement dans vos messages (« auto ») alimentent la complétion des adresses. "
         "Clic droit sur un message → Ajouter aux contacts."),
        ("Google Agenda (Gmail)",
         "Paramètres → Agenda (Google / CalDAV) → section Google Agenda. Mise en place, une seule fois :\n"
         "1. Connectez votre compte Gmail avec le fournisseur « OAuth » (Paramètres → Comptes).\n"
         "2. Console Google Cloud (même projet que pour Gmail) → API et services → Bibliothèque → « Google Calendar API » → Activer.\n"
         "3. « Autoriser Google Agenda » : une page Google s'ouvre et l'autorisation « calendar.events » est AJOUTÉE à celle de Gmail ; activez ensuite l'interrupteur « Utiliser Google Agenda » et cliquez « Tester ».\n"
         "Ce que ça apporte :\n"
         "• Les invitations acceptées et les rendez-vous détectés par l'IA (« Ajouter à l'agenda ») arrivent directement dans Google Agenda, sans doublon.\n"
         "• Palette (Ctrl+K) → « Agenda : prochains rendez-vous » : vos 14 prochains jours ; bouton « Nouvel événement… » pour en créer un (titre, date, heure, durée, lieu).\n"
         "• À l'ouverture d'une invitation, alerte de conflit ou confirmation que vous êtes libre sur ce créneau.\n"
         "Si « autorisation de l'agenda manquante » apparaît : refaites l'étape 3. Si « l'API Google Calendar n'est pas activée » : refaites l'étape 2. "
         "Jeton expiré après 7 jours : voir la remarque sur le mode « Test » dans « Connexion Google / Microsoft ». Le réglage se synchronise entre vos machines."),
        ("Agenda CalDAV (autre calendrier)",
         "Paramètres → Agenda (Google / CalDAV), section CalDAV : adresse du calendrier (Nextcloud, Radicale, Fastmail, iCloud…), identifiant, mot de passe, "
         "bouton « Tester ». HTTPS obligatoire (HTTP seulement sur le réseau local). Utilisé seulement si Google Agenda est désactivé ; "
         "MintMail y ajoute les événements, il ne lit pas ce calendrier."),
    ]},
    {"id": "sync", "title": "Synchronisation entre vos machines", "items": [
        ("Une seule machine veille pour toutes",
         "Quand vos machines sont reliées, une seule surveille chaque adresse : celle qui est allumée depuis le plus longtemps. Les autres ferment leurs connexions et attendent son signal, par le canal chiffré. Elles vont alors chercher le nouveau message, une seule fois. Si la machine qui veille s'éteint, une autre reprend en une minute environ, tout de suite si MintMail y est fermé normalement. Si une adresse est refusée chez elle, une autre s'en charge. Paramètres → Comptes l'indique : « Veillée par une autre de vos machines ». Toutes vos machines doivent avoir la version 1.61 ou plus récente ; une machine plus ancienne continue de relever de son côté."),
        ("Principe",
         "MintMail synchronise automatiquement vos réglages entre vos ordinateurs, sans serveur ni compte : détection sur le réseau local, échange chiffré "
         "et authentifié. Synchronisés : comptes (avec mots de passe ou jetons OAuth), signatures, IA (fournisseur, modèle, clé), modèles de réponse, règles, "
         "blocages et spam, recherches enregistrées, identités d'envoi, contacts, apparence, gestes, conversations, CalDAV. "
         "Non synchronisés : le courrier lui-même (chaque machine le lit sur le serveur), la taille de fenêtre, la disposition, le zoom, les dossiers repliés, "
         "vos habitudes de rangement."),
        ("Mise en place",
         "Paramètres → Synchronisation P2P : activez-la et saisissez le MÊME code de jumelage (12 caractères minimum ; « Générer » en propose un) "
         "sur chaque machine. Un ancien code plus court désactive la synchro : générez-en un nouveau. Les machines doivent être sur le même réseau "
         "(ou saisissez l'adresse IP d'une machine dans « Pairs fixes » — utile à travers un VPN), avec les horloges à l'heure (la modification la plus "
         "récente l'emporte). Ports : UDP 54321 (découverte) et TCP 54322 (échange) à autoriser dans un pare-feu."),
        ("Le voyant ⇄ et le diagnostic",
         "Le voyant en pied de barre latérale indique l'état (« 1 pair(s) », « synchronisé à 14:32 », « aucune machine vue »…). La page de synchronisation "
         "montre le diagnostic réseau : adresses, ports en écoute, annonces envoyées / reçues, machines d'une autre version, code trop court. "
         "« Rechercher les machines » sonde le réseau local si la détection automatique est bloquée (box, VPN, Wi-Fi invité). "
         "Toutes les machines doivent avoir la même version de MintMail."),
        ("Sécurité de la synchro",
         "Le canal est chiffré et authentifié par le code de jumelage ; les mots de passe ne circulent jamais en clair ; les données reçues sont "
         "strictement validées avant d'être appliquées. Gardez le code secret : quiconque le connaît et partage votre réseau peut se jumeler."),
        ('Actions en direct entre vos machines',
         "Quand la synchronisation entre postes est active, lire un message, le mettre en favori ou en épingle, le déplacer ou le supprimer est annoncé aussitôt à vos autres machines du réseau local (canal chiffré), sans attendre le serveur de courrier : la liste s'y met à jour en une ou deux secondes. Le serveur reste la référence : la machine qui agit lui envoie l'action, les autres ne modifient que leur copie locale (jamais d'écho ni de boucle). Les machines sur un autre réseau suivent via le serveur, comme avant."),
    ]},
    {"id": "offline", "title": "Hors ligne et fiabilité", "items": [
        ("Clic droit : le menu court",
         "Un clic droit sur un message affiche l'essentiel avec des icônes en couleur : Répondre / Répondre à tous / Transférer, Archiver, Supprimer, Spam, lu / non lu, favori, épingle. Le reste est rangé en sous-menus : Reporter, Déplacer vers, Priorité, ✨ IA, Organiser (tâche, créneaux, rappel, attribuer, partager, désabonnement), Expéditeur (tous ses messages, bloquer, contact, copier l'adresse) et Plus (imprimer, PDF, Markdown, envoyer à nouveau, vers d'autres applications). Ctrl+K reste la liste complète de toutes les commandes."),
        ("Pastille de non lus sur l'icône",
         "Le nombre de messages non lus de la boîte de réception s'affiche en temps réel, comme sur un téléphone : pastille rouge sur l'icône de la fenêtre (barre des tâches, Alt-Tab) et de la zone de notification, compteur natif du lanceur sur les bureaux compatibles (Plank, Dash to Dock, Ubuntu Dock, KDE), pastille du Dock sous macOS. Au-delà de 99 : « 99+ ». Le titre de la fenêtre reste aussi « MintMail (N) »."),
        ("Activité des boîtes en direct",
         "Sous la liste des dossiers, une bande montre en temps réel ce que MintMail fait avec vos boîtes : relève (⟳ animé), suppressions et déplacements envoyés au serveur, refus du serveur, réception instantanée. Cliquez dessus (ou Ctrl+K → « Activité ») pour l'historique complet, avec heure ; « Copier » pour me l'envoyer en cas de souci.\n• ✔ vert : fait sur le serveur ; ⚠ : hors ligne ou en attente ; ✖ rouge : refusé — le message concerné réapparaît alors à la prochaine relève (c'est la cause d'un message « effacé qui revient »).\n• Un message supprimé ou déplacé ici n'est plus ramené par une relève qui était déjà en route ; la bande l'indique."),
        ("Cadre de lecture vide",
         "Si le message ne s'affiche pas (cadre blanc), MintMail le détecte seul après deux messages et passe au lecteur simple (texte, images, liens), en le disant dans le journal d'activité. Vous pouvez aussi le demander : Ctrl+K → « Lecteur de messages : passer au lecteur simple ». Depuis un terminal : MINTMAIL_QT_NO_WEBENGINE=1 mintmail. Pour retenter le lecteur complet : Ctrl+K → « retenter le lecteur complet », puis relancez."),
        ("Erreurs 429 / quotas (Gmail…)",
         "Gmail limite le nombre de connexions simultanées (15 par compte, toutes machines et applications confondues), le débit et le nombre de requêtes. MintMail ralentit donc tout seul : quand le serveur prévient lui-même, une relève de contrôle tous les quarts d'heure suffit ; passage sur les autres dossiers toutes les 5 à 10 minutes. Sur une réponse 429 ou « trop de connexions », MintMail attend 30 s, 1, 2, 5 puis 10 min avant de réessayer, et le dit dans le journal d'activité. Si vous lisez la même boîte sur plusieurs machines, la limite se partage : ce sont autant de connexions pour Google."),
        ("Blocage « trop de tentatives »",
         "Quand un serveur refuse la connexion (mauvais mot de passe, trop d'essais, trop de connexions), MintMail s'interdit de réessayer pendant 2, 5, 15, 30 puis 60 minutes au lieu d'insister (c'est ce qui fait bloquer une adresse). Le journal d'activité l'indique ; vos actions restent en attente sans être perdues. Corrigez le mot de passe dans Paramètres → Comptes : le frein se lève tout de suite."),
        ("Mode hors ligne",
         "Si le réseau tombe, vos actions (déplacer, archiver, supprimer, marquer lu, favori) restent instantanées dans l'interface et sont enregistrées : "
         "elles sont rejouées dans l'ordre dès le retour du réseau. Le message d'état indique « Hors ligne — N action(s) en attente ». "
         "Un refus définitif du serveur abandonne l'action avec un message clair (jamais de boucle infinie)."),
        ("Envois jamais perdus",
         "Un message dont l'envoi échoue à cause du réseau est conservé et réessayé automatiquement (chaque minute, jusqu'à 10 fois). Un refus du serveur "
         "(adresse refusée, identifiants…) vous est rendu avec « Rouvrir » pour corriger. Les messages programmés partent aussi fenêtre fermée (voir « Envoi annulable et envoi différé »)."),
        ("Réception en temps réel",
         "MintMail utilise IMAP IDLE : les nouveaux messages arrivent en quelques secondes, avec une notification de bureau (désactivable). "
         "Une actualisation complète a lieu toutes les N minutes (Apparence, 1 à 60) ou à la demande (Ctrl+R). "
         "Tous les dossiers de toutes les boîtes (Archive, Spam, Corbeille, vos dossiers) sont lus en fond au démarrage (messages récents et tous les non lus), puis relevés toutes les 5 à 10 minutes. Un tri fait dans MintMail sur une autre de vos machines reliées y apparaît aussitôt."),
        ("Performances",
         "Connexions IMAP persistantes, chargement progressif, liste mise à jour sans reconstruction, actions groupées en une transaction : archiver ou "
         "mettre un expéditeur en spam se fait en quelques millisecondes dans l'interface, le serveur suit en arrière-plan."),
        ('Sauvegarde, restauration et mode sans échec',
         "Paramètres → Application → Maintenance :\n• Créer une sauvegarde : un seul fichier .zip avec réglages et cache (mots de passe exclus, ils restent dans le trousseau), lisible par vous seul.\n• Restaurer : l'état actuel est d'abord sauvegardé (before-restore-…), donc la restauration est annulable. Relancez ensuite MintMail.\n• Contrôler maintenant / rapport de diagnostic : vérifie la base et les réglages, enregistre un rapport sans mot de passe à joindre à une demande d'aide.\n• Mode sans échec : après 3 démarrages ratés de suite (ou « mintmail --safe-mode »), MintMail démarre sans synchronisation entre machines, alertes, sons ni absence automatique, sans toucher à vos réglages, et met de côté (jamais supprime) une base ou un fichier de réglages illisible. Lignes de commande : --backup, --restore."),
    ]},
    {"id": "look", "title": "Apparence et réglages", "items": [
        ("Saisons et fêtes",
         "Le bandeau d'accueil suit aussi le calendrier : hiver, printemps, été, automne, et les fêtes (Saint-Nicolas, Noël, Nouvel An, Saint-Valentin, Pâques, 1er mai, Halloween), avec un mot dans la salutation. Le décor s'anime quand vous arrivez sur la fenêtre ou survolez le bandeau, puis se fige au bout de 40 secondes pour ménager la batterie. Paramètres → Apparence : garder le bandeau sans décor, ou le décor sans mouvement."),
        ("Retrouver un réglage",
         "En haut à gauche des Paramètres, « Rechercher un réglage » ne garde que les pages qui en parlent ; Entrée ouvre la première. Tapez par exemple « accusé », « son » ou « glisser »."),
        ("Bandeau d'accueil et boutons rapides",
         "En grand, la boîte de réception et les non lus s'ouvrent sur un bandeau dont le ciel suit l'heure, avec vos messages non lus et reçus aujourd'hui. Paramètres → Apparence pour le masquer. Au survol d'un message, trois boutons apparaissent à droite : archiver, supprimer, épingler. Un seul clic suffit, sans ouvrir le message. Les messages non lus sont posés sur un fond plus marqué, les messages lus s'effacent."),
        ("Styles et thème",
         "Paramètres → Apparence : quatre styles — Aurora (sombre lumineux, défaut), Papier (clair chaleureux), Terminal (vert sur noir), Ardoise (sobre, façon Spark : lignes à plat, sélection pleine) — chacun en clair ou "
         "sombre (ou selon le système), couleur d'accent, densité de la liste (compacte, confortable, aérée), zoom du texte des messages. "
         "☰ → « Basculer clair / sombre » pour changer en un clic."),
        ("Autres réglages",
         "• Charger les images distantes (non recommandé) · notifications de bureau · fréquence d'actualisation · délai d'annulation d'envoi · langue de l'interface (redémarrage nécessaire). Langues : français, anglais, néerlandais, allemand, espagnol — les trois dernières sont des traductions par IA non relues par des locuteurs natifs, et l'aide F1 reste en anglais pour elles.\n"
         "• Gestes & disposition : disposition, gestes de balayage, inversion pavé tactile, conversations.\n"
         "• Aide (F1) → Raccourcis : liste des touches. « Rétablir l'apparence et la disposition par défaut » remet les valeurs par défaut."),
        ("Pages de paramètres",
         "Comptes · Apparence · Filtres & blocage · ✨ IA · Mises à jour · Gestes & disposition · Signatures · Identités d'envoi · Modèles de réponse · Contacts · Agenda · Synchronisation. "
         "L'aide (F1) contient les raccourcis, les options en ligne de commande et les crédits. Échap ferme la fenêtre des paramètres."),
        ('Notifications dosées',
         "Paramètres → Application → Notifications :\n• Prévenir pour : tous les messages, personnes seulement (ni newsletters ni notifications), contacts et VIP seulement, ou aucune alerte.\n• Décochez une boîte mail pour ne plus recevoir d'alerte pour elle. VIP : une adresse par ligne.\n• Silence horaire (ex. 22:00 → 07:00, passe minuit) : ni alerte ni son, le courrier arrive quand même.\n• Le nombre de messages non lus de la boîte de réception s'affiche dans le titre de la fenêtre et l'info-bulle de l'icône de notification."),
    ]},
    {"id": "updates", "title": "Mises à jour automatiques", "items": [
        ("Comment ça marche",
         "MintMail cherche une nouvelle version sur GitHub (dépôt réglé dans Paramètres → Mises à jour) à CHAQUE lancement puis toutes les heures et vous l'annonce. "
         "Une seule requête anonyme est envoyée, sans aucune donnée personnelle. Désactivable dans Paramètres → Mises à jour ; palette → « Rechercher les mises à jour » pour vérifier tout de suite. Quand une version est disponible, un BANDEAU apparaît en haut de la fenêtre dès l'ouverture (« Installer maintenant », « Notes de version », « Plus tard ») et une pastille « ⬆ Mise à jour X » reste dans la barre latérale. « Plus tard » repousse le bandeau de 24 h pour cette version ; ✕ le masque jusqu'au prochain lancement. Si la fenêtre n'est pas au premier plan, une notification de bureau annonce aussi la nouvelle version (une fois). Si la mise à jour est déjà installée, le bandeau propose simplement « Relancer maintenant ». « mintmail --check-update » donne le détail dans un terminal."),
        ("Installer en un clic",
         "Paramètres → Mises à jour → « Installer la mise à jour » (ou « Installer maintenant » dans le bandeau) : le paquet est téléchargé avec une barre de progression, sa signature est vérifiée, puis le système demande votre mot de passe "
         "administrateur. Le bandeau passe à « installé » avec un bouton « Relancer maintenant », qui apparaît aussi dans Paramètres → Mises à jour. Rien ne s'installe sans votre accord."),
        ("Sécurité des mises à jour",
         "• Chaque version est signée par SAEC. La clé de vérification est installée avec MintMail (/usr/share/mintmail/update-pubkey.pem, propriété de root) : "
         "aucun réglage, aucune « Release » et aucun compte GitHub piraté ne peut la remplacer. GitHub ne sert que de transport.\n"
         "• Refusés : signature absente ou invalide, paquet qui n'est pas MintMail, version qui n'est pas strictement plus récente (aucun retour en arrière), téléchargement corrompu ou trop gros, hôte inattendu.\n"
         "• Le programme qui installe s'exécute en administrateur, copie le paquet dans un dossier privé, re-vérifie tout sur cette copie, puis installe avec apt.\n"
         "• Sans clé de vérification installée, MintMail vous INFORME seulement des nouvelles versions."),
        ("Si l'installation automatique est désactivée",
         "La page Mises à jour en donne la raison. Clé de vérification absente : ce MintMail n'a pas été construit par la chaîne de publication signée. "
         "pkexec absent : sudo apt install policykit-1. Dans tous les cas, vous pouvez télécharger le .deb de la « Release » sur GitHub et faire : sudo apt install ./mintmail_X.Y.Z_all.deb."),
        ("Publier une version (développeurs)",
         "Voir docs/RELEASING.md dans le dépôt : numéro de version unique (fichier VERSION), journal CHANGELOG.md, étiquette vX.Y.Z, paquet signé par tools/release.sh."),
    ]},
    {"id": "security", "title": "Sécurité et vie privée", "items": [
        ("Où sont vos données",
         "• Réglages : {config}/config.json (mots de passe et clés dans le trousseau du système quand il est disponible).\n"
         "• Cache des messages : {data}/cache.db · Journal : {log} · Rapport de diagnostic : {data}/diagnostic.txt.\n"
         "• Le courrier reste sur votre serveur ; le cache local est une copie. Supprimer un compte efface son cache, pas vos mails."),
        ("Ce qui protège",
         "• Connexions IMAP/SMTP chiffrées (TLS) avec vérification des certificats ; OAuth sans mot de passe pour Gmail et Outlook.\n"
         "• Courrier reçu : le HTML est reconstruit par liste blanche (scripts, formulaires, cadres, redirections, styles dangereux supprimés) et "
         "affiché sous une politique de sécurité de contenu ; images distantes bloquées par défaut ; JavaScript désactivé ; aucun cookie ni cache conservé.\n"
         "• Liens : seuls http, https et mailto s'ouvrent (jamais file:, javascript:, smb:, ssh:…). Pièces jointes : programmes et scripts (.exe, .sh, .desktop, "
         ".AppImage…) jamais ouverts depuis MintMail (enregistrement seulement) ; fichiers à risque (HTML, SVG, macros Office…) demandent une confirmation.\n"
         "• Vos données : dossiers de MintMail en 0700 et fichiers en 0600 (courrier, pièces jointes, réglages, journal : illisibles par les autres comptes de la machine).\n"
         "• Synchronisation chiffrée et authentifiée, limitée au réseau local ; codes faibles refusés ; désabonnement et CalDAV en HTTPS, sans requête vers votre réseau interne.\n"
         "• IA : envoi de texte seulement si vous l'activez, jamais avec Ollama, aucune action sans validation ; un message piégé peut cependant tromper un modèle "
         "(résumé ou classement faussé) : vérifiez avant de valider.\n"
         "• Limites connues et rapport d'audit : fichier SECURITY.md (dépôt du projet et /usr/share/doc/mintmail/)."),
        ("Signaler une faille de sécurité",
         "Écrivez à contact@saec.me en décrivant le problème et comment le reproduire. Merci de ne pas le publier avant correction. Une version corrigée sera "
         "publiée dans les meilleurs délais ; seule la dernière version est maintenue."),
        ("Journal d'erreurs",
         "☰ → Journal d'erreurs affiche les derniers incidents. En cas de problème au démarrage, MintMail affiche un message clair et propose de mettre de côté "
         "réglages et cache (rien n'est supprimé)."),
    ]},
    {"id": "cli", "title": "Ligne de commande et dépannage", "items": [
        ("Options de la commande mintmail", "@CLI@"),
        ("MintMail ne démarre pas",
         "1. Lancez « /usr/bin/mintmail » dans un terminal : le message indique la cause.\n"
         "2. « /usr/bin/mintmail --diagnose » : rapport complet (copiez-le si vous demandez de l'aide).\n"
         "3. Interface Qt absente : « mintmail --install-qt » (installe PySide6 sans droits administrateur).\n"
         "4. Données endommagées : « mintmail --reset » (sauvegarde puis repart propre ; les comptes reviennent seuls si la synchro est active).\n"
         "MintMail utilise toujours /usr/bin/python3 : un autre Python (conda, pyenv…) ne gêne pas."),
        ("Une ancienne version s'ouvre / mauvaise icône",
         "Une ancienne installation locale (dossier ~/.local, /usr/local, /opt) peut masquer le paquet : « /usr/bin/mintmail --remove-local-install » la liste, "
         "puis « --yes » la met de côté. L'icône de la barre des tâches se met à jour après avoir fermé et rouvert la session."),
        ("Les machines ne se voient pas (synchro)",
         "Vérifiez dans Paramètres → Synchronisation P2P : le MÊME code (12 caractères minimum) partout, la même version de MintMail, le même réseau, "
         "les ports UDP 54321 / TCP 54322 ouverts. Essayez « Rechercher les machines », ou saisissez l'IP de l'autre machine dans « Pairs fixes »."),
        ("Gmail / Outlook refuse la connexion",
         "Avec un mot de passe : utilisez un mot de passe d'application (Gmail, Yahoo, iCloud) et activez l'accès IMAP du compte. Sans mot de passe : "
         "fournisseur « OAuth » (voir « Connexion Google / Microsoft »). Google en mode test : ajoutez votre adresse aux utilisateurs test."),
        ("L'IA ne répond pas",
         "Paramètres → IA → « Tester la connexion » donne la cause. Clé invalide ou quota dépassé (NVIDIA) ; Ollama non lancé ou modèle absent "
         "(« ollama serve », « ollama pull … ») ; adresse sans https:// pour un service distant."),
        ("Mise à jour et désinstallation",
         "Mise à jour : sudo apt install ./mintmail_X.Y.Z_all.deb (vos réglages et votre cache sont conservés). Désinstallation : sudo apt remove mintmail "
         "(ajoutez purge pour retirer aussi les fichiers du paquet ; vos données personnelles restent dans {config} et {data} jusqu'à ce que vous les supprimiez)."),
    ]},
    {"id": "about", "title": "À propos et crédits", "items": [
        ("MintMail {version}",
         "Le client mail pour Linux Mint dont l'IA est l'ADN : il lit, trie, résume, classe, rédige et agit avec vous — toujours avec votre accord.\n"
         "Application Qt (PySide6) / Python, sans service cloud imposé : vos mails, vos clés et vos réglages restent chez vous."),
        ("SAEC HOLDING",
         "MintMail est conçu, développé et maintenu par SAEC HOLDING LTD — https://saec.me · contact@saec.me\n"
         "Adresse : 20 Wenlock Road, London N1 7GU, Angleterre (Royaume-Uni).\n"
         "SAEC est un studio d'ingénierie logicielle : CRM et ERP sur mesure, sécurité, performance, middleware.\n"
         "© 2026 SAEC HOLDING LTD. Tous droits réservés sur le nom et le logo SAEC."),
        ("Licence",
         "Logiciel libre sous licence MIT : vous pouvez l'utiliser, le copier, le modifier et le redistribuer, à condition de conserver la mention de copyright et le texte de la licence (fichier LICENSE). "
         "Le logiciel est fourni « tel quel », sans garantie."),
        ("Composants libres utilisés",
         "• Qt et PySide6 (Qt Company / Qt for Python) — interface graphique, licence LGPLv3.\n"
         "• Python et sa bibliothèque standard (IMAP, SMTP, SQLite, chiffrement) — licence PSF.\n"
         "• SQLite — base de données locale, domaine public.\n"
         "Les services d'IA (Claude, OpenAI, NVIDIA, modèle local…) sont facultatifs : MintMail ne les contacte que si vous les activez et avec VOTRE clé."),
        ("Marques citées",
         "Gmail, Google Agenda, Microsoft 365, iCloud, Yahoo, Spark, Thunderbird, Slack, Todoist, Obsidian et les autres noms cités sont des marques de leurs propriétaires respectifs ; "
         "MintMail n'est ni affilié ni approuvé par eux."),
        ("Contact et assistance",
         "Écrire à contact@saec.me en joignant le rapport de « mintmail --diagnose » (sans mot de passe) ou celui de Paramètres → Maintenance."),
    ]},
]


# ----------------------------------------------------------------------------------------------- présentation (page d'accueil, icônes, astuces)
# Pour chaque section : (icône, accroche d'une phrase). L'anglais est dans locale/help_en.json (« meta », « home », « callouts »).
SECTION_META: Dict[str, Tuple[str, str]] = {
    "start": ("🚀", "Ajoutez votre compte et prenez vos repères en quelques minutes."),
    "read": ("📬", "Lire vite, trier sans effort : conversations, catégories, favoris, recherche."),
    "today": ("📅", "Votre journée d'un coup d'œil : agenda, priorités, tâches et créneaux."),
    "context": ("⌨", "Clic droit, palette de commandes et tous les raccourcis clavier."),
    "write": ("✍", "Rédiger, répondre, programmer l'envoi ; signatures, alias, modèles et aide de l'IA."),
    "ai": ("✨", "Résumés, assistant, classement, brouillons : une IA discrète, toujours sous votre contrôle."),
    "filters": ("🛡", "Spam, blocage, règles automatiques et désabonnement en un clic."),
    "attach": ("📎", "Pièces jointes, invitations, contacts et agendas."),
    "sync": ("🔄", "Retrouvez tout, à l'identique, sur vos autres machines."),
    "offline": ("📶", "Travaillez sans réseau : rien n'est perdu, tout part au retour du réseau."),
    "look": ("🎨", "Styles Aurora, Papier, Terminal et Ardoise, thème clair ou sombre, densité de la liste."),
    "updates": ("⬆", "Mises à jour signées, annoncées par un bandeau, installées en un clic."),
    "security": ("🔒", "Où sont vos données, ce qui les protège, comment signaler une faille."),
    "cli": ("🧰", "Options de la commande mintmail et solutions aux problèmes courants."),
    "about": ("💙", "Qui développe MintMail, licence et crédits."),
}

HOME: Dict = {
    "welcome": ("Bienvenue dans MintMail",
                "Un client mail rapide et soigné pour Linux Mint, avec une IA discrète qui vous fait gagner du temps. "
                "Vos mails, vos clés et vos réglages restent chez vous."),
    # (titre, texte, section ouverte au clic)
    "steps": [
        ("Ajoutez votre compte", "Paramètres (Ctrl+,) → Comptes → « ＋ Ajouter un compte ». Gmail et Outlook : connexion OAuth, sans mot de passe.", "start"),
        ("Prenez la boîte en main", "Cliquez un message pour le lire ; E archive, S met en favori, P épingle, T ouvre « Aujourd'hui ».", "read"),
        ("Activez l'IA, si vous le souhaitez", "Paramètres → ✨ Intelligence artificielle : résumés, brouillons, assistant (Ctrl+J), classement. Entièrement facultatif.", "ai"),
        ("Retrouvez tout sur vos autres machines", "Paramètres → Synchronisation P2P : comptes, signatures et réglages suivent d'un poste à l'autre.", "sync"),
    ],
    "tips": [
        "Ctrl+K ouvre la palette de commandes : presque toutes les actions s'y trouvent, il suffit de taper quelques lettres.",
        "T ouvre « Aujourd'hui » : votre agenda, vos priorités et vos tâches sur une seule page.",
        "Commencez une recherche par ? pour poser une question à l'IA, par exemple « ? factures de mars ».",
        "H reporte le message à demain 8 h.",
        "X active le mode sélection : cochez plusieurs messages, puis archivez, supprimez ou classez en une fois.",
        "J et K passent au message suivant ou précédent sans quitter le clavier.",
        "\\ bascule entre les colonnes et la liste seule : pratique sur un petit écran.",
        "Ctrl+J ouvre l'assistant IA.",
        "P épingle un message ; sur les serveurs qui l'acceptent, l'épingle suit vos autres postes.",
        "Paramètres → Apparence : choisissez Aurora, Papier, Terminal ou Ardoise, en clair ou en sombre.",
        "« mintmail --check-update », dans un terminal, indique si une nouvelle version vous attend.",
        "Quand une nouvelle version existe, un bandeau s'affiche à chaque démarrage ; « Plus tard » le cache 24 h.",
        "F1 ouvre cette aide à tout moment ; la recherche accepte un mot ou un bout de mot, sans accent.",
    ],
}

# Encadrés ajoutés à la fin d'une rubrique : (id de section, numéro de rubrique) -> texte
CALLOUTS: Dict[Tuple[str, int], str] = {
    ("start", 3): "Astuce : Ctrl+K ouvre la palette de commandes ; tapez quelques lettres pour trouver n'importe quelle action.",
    ("read", 5): "Astuce : commencez la recherche par ? pour poser une question à l'IA (par exemple « ? factures de mars »).",
    ("read", 6): "Astuce : X active le mode sélection, Ctrl+A sélectionne tout.",
}


def _lang_json():
    """Aide dans la langue de l'interface (dict) ou None pour le français (source dans ce fichier) ; sans aide dédiée : l'anglais."""
    import json
    from . import i18n
    lang = i18n.current()
    if lang == "fr":
        return None
    for code in (lang, "en"):
        try:
            with open(i18n.LOCALE_DIR / ("help_%s.json" % code), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    return None


def meta() -> Dict[str, Dict[str, str]]:
    """{id de section: {icon, tagline}} dans la langue de l'interface."""
    d = _lang_json()
    raw = d.get("meta") if d and d.get("meta") else SECTION_META
    return {k: {"icon": v[0], "tagline": v[1]} for k, v in raw.items()}


def home() -> Dict:
    """Accueil de l'aide : {welcome: (titre, texte), steps: [(titre, texte, section)], tips: [texte]}."""
    d = _lang_json()
    h = d.get("home") if d and d.get("home") else HOME
    return {"welcome": tuple(h["welcome"]), "steps": [tuple(s) for s in h["steps"]], "tips": list(h["tips"])}


def _callouts() -> Dict[Tuple[str, int], str]:
    d = _lang_json()
    if d and d.get("callouts"):
        out = {}
        for k, v in d["callouts"].items():
            sid, _, idx = k.partition(":")
            out[(sid, int(idx))] = v
        return out
    return CALLOUTS


def _data():
    """(sections, raccourcis, options) dans la langue de l'interface. Le français est la source ; une langue sans aide dédiée
    (locale/help_<langue>.json) retombe sur l'anglais, plus largement compris que le français."""
    import json
    from . import i18n
    lang = i18n.current()
    for code in ([lang] if lang != "fr" else []) + (["en"] if lang != "fr" else []):
        try:
            with open(i18n.LOCALE_DIR / ("help_%s.json" % code), encoding="utf-8") as f:
                d = json.load(f)
            return ([{"id": s["id"], "title": s["title"], "items": [tuple(i) for i in s["items"]]} for s in d["sections"]],
                    [tuple(x) for x in d["shortcuts"]], [tuple(x) for x in d["cli"]])
        except (OSError, ValueError, KeyError):
            continue
    return SECTIONS, SHORTCUTS_HELP, CLI_OPTIONS


def _fill(text: str, ctx: Dict[str, str]) -> str:
    for k, v in ctx.items():
        text = text.replace("{%s}" % k, v)
    return text


def shortcuts_text() -> str:
    return "\n".join("%-18s %s" % (k, d) for k, d in _data()[1])


def cli_text(ctx: Dict[str, str]) -> str:
    return "\n".join("%s\n    %s" % (c, _fill(d, ctx)) for c, d in _data()[2])


def sections(ctx: Dict[str, str]) -> List[Dict]:
    """Sections prêtes à afficher : espaces réservés remplacés, tableaux de raccourcis et d'options développés."""
    out, m, callouts = [], meta(), _callouts()
    for s in _data()[0]:
        items, kinds = [], []
        for n, (title, body) in enumerate(s["items"]):
            kinds.append("shortcuts" if body == "@SHORTCUTS@" else "cli" if body == "@CLI@" else "text")
            body = shortcuts_text() if body == "@SHORTCUTS@" else cli_text(ctx) if body == "@CLI@" else _fill(body, ctx)
            if (s["id"], n) in callouts:
                body = body + "\n" + _fill(callouts[(s["id"], n)], ctx)
            items.append((_fill(title, ctx), body))
        info = m.get(s["id"], {"icon": "•", "tagline": ""})
        out.append({"id": s["id"], "title": s["title"], "items": items, "kinds": kinds, "icon": info["icon"], "tagline": info["tagline"]})
    return out


def shortcuts() -> List[Tuple[str, str]]:
    """Raccourcis [(touches, action)] dans la langue de l'interface."""
    return list(_data()[1])


def cli_options(ctx: Dict[str, str]) -> List[Tuple[str, str]]:
    """Options de la commande [(commande, description)] avec les espaces réservés remplacés."""
    return [(c, _fill(d, ctx)) for c, d in _data()[2]]


def _norm(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def search_full(query: str, ctx: Dict[str, str]) -> List[Dict]:
    """Entrées contenant tous les mots de la recherche (sans accents ni casse) : [{sid, section, title, body}]."""
    words = [w for w in re.split(r"\s+", _norm(query).strip()) if w]
    if not words:
        return []
    hits = []
    for s in sections(ctx):
        for title, body in s["items"]:
            blob = _norm(title + " " + body + " " + s["title"])
            if all(w in blob for w in words):
                hits.append({"sid": s["id"], "section": s["title"], "title": title, "body": body})
    return hits


def search(query: str, ctx: Dict[str, str]) -> List[Tuple[str, str, str]]:
    """Entrées contenant tous les mots de la recherche (sans accents ni casse) : [(section, titre, texte)]."""
    return [(h["section"], h["title"], h["body"]) for h in search_full(query, ctx)]


def full_text(ctx: Dict[str, str]) -> str:
    """Toute l'aide en texte brut (tests, export)."""
    return "\n\n".join("%s\n%s\n%s" % (s["title"].upper(), "=" * len(s["title"]),
                                        "\n\n".join("%s\n%s" % (t, b) for t, b in s["items"])) for s in sections(ctx))
