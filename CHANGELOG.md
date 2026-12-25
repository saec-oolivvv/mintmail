# Changelog

## 1.62.2
- Corrigé : la recherche de mise à jour ne trouvait rien quand GitHub limitait votre connexion internet (60 demandes par heure, tous appareils réunis). MintMail passe alors par la page publique ; la signature est toujours vérifiée avant l'installation.

## 1.62.1
- Corrigé : cliquer « Boîte de réception » (ou tout autre dossier déjà choisi) alors qu'un message est ouvert ramène à la liste, au lieu de laisser le message affiché.
- Moins de connexions ouvertes chez vos fournisseurs : celles des contrôles périodiques sont refermées bien plus tôt.

## 1.62.0
- Clic droit → Classer : tous les messages d'un expéditeur, de son domaine, du même objet ou d'une conversation, dans un dossier créé au besoin, avec sous-dossiers par année, par mois ou par expéditeur. Le nombre de messages s'affiche avant de valider.
- Les prochains messages se classent tout seuls et restent toujours visibles dans « Non lus », avec alerte et son, même si une autre règle voulait les marquer lus.
- « Voir toutes ses conversations » cherche dans tous les dossiers, serveur compris.
- Bandeau d'accueil aussi dans « Non lus » ; il compte tous les messages non lus, dossiers compris.
- Corrigé : aucune alerte pour un nouveau message quand la boîte de réception était vide ; un message rangé par une règle ne disparaît plus un instant de l'écran.

## 1.61.0
- Vos machines reliées se partagent la veille : une seule surveille chaque adresse et prévient les autres, qui ferment leurs connexions. Si elle s'éteint ou si une adresse lui est refusée, une autre prend le relais toute seule.
- Relèves bien moins fréquentes : quand le serveur prévient lui-même, un contrôle tous les quarts d'heure au lieu de chaque minute ; sinon toutes les 3 minutes au plus tôt, 10 pour Gmail, Outlook et iCloud.
- Un serveur qui signale trop de connexions est ménagé pendant deux heures ; les connexions inutilisées sont rendues au bout de deux minutes.
- Toutes vos machines doivent passer en 1.61 pour que le partage soit complet.

## 1.60.0
- Bandeau d'accueil au fil de l'année : quatre saisons, et Saint-Nicolas, Noël, Nouvel An (avec compte à rebours), Saint-Valentin, Pâques, 1er mai et Halloween, avec un mot dans la salutation.
- Décors animés en douceur (neige, feuilles, feux d'artifice…), au repos après 40 secondes pour ménager la batterie ; réglables dans Paramètres → Apparence.
- Paramètres : avec une police large ou une petite fenêtre, un champ passe sous son étiquette au lieu de dépasser.

## 1.59.1
- Comptes : un identifiant qui ressemble à l'adresse à une ou deux lettres près est signalé à l'enregistrement.
- Corriger un compte refusé par son serveur relance la connexion tout de suite, sans attendre la fin de la pause.

## 1.59.0
- Paramètres redessinés : navigation avec icônes, recherche d'un réglage dans toutes les pages, adresses en cartes avec leur état (relevée à telle heure, en erreur et pourquoi), styles choisis sur aperçu.
- Rédaction plus simple : accusé de lecture, priorité, signature et chiffrement réunis dans « Options » ; fichiers joints en vignettes, avec leur poids total.
- Lecture : « Répondre » mis en avant, pièces jointes en tuiles avec leur type ou leur image.
- Corrigé : bandes grises autour des pièces jointes et titres invisibles quand le bureau n'a pas les mêmes couleurs que MintMail ; pages de réglages coupées dans une petite fenêtre ; cases cochées sans coche.

## 1.58.0
- Nouvelle apparence : bandeau d'accueil dont le ciel suit l'heure, avec vos messages non lus et reçus aujourd'hui (Paramètres → Apparence pour le masquer).
- Vraies icônes de couleur dans la barre latérale et les barres d'outils ; liste plus calme, où les messages non lus ressortent.
- Au survol d'un message : archiver, supprimer ou épingler en un clic, sans l'ouvrir.
- Épinglés, notifications et newsletters présentés en tuiles.
- Corrigé : première ligne d'une période écrasée (« Hier », « La semaine dernière »), colonne Informations illisible, boutons carrés au lieu d'arrondis, textes trop pâles en mode clair.

## 1.57.1
- Gmail : un message rangé sous plusieurs étiquettes se supprime en une seule fois (il fallait recommencer pour chaque étiquette) ; lu et favori s'appliquent aussi à tous ses exemplaires.

## 1.57.0
- Un message supprimé ou déplacé depuis un téléphone ou un autre logiciel disparaît aussi de MintMail, même s'il est ancien, et la liste est relue à neuf à chaque relève.
- Ajouter, modifier ou retirer une adresse ne fige plus la fenêtre, et la nouvelle boîte reçoit ses messages en direct sans redémarrer.
- « Charger les messages plus anciens » sous la liste : tout le contenu d'un dossier devient accessible, plus seulement les 60 derniers messages.
- Brouillons rangés dans la boîte : commencés ici, finis sur le téléphone, et inversement. Copie automatique toutes les 20 secondes pendant l'écriture ; Cci gardés.
- Orthographe soulignée pendant la frappe, suggestions au clic droit, dictionnaire personnel ; tout reste sur la machine.
- Fichiers déposés dans la rédaction et captures d'écran collées : joints au message. Alerte quand le texte annonce une pièce jointe absente.
- Afficher le message d'origine, l'enregistrer en .eml, ou le transférer en pièce jointe.
- Icônes des barres d'outils dessinées en entier (seul un coin était visible) ; menus Couper, Copier, Coller dans la langue de MintMail.
- Un message sans texte l'indique et nomme ses pièces jointes ; les rapports DMARC sont expliqués.
- IA : un message sans texte ou envoyé par une machine n'est plus transmis d'office ; modèle NVIDIA par défaut remplacé, avec relais si un modèle est introuvable.

## 1.56.7
- Restaurer une sauvegarde depuis MintMail ouvert : la sauvegarde est installée au lancement suivant, avant l'ouverture de la base (la remplacer pendant l'utilisation pouvait l'abîmer, et les réglages de la session écrasaient ensuite la restauration).
- Le fichier de sauvegarde (qui contient tout votre courrier) est privé dès sa création.
- Envoi : quand le serveur refuse une partie des destinataires, la barre d'état le dit (plus seulement le journal).
- « Je lui fais confiance » : si le choix ne peut pas être enregistré, le journal le signale.

## 1.56.6
- Envois différés : un gros message sur une connexion lente n'est plus jamais envoyé deux fois.
- Envoi refusé pendant que MintMail était fermé : le message n'est plus perdu, il est rouvert dans le rédacteur au lancement suivant.
- Message rouvert après un échec d'envoi ou une annulation : Cc, Cci et fil de réponse conservés.
- Envoi : les destinataires refusés par le serveur sont signalés ; une pièce jointe introuvable bloque l'envoi avec un message clair.
- Copie dans « Envoyés » : rangée seulement si le serveur ne l'a pas déjà fait (plus de doublon chez Outlook et Office 365).
- Marquer favori : un refus du serveur est signalé (l'état revenait sans explication).
- Recherche sur le serveur avec accents : fonctionne sur tous les serveurs (le texte accentué était refusé par beaucoup d'entre eux).
- Deux pièces jointes du même nom ne s'écrasent plus.
- Un message en cours de déplacement ne prend plus l'état lu ou favori d'un autre message.
- Synchronisation entre PC : les grosses synchronisations n'échouent plus en silence (calcul du chiffrement beaucoup plus rapide).

## 1.56.5
- Suppression : un message supprimé disparaît du premier coup et ne revient plus. Causes corrigées : sous Linux Mint (Python 3.12), MintMail ne voyait pas que le serveur sait déplacer et effacer de façon ciblée (capacités relues après la connexion) ; un message marqué « supprimé » mais pas encore effacé réapparaissait à la relève suivante ; une même action pouvait partir deux fois (relève automatique et geste simultanés), le second envoi était annoncé « refusé » puis le message restauré.
- Supprimer définitivement depuis la Corbeille juste après y avoir envoyé un message atteint bien la copie arrivée dans la Corbeille.
- Un effacement refusé par le serveur est maintenant signalé (il passait inaperçu).
- Sélection mixte (une partie déjà dans la Corbeille) : les messages déjà dans la Corbeille ne sont plus effacés définitivement sans confirmation.
- Corbeille et Spam reconnus sous plus de noms (Deleted Messages d'iCloud, Papierkorb, Prullenbak, Papelera, Cestino…).
- Envoi : si la copie du message ne peut pas être rangée dans « Envoyés », le journal le signale (le message, lui, est bien parti).

## 1.56.4
- Rédaction : « adresse invalide » à l'envoi après avoir choisi une proposition d'auto-complétion. Cause : avec deux destinataires ou plus et une virgule finale, les versions récentes de Python refusaient toute la chaîne. Les virgules en trop sont retirées, le champ est remis au propre à l'envoi, et le message d'erreur nomme l'adresse refusée. La proposition affichée est désormais exactement l'adresse insérée (plus de « · société »).

## 1.56.3
- « Je lui fais confiance » et « Ce n'est pas du spam » : le choix est gardé pour le message ET pour l'expéditeur ; le message ne redevient plus « suspect » (après une relève, un retour du Spam ou un nouveau message du même expéditeur).
- Mac : le glissé de suppression / archivage au pavé tactile atteint ses seuils du premier coup (il fallait souvent glisser deux fois).

## 1.56.2
- Rédaction : cliquer sur une proposition de l'auto-complétion insère bien l'adresse choisie (le choix est appliqué directement, sans dépendre de la mécanique interne de Qt).
- Spam absent d'une boîte Gmail : le journal indique maintenant si le serveur ne propose aucun dossier Spam (réglage Gmail « Afficher dans IMAP ») ou si le dossier est illisible, avec la raison.

## 1.56.1
- Recherche : un message présent dans plusieurs dossiers (Boîte de réception et « Tous les messages » de Gmail, copie envoyée à soi-même…) n'apparaît plus qu'une fois dans les résultats.

## 1.56.0
- Relancer un message resté sans réponse : sur un message envoyé, clic droit → « Relancer (sans réponse) » (ou Ctrl+K) ouvre un message de relance dans le même fil — mêmes destinataires, objet « Re : … », court rappel courtois à adapter, message d'origine cité. La colonne Informations indique « aucune réponse depuis N jour(s) » tant qu'aucune réponse n'est arrivée.

## 1.55.3
- Sélection multiple : un clic coche / décoche le message sans jamais l'ouvrir (l'ouverture rechargeait la liste « Non lus » et faisait perdre la sélection, d'où des suppressions en lot qui ne marchaient qu'à moitié).
- Lecteur simple : télécharge maintenant les images distantes autorisées du message (logos, bannières) au lieu d'afficher des pages grises. Les messages HTML y ont désormais un fond blanc (le texte sombre était presque illisible sur le thème sombre).

## 1.55.2
- Images absentes des messages : la détection « page vide » de la 1.55.1 se trompait (le texte lu est toujours vide quand JavaScript est coupé) et faisait passer à tort au lecteur simple, qui ne charge pas les images distantes. Détection retirée ; un ancien fichier « no-webengine » est effacé tout seul. Le basculement ne se fait plus que si le lecteur complet plante ou échoue vraiment.

## 1.55.1
- Cadre de lecture vide (Mac) : le lecteur complet (QtWebEngine) est surveillé — échec de chargement, processus d'affichage arrêté ou page vide malgré du texte (deux messages de suite) — et MintMail bascule seul, sans redémarrer, vers le lecteur simple (texte, images, liens), le dit dans le journal d'activité et s'en souvient (fichier « no-webengine »). Commandes Ctrl+K « passer au lecteur simple » / « retenter le lecteur complet » ; MINTMAIL_QT_NO_WEBENGINE=1 reste possible.
- Fermeture forcée (Mac) : à la fermeture, MintMail arrête la réception instantanée puis termine le processus de force (au plus 2,5 s après Cmd+Q / Quitter du Dock), pour qu'aucun fil de fond ni QtWebEngine ne le retienne.

## 1.55.0
- Erreurs 429 / quotas Gmail : la veille est beaucoup plus douce — veille légère 20 s (au lieu de 6 s) quand la réception instantanée marche, 40 s pour Gmail & co ; passage sur tous les dossiers 90 s (au lieu de 20 s), 4 min pour Gmail, 30 dossiers au plus et sans les vues Gmail « Tous les messages / Important / Suivis » qui doublent d'autres dossiers. Une réponse 429 / « quota » / « trop de connexions » (y compris du serveur de jetons Google) déclenche une attente de 30 s à 10 min au lieu d'une répétition immédiate, signalée dans le journal d'activité.

## 1.54.2
- Journal d'activité : chaque nouveau message y est expliqué (« « -50 % aujourd'hui » — Boutique → regroupé dans « Newsletters » (non lu) »), pour voir tout de suite pourquoi un message n'apparaît pas là où on l'attend : boîte principale, rangée de groupe en haut (Newsletters, Notifications…), déplacé par une règle ou une liste de spam, déjà lu.

## 1.54.1
- Icônes « classiques » : sous Linux, le clic droit et le rédacteur utilisent d'abord les icônes du thème du système (Mint-Y, Adwaita… : répondre, transférer, corbeille, étoile, dossier, imprimante…), et nos dessins vectoriels seulement quand le thème n'en a pas (macOS, Windows). Les symboles cryptiques du rédacteur (« • ≡ », « 1. ≡ », ❝, « Tₓ ») redeviennent de vraies icônes de liste, de citation et de gomme ; épingle et « Plus » redessinés.

## 1.54.0
- Clic droit refait, plus court et plus pratique : une trentaine d'entrées ramenées à 16 au premier niveau, avec des icônes en couleur (Répondre, Archiver, Supprimer, Spam, lu / non lu, favori, épingle…) ; le reste est regroupé en sous-menus Reporter, Déplacer vers, Priorité, ✨ IA, Organiser, Expéditeur, Plus. La palette Ctrl+K garde la liste complète.

## 1.53.0
- Pastille de messages non lus sur l'icône, en temps réel : pastille rouge avec le nombre sur l'icône de la fenêtre (barre des tâches, Alt-Tab) et de la zone de notification ; compteur natif du lanceur (protocole Unity : Plank, Dash to Dock, Ubuntu Dock, KDE) ; pastille du Dock sous macOS. « 99+ » au-delà de 99.

## 1.52.0
- Rédaction : l'auto-complétion des destinataires marche enfin comme attendu. Elle cherche dès la première lettre, par nom, adresse ou société (sans accents), dans le carnet ET dans tous les expéditeurs / destinataires déjà vus (avant : seulement les 300 premiers contacts, et rien du tout si le carnet était vide, car il n'était alimenté nulle part) ; elle complète chaque adresse d'une liste séparée par des virgules (avant : seulement la première) ; chaque destinataire d'un envoi entre dans le carnet ; le carnet reprend en arrière-plan les messages existants.

## 1.51.0
- Journal d'activité en direct : une bande sous les dossiers montre ce que MintMail fait avec chaque boîte (relève animée, « 3 nouveaux, 1 retiré du serveur », suppression / déplacement envoyés, refus du serveur, réception instantanée) ; clic ou Ctrl+K → « Activité » = historique complet avec l'heure, copiable.
- Mails effacés qui reviennent : (1) une relève dont la réponse datait d'avant votre geste ne les ramène plus (protection 3 min + actions en attente, y compris pour les autres dossiers et les gestes venus d'un autre poste) ; (2) un refus du serveur n'est plus silencieux : ligne rouge dans le journal ; (3) hors ligne / frein de connexion ne consomment plus les essais d'une action (elle ne peut plus être abandonnée à tort).
- Blocage IMAP « trop de tentatives » : après un refus de connexion (identifiants, trop d'essais, trop de connexions) MintMail attend 2, 5, 15, 30 puis 60 min (30 s à 10 min si « trop de connexions »), pour toutes les connexions d'une boîte (relève, actions, IDLE) ; un mot de passe corrigé lève le frein aussitôt.

## 1.50.0
- Priorités des messages : haute ❗ / normale / basse ⬇. Bouton « Priorité » (drapeau) dans le rédacteur → en-têtes X-Priority / Importance / Priority à l'envoi ; l'importance posée par l'expéditeur est lue à la réception.
- Clic droit → Priorité (et palette Ctrl+K) pour fixer la vôtre : elle prime sur celle de l'expéditeur, se retrouve même si le message change de dossier, est partagée en direct avec vos autres machines (jamais envoyée au serveur) ; marque dans la liste, ligne « Priorité » dans les informations, tri « Par priorité » (votre niveau, puis l'IA, puis la date).
- Rédacteur plus lisible : B / I / U / S, « • ≡ », « 1. ≡ », ❝ à la place d'icônes abstraites ; boutons du bas avec leur nom (Joindre, Signer, Chiffrer, Accusé, Priorité, Supprimer).

## 1.49.0
- Échéances des tâches (et de « Attribuer à… ») lues aussi en anglais, néerlandais, allemand et espagnol : demain / tomorrow / morgen / mañana, dans 3 jours / in 3 days / over 3 dagen / in 3 Tagen / en 3 días, vendredi / friday / vrijdag / Freitag / viernes, « 15 november », « November 15th », « 15 de noviembre », fin de mois / semaine, semaine prochaine…

## 1.48.4
- Crédits : SAEC HOLDING LTD, 20 Wenlock Road, London N1 7GU (Royaume-Uni) dans l'aide, le fichier LICENSE et le README.

## 1.48.3
- Fenêtre des paramètres plus grande (jusqu'à 1280 × 880, sans dépasser l'écran) pour voir toutes les informations.
- Aide : crédits complets de SAEC HOLDING (éditeur, contact, licence MIT, composants libres, marques, assistance) ; copyright du fichier LICENSE et du README mis à jour.

## 1.48.2
- Tests : plus de plantage (segfault) à la fermeture de Qt une fois tous les tests réussis ; les widgets de test sont détruits proprement.

## 1.48.1
- Bulle de réponse : la zone de saisie grandit enfin avec le texte (hauteur calculée en lignes).

## 1.48.0
- Bulle de réponse sous le message (comme Spark) : saisie sur plusieurs lignes qui grandit (Ctrl+Entrée pour envoyer), « Répondre à tous » quand il y a d'autres destinataires, « Agrandir » vers la fenêtre de rédaction complète avec le texte déjà saisi.
- Flèches ↑/↓ : elles déplacent seulement la surbrillance, Entrée ouvre le message (réglable : Gestes & disposition).
- Attribuer à… / Partager… (menu ⋯, clic droit, palette) : transfert préparé avec mot d'introduction, tâche « Attribué à … » avec échéance, relance si pas de réponse sous 3 jours.
- Actions en direct entre vos machines : lu / non lu, favori, épingle, déplacement et suppression sont annoncés aussitôt aux autres postes du réseau local (canal chiffré de la synchro), sans attendre le serveur. Aucun écho, le serveur reste la référence.

## 1.47.0
- Notifications dosées (Paramètres → Notifications) : alerte pour tous les messages, pour les personnes seulement (ni newsletters ni notifications), pour les contacts et VIP seulement, ou aucune ; réglage par boîte mail ; silence horaire (passe minuit) ; compteur de non lus dans le titre de la fenêtre et l'icône de notification. Le son suit les mêmes règles.
- Maintenance (Paramètres → Maintenance, et « mintmail --backup » / « --restore ») : sauvegarde .zip des réglages et du cache (mots de passe exclus), restauration avec copie de sécurité de l'état actuel, contrôle de la base, rapport de diagnostic enregistrable.
- Mode sans échec (« mintmail --safe-mode », automatique après 3 démarrages ratés) : démarre sans synchronisation entre machines, alertes, sons ni absence, sans rien modifier dans les réglages ; une base ou un fichier de réglages illisible est mis de côté, jamais supprimé.
- Règles et absence sur le serveur (Sieve / ManageSieve) : bouton « Envoyer au serveur » dans Filtres & blocage et dans Absence (serveurs avec Sieve seulement ; Gmail, Microsoft, iCloud et Yahoo n'en ont pas). Import des filtres simples de Thunderbird.
- Recherche avancée : after:AAAA-MM-JJ, before:AAAA-MM-JJ, is:read, is:pinned (en local et côté serveur).
- Accessibilité : noms et descriptions pour les lecteurs d'écran sur les zones principales et les boutons à icône.
- Tests : widgets Qt isolés (clic simple, clic droit, glissé, annulation, colonne d'informations) et tâche CI avec PySide6 hors écran.

## 1.46.2
- Liste des messages : le message ne s'ouvre plus dès que le bouton est enfoncé mais au relâchement d'un clic simple. Le clic droit affiche enfin le menu de l'application sans ouvrir le message, et le glissé (souris) fonctionne sans que le message s'ouvre avant. Les flèches du clavier ouvrent toujours le message.

## 1.46.1
- Colonne « Informations » : tout le texte passe à la ligne (lignes de la conversation, boutons des alertes, invitations, suggestions) et ne dépasse plus du cadre.

## 1.46.0
- Lecteur : colonne « Informations » à droite du message (bouton ⓘ pour l'afficher ou la masquer). Elle réunit la boîte, le dossier, la date, la catégorie, les pièces jointes, la conversation, les alertes (message suspect, accusé de lecture, traduction), les images distantes, le résumé / la traduction IA. Elle défile : une longue traduction ou un petit écran ne cachent plus le message. Sur écran étroit, elle passe au-dessus du message avec une hauteur limitée.

## 1.45.3
- Glissés instantanés : la ligne disparaît à l'instant (le serveur suit en fond) ; sur pavé tactile, l'action est décidée dès que les doigts sont levés (plus d'attente).
- Temps réel entre machines : les actions rapprochées (ex. 21 suppressions) partent ensemble au serveur en une seule commande, un message déplacé ici mais pas encore côté serveur n'est plus ramené par un relevé, et une veille légère (toutes les 6 s, boîte de réception et envoyés de chaque boîte, en plus d'IDLE) détecte tout changement fait ailleurs (suppression, déplacement, lecture, arrivée). IDLE ne perd plus les rafales de changements.

## 1.45.2
- Alertes : elles sont désormais émises par MintMail lui-même (icône dans la barre de menus / zone de notification) ; un clic sur l'alerte ramène MintMail au premier plan au lieu d'ouvrir l'éditeur de scripts. Menu de l'icône : Ouvrir MintMail / Quitter.
- Sons : un son à la réception d'un message (même fenêtre au premier plan) et un autre à l'envoi, réglables dans Paramètres → Apparence → Comportement.

## 1.45.1
- Relevé du courrier plus fiable avec plusieurs boîtes : les boîtes sont relevées en parallèle (une boîte lente ou en panne ne bloque plus les autres), chaque boîte s'affiche dès qu'elle a du nouveau sans attendre la fin du relevé, les chiffres des dossiers sont relevés après coup, et les erreurs indiquent la boîte en cause.

## 1.45.0
- Absence du bureau / vacances (Paramètres → Messagerie → Absence) : type, période (dates ou nombre de jours), une ou plusieurs boîtes mail, message modifiable ({debut} {fin} {retour} {jours}). Chaque réponse part de la boîte qui a reçu le message avec SA signature (ou celle de l'alias), une seule fois par expéditeur, jamais aux newsletters, notifications, listes, robots ni bloqués ; option « seulement mes contacts ». MintMail doit rester ouvert pour répondre.
- Import depuis un autre logiciel (Paramètres → Comptes) : boîtes de Thunderbird et Evolution lues sur l'ordinateur (nom, signature, alias), ou adresses collées pour Outlook, Spark, Apple Mail, Gmail… (serveurs retrouvés). Les mots de passe ne sont jamais importés. Les contacts s'importent aussi depuis un CSV (Outlook, Google, Spark, Apple) ou une vCard.

## 1.44.3
- Réglages de l'IA : l'interrupteur « Résumé En bref » (devenu sans objet) est retiré, ainsi que sa mention dans l'aide.

## 1.44.2
- Le bandeau « En bref » est supprimé (sa fermeture ouvrait un message des épinglés) ; les lignes Épinglés / Notifications / Newsletters / Invitations suffisent.

## 1.44.1
- Glissés plus posés : le geste n'est pris en compte qu'une fois les doigts (ou le bouton) relâchés ; en revenant vers l'origine, ou avec Échap, l'opération est annulée. Seuils plus larges et inertie du pavé tactile ignorée.

## 1.44.0
- Lecture au clic, comme Spark : la liste prend toute la largeur (plus de 3e colonne) et le message s'ouvre au clic, avec la barre d'actions (archiver, supprimer, déplacer, ⋯…) en haut du message et une flèche ← (ou Échap) pour revenir. C'est la disposition par défaut ; à la première ouverture de cette version, elle remplace l'ancienne disposition (Paramètres → Gestes & disposition pour revenir aux colonnes).
- La liste ne se vide plus en pleine lecture quand elle est rechargée par une synchronisation.

## 1.43.1
- Lecteur vide : fond sombre (au lieu d'un grand carré blanc) quand aucun message n'est ouvert.
- Rangées de groupes placées juste au-dessus des messages, sous la carte « En bref » ; titres de période en casse normale, comme dans Spark.

## 1.43.0
- Menu « Plus d'actions » (⋯) façon Spark : Répondre, Envoyer à nouveau, Bloquer, Déplacer, Marquer comme spam, Imprimer, Copier en Markdown, Envoyer vers (intégrations), Toutes les actions.
- Tri de la boîte de réception « Par date / Par priorité » (priorité décidée par l'IA).
- Pastille « N e-mails sont mis de côté » sous la liste : ouvre les messages reportés.

## 1.42.3
- Boîte unifiée comme dans Spark : les rangées de groupes (Épinglés, Notifications, Newsletters, Invitations…) s'insèrent dans la liste sous le titre « Aujourd'hui », avec icône, nombre de messages, point bleu s'il y a des non lus, et seulement les expéditeurs (avatar + nom) ; un clic ouvre le groupe, avec une flèche de retour. Les groupes sont eux aussi découpés par période.
- Période « La semaine dernière ».

## 1.42.2
- Barre latérale façon Spark : sous « Boîte de réception » et « Envoyés », une ligne par boîte mail (avatar, adresse, non lus), repliable par son chevron ; un clic n'affiche que cette boîte.
- Nouveau style « Ardoise » (Paramètres → Apparence → Style visuel), sobre comme Spark : gris ardoise, bleu franc, panneaux à plat, lignes de messages sans bulles, sélection pleine, avatars cerclés. Choisir un style applique aussi sa couleur d'accent (modifiable ensuite) ; nouvel accent « Bleu ».
- Liste large (disposition « liste seule » ou fenêtre très large) : un message par ligne — avatar, expéditeur, objet suivi de l'extrait, date à droite —, avec les titres de période de la 1.42.0.

## 1.42.1
- Tous les dossiers de toutes les boîtes (Archive, Spam, Corbeille, vos dossiers) sont lus en fond dès le démarrage : messages récents et tous les non lus, pastilles à jour sans ouvrir chaque dossier ; ensuite relevé toutes les ~20 s.

## 1.42.0
- Boîte unifiée façon Spark : en haut, une rangée par groupe (Épinglés, Notifications, Newsletters, Invitations…) avec son nombre de non lus et seulement les noms des expéditeurs ; un clic ouvre le groupe. Les épinglés sont désormais un groupe comme les autres (réglable dans Paramètres → Groupes).
- La liste est découpée par période : Aujourd'hui, Hier, Semaine dernière, puis chaque mois de l'année, puis chaque année.

## 1.41.2
- Boîte unifiée : un clic sur « Boîte de réception » (ou toute autre vue) revient toujours à toutes les adresses, même après avoir cliqué une boîte ; le titre indique la boîte affichée quand une seule l'est.
- macOS Apple Silicon : construction sur macos-15 ; relance possible pour une Release existante.

## 1.41.1
- Aide intégrée (F1, FR/EN) et docs : intégrations, raccourcis personnalisables, traduction des messages, relevé des dossiers.

## 1.41.0
- Synchronisation des dossiers en temps réel : un tri fait dans Archive ou un autre dossier sur un poste apparaît sur les autres en une vingtaine de secondes (relevé léger de l'état de chaque dossier, relecture de ceux qui ont changé).
- Un clic sur une boîte mail dans la barre latérale la déplie ET affiche sa boîte de réception ; ses dossiers n'affichent plus que ses propres messages.
- Intégrations façon Spark : Microsoft Teams et Slack (webhook), notes Markdown (dossier), Obsidian, Bear (Mac), Todoist, Notion ; clic droit sur un message ou palette Ctrl+K ; clés gardées dans le trousseau. Paramètres → Intégrations.
- Raccourcis clavier configurables : liste complète dans Paramètres → Raccourcis (conflits refusés, désactivation, retour aux valeurs d'origine).
- Traduction par l'IA : bandeau « Traduire en … » pour un message reçu dans une autre langue, et « Traduire mon texte » dans la rédaction vers la langue de l'expéditeur.

## 1.40.0
- Accusés de lecture (RFC 8098) : bouton œil dans la rédaction (ou demande d'office dans Paramètres → Apparence), œil 👁 sur le message dans « Envoyés » dès que le destinataire a lu (infobulle : qui, quand), notification facultative ; quand on vous demande un accusé : demander / ne jamais envoyer / toujours envoyer. Aucune image espion.
- Impression : Ctrl+P, clic droit ou palette (Imprimer, Enregistrer en PDF) ; en-têtes, pièces jointes, corps assaini sans images distantes.

## 1.39.0
- Groupes de la boîte de réception, comme dans Spark : Épinglés, Attribués à moi (seul destinataire d'une vraie personne, ou tâche / relance posée), Invitations reçues, Réponses aux invitations, Notifications et Newsletters. Une pastille par groupe au-dessus de la liste avec ses non lus ; « Principal » montre le reste, « Tout » montre tout.
- Paramètres → Groupes : pour chaque groupe, « Grouper » ou « Afficher tout dans la boîte principale », un interrupteur général, et des réglages propres à chaque boîte mail (synchronisés entre postes).

## 1.38.3
- Messages suspects : à l'ouverture d'un message de la boîte de réception qui ressemble à de l'hameçonnage (nom affiché cachant une autre adresse, marque imitée, texte de lien différent de sa vraie destination, lien raccourci, texte d'arnaque, analyse IA suspecte), un bandeau propose de le mettre en spam ; « Je lui fais confiance » l'écarte. Les expéditeurs de vos contacts ne sont jamais questionnés.
- Réception plus réactive : à chaque annonce IDLE, le compte concerné relève aussitôt sa boîte de réception ; le survol du bouton de relevé indique l'état de la réception instantanée de chaque compte.
- Lecteur : l'en-tête affiche les destinataires (À, Copie) et, si l'adresse du compte n'y figure pas (alias, liste, copie cachée), la boîte qui a reçu le message (« Reçu sur »).

## 1.38.1
- Correctif : le contrôle des traductions bloquait la publication à cause du libellé « IA » de la rédaction ; la rédaction réutilise désormais le libellé existant « ✨ IA ».

## 1.38.0
- Rédaction refaite : carte d'en-tête (De, À avec liens Cc/Cci, Objet), barre de mise en forme à icônes vectorielles, éditeur en carte, pièces jointes en pastilles, barre d'envoi en bas (Ctrl+Entrée).
- Réception instantanée : connexion IMAP IDLE par compte, relevé dès que le serveur annonce un message (réglage push=false pour couper).
- Bouton de relevé manuel à côté de la recherche, raccourci Ctrl+R.

## 1.37.0
- OpenPGP (PGP/MIME via gpg) : boutons Signer / Chiffrer à la rédaction ; signatures vérifiées et messages chiffrés déchiffrés à la réception, état affiché dans le lecteur.
- Recherche : index plein texte SQLite (FTS5) pour les termes de 3 lettres et plus, repli automatique sinon.
- Windows (expérimental, non essayé) : script de construction, installateur Inno Setup et workflow GitHub.

## 1.36.4
- Mises à jour : retour arrière automatique si la nouvelle version ne s'importe pas après installation (anciens fichiers remis en place).
- macOS : signature Apple Developer ID et notarisation facultatives (si les secrets GitHub existent), signature ad hoc sinon.

## 1.36.3
- Réglages : les 5 dernières pages (identités, modèles, contacts, agenda, synchronisation) sont découpées en cartes titrées distinctes.
- Synchro : les relances programmées sont synchronisées entre postes (y compris leur retrait une fois échues).

## 1.36.2
- Synchro : les contacts présents seulement dans la base locale et les contacts collectés (avec nom) sont maintenant envoyés à l'autre poste (contacts manquants sur Mac).
- Synchro : l'intervalle d'actualisation (1-120 min) et le délai d'annulation (0-30 s) n'étaient plus acceptés par le poste récepteur pour certaines valeurs.
- Synchro des règles (dont « déplacer vers un dossier ») couverte par un test deux postes ; échange stable dans les deux sens.

## 1.36.1
- Images de signature : le signal de fin de téléchargement passe par une méthode d'un objet Qt du fil de l'interface (la rédaction et l'aperçu ne sont jamais touchés depuis le fil de téléchargement) ; nouveau « tools/diagnose-tests.sh » : lance tous les tests et écrit les échecs détaillés dans ~/mintmail-diagnostic.txt

## 1.36.0
- Réglages refaits : colonne de navigation à gauche (Messagerie / Boîte de réception / Application) et une page par section, faite de cartes titrées et bien séparées (comptes : vos comptes, identité et connexion, serveurs, actions ; apparence : thème, langue, comportement ; IA, filtres, mises à jour, gestes, signatures avec carte d'aperçu séparée…) ; les pages défilent si la fenêtre est petite

## 1.35.13
- Signatures : les images distantes (logo hébergé sur votre site…) fonctionnent : téléchargées en arrière-plan (adresses publiques seulement, 2 Mo maximum, contenu vérifié), gardées dans un cache local privé, affichées dans l'aperçu et dans la rédaction, jointes en ligne à l'envoi ; la signature enregistrée garde l'adresse d'origine et une image introuvable ne bloque jamais l'envoi

## 1.35.12
- Nouvelle commande « mintmail --test-login » : essaie la connexion IMAP de chaque compte (trois variantes) et affiche la réponse exacte du serveur, avec un test d'écriture du trousseau sur Mac ; n'affiche jamais un mot de passe

## 1.35.11
- Mac : mots de passe de l'ancienne rubrique du trousseau récupérés une fois par compte (après la 1.35.6 tous semblaient absents, d'où l'échec IMAP) ; VERSION, langues et icônes toujours embarqués dans l'application (elle se déclarait en 1.0.0) ; diagnostic : liste de modules mise à jour

## 1.35.10
- Mac : connexion IMAP/SMTP refusée (« invalid credentials ») car le mot de passe n'était lu qu'une fois ; un trousseau lent figeait un mot de passe vide envoyé au serveur. Il est relu à chaque connexion, un mot de passe vide n'est jamais envoyé (message clair, nouvel essai automatique)

## 1.35.9
- Mac : mots de passe écrits dans le trousseau en octets exacts (plus de souci avec les caractères spéciaux ou accentués), relus et vérifiés ; « mintmail --diagnose » indique par compte où se trouve le mot de passe et sa longueur (jamais son contenu)

## 1.35.8
- Mac : mise à jour intégrée comme sous Linux (télécharge le .dmg de la bonne architecture, vérifie la somme SHA-256, l'ouvre) ; CI GitHub arm64 + Intel avec journal conservé ; numéro de version de l'app ; certificats TLS (certifi)

## 1.35.7
- Documentation en anglais (README, SECURITY, CHANGELOG, docs) ; README.fr.md et SECURITY.fr.md conservés ; docs/ARCHITECTURE.md remplace les notes de portage GTK ; l'aide dit que la recherche de mise à jour a lieu à chaque lancement puis chaque heure

## 1.35.6
- Mac : le trousseau passe par l'outil Apple security (plus de fenêtre sans TouchID en boucle) ; saisir à nouveau les mots de passe des comptes

## 1.35.5
- Mac : le trousseau ne redemande plus le mot de passe en boucle (attente de la réponse au lieu d'abandonner après 4 s)

## 1.35.4
- Application Mac : PyInstaller trouve maintenant le code de MintMail, n'embarque que les modules Qt utilisés et ne s'arrête plus sur la signature ad hoc

## 1.35.3
- Mac : la mise à jour automatique n'existe pas ; MintMail explique de télécharger le nouveau .dmg au lieu d'afficher « clé de vérification absente »

## 1.35.2
- Correctif de publication : tests test_pins et test_help_view adaptés au retrait de GTK
- Mac : polices de repli (Helvetica Neue, Menlo) ; diagnostic MINTMAIL_QT_TRACE=1

## 1.35.0
- MintMail n'a plus qu'une interface : Qt. L'ancienne interface GTK est retirée ; le paquet ne dépend plus de GTK ni de WebKit
- Fonctions portées dans Qt : dossiers (nouveau, sous-dossier, renommer, supprimer), recherche aussi sur le serveur, envoi des épingles, journal d'erreurs, plein écran F11, copier l'adresse, choix de la langue, Aujourd'hui au lancement, mise en forme complète de la rédaction
- Essai sur Mac : packaging/mac-essai.command

## 1.34.2
- Interface Qt : la liste affiche enfin les données de l'IA — pastille Important / Suspect et résumé de l'IA à la place de l'extrait

## 1.34.1
- Correctif de publication : le contrôle des textes traduits refusait la 1.34.0 (texte de syncdata.py non déclaré) ; la 1.34.1 la remplace
- Interface Qt : zoom du lecteur — plus d'avertissements « Point size <= 0 »

## 1.34.0
- Interface Qt : tout ce qui n'existait que dans l'ancienne interface est porté — Aujourd'hui (touche T), Google Agenda / CalDAV, invitations .ics, créneaux, tâches et relances, pièces jointes et désabonnement, synchronisation entre postes, barre latérale réduite, zoom, indicateur hors ligne, notifications, catégories, fil dans le lecteur
- Interface Qt : l'IA partout — tri automatique avec pastilles Important / Suspect et résumé dans la liste, « En bref », brouillons préparés, recherche en langage naturel (« ? … »), clic droit IA complet, ✨ IA dans la rédaction (Ctrl+J)

## 1.33.3
- Images distantes persistantes : « cette fois » / « toujours pour cette adresse » / « toujours pour le domaine » ; liste modifiable dans Réglages → Filtres et synchronisée entre postes
- Signatures : les logos SVG s'affichent (rédaction, aperçu) ; à l'envoi, signature d'origine conservée et logo envoyé en PNG joint en ligne (lisible par Gmail/Outlook)
- Réglages : sélection des listes bien visible (couleur d'accent, survol)

## 1.33.2
- Correctif de la publication 1.33.1 : import local de « time » retiré d'entry.py (le test de masquage d'imports échouait)

## 1.33.1
- Correctif : MintMail 1.33.0 ne se lançait plus (UnboundLocalError : DATA_DIR) ; nouveau test contre ce type de masquage

## 1.33.0
- Interface Qt : réglages Signatures (aperçu en direct), Identités d'envoi (alias), Modèles de réponse et Contacts (carnet, recherche, import/export .vcf, « Écrire ») ; rédaction : menu « Modèles » et menu ✨ IA (rédiger depuis une idée, améliorer, corriger, raccourcir, développer, ton, traduire, suggérer un objet — sur la sélection ou sur le texte écrit) ; clic droit et palette « Ajouter aux contacts »
- Interface Qt : correctif — changer d'expéditeur dans la rédaction dupliquait la signature (Qt perd les attributs id du HTML) ; la signature et la citation sont maintenant repérées par des marqueurs invisibles, retirés à l'envoi
- macOS : packaging/build-macos.sh et workflow GitHub « Application macOS » construisent un .dmg (non signé par Apple) joint à chaque Release

## 1.32.2
- Interface Qt : plus jamais de plantage silencieux au lancement — les bibliothèques système exigées par Qt (ex. libxcb-cursor0) sont vérifiées avant d'ouvrir la fenêtre ; si elles manquent, MintMail tente de les installer (une fois par jour, mot de passe demandé par la fenêtre du système), sinon il affiche la commande exacte (sudo apt install …) et ouvre l'ancienne interface ; un démarrage Qt qui s'arrête brutalement est détecté au lancement suivant (ancienne interface + indication QT_DEBUG_PLUGINS=1) ; le .deb installe ces bibliothèques d'office ; mintmail --diagnose les contrôle

## 1.32.1
- Correctif interface Qt : la fenêtre principale ne s'ouvrait pas (« QTextBrowser » non importé dans qt/window.py, révélé par les tests chez vous avec le vrai PySide6) ; nouveau test qui détecte tout nom utilisé sans être défini ou importé, même sans PySide6

## 1.32.0
- Interface Qt installée automatiquement : le paquet .deb installe PySide6 dans son venv privé (/usr/lib/mintmail/venv) à l'installation et à chaque mise à jour s'il manque, sans jamais bloquer l'installation en cas d'échec (réseau) ; sans paquet (sources), MintMail installe PySide6 en arrière-plan dans ~/.local/share/mintmail/qt-venv au premier démarrage (une tentative par jour, notification) en gardant l'ancienne interface en attendant, puis s'y relance tout seul ; commande « mintmail --install-qt » pour le faire à la main
- Interface Qt : conversations comme dans la version GTK — un message par fil dans la liste avec le nombre de messages, gras tant qu'un message du fil est non lu, ouvrir un fil marque tous ses messages lus, archiver / supprimer / spam / favori / reporter / geste de balayage valent pour tout le fil ; réglage « Regrouper en conversations » actif

## 1.31.0
- MintMail ouvre désormais l'interface Qt par défaut dès que PySide6 est disponible (système, ou venv ~/mintmail-qt-venv / MINTMAIL_QT_PYTHON où le programme se relance tout seul) ; l'ancienne interface GTK reste en secours : « mintmail --gtk » ou MINTMAIL_UI=gtk, et sert automatiquement si PySide6 est absent ; paquet : PySide6 recommandé ; docs/PARITE.md liste ce qui reste à porter avant de retirer GTK (conversations, Aujourd'hui / agenda, contacts, signatures, modèles, pièces jointes, synchronisation entre postes…)

## 1.30.1
- Mises à jour : « clé de vérification absente » corrigée à la source — le paquet .deb ne supprime plus jamais la clé publique de mises à jour lors d'une installation (elle est mise à l'abri puis remise si le nouveau paquet n'en contient pas) ; MintMail lancé depuis les sources (dépôt cloné, venv) se met à jour avec git (fetch + pull --ff-only) puis propose de relancer, au lieu de s'arrêter sur l'absence de clé
- Interface Qt : icône du programme sur toutes les fenêtres et dans la barre des tâches (X11 et Wayland), logo dans la barre latérale

## 1.30.0
- Interface Qt (expérimentale, mintmail --qt) : recherches enregistrées comme dans la version GTK — « Enregistrer la recherche actuelle » (palette Ctrl+K), section « Recherches » dans la barre latérale (les recherches de la version GTK y apparaissent aussi, elles sont synchronisées), ouverture en un clic, suppression par clic droit ou par la palette

## 1.29.1
- Correctif des tests de relecture des traductions : les catalogues de langue (en, nl, de, es et leurs fichiers d'état) ne se terminent plus par un saut de ligne superflu ; l'export / import à vide de l'outil de relecture ne les modifie plus (le test test_review_tools bloquait la publication depuis la 1.25.0)
- Interface Qt : refonte graphique (cartes arrondies, messages en bulles) et mode sélection multiple (X, cases, barre « n sélectionnés », Ctrl+A, tout marquer comme lu)

## 1.27.0
- Interface Qt (expérimentale, mintmail --qt) : clic droit sur un message comme dans la version GTK — répondre, transférer, archiver, supprimer, lu / non lu, favori, épingle, spam, bloquer ou débloquer l'expéditeur, voir tous ses messages, résumer / traduire / répondre avec l'IA, reporter, déplacer vers un dossier ; il agit sur la sélection
- Interface Qt : palette de commandes (Ctrl+K) — actions sur le message courant, aller à un dossier ou à une vue, déplacer vers un dossier, dispositions, réglages, aide, mises à jour ; un texte sans commande correspondante est confié à l'assistant IA

## 1.26.0
- Interface Qt (expérimentale, mintmail --qt) : dossiers repliables comme dans la version GTK — chevrons pour plier / déplier chaque dossier (état mémorisé), une section par compte quand il y en a plusieurs, compteur de non lus par dossier ; les sous-dossiers ne sont plus tous dépliés
- Interface Qt : gestes de balayage sur la liste des messages (souris ou deux doigts sur le pavé tactile) avec fond coloré et libellé de l'action, glissement court ou long, mêmes actions et seuils que la version GTK ; disposition colonnes / lecture en bas / liste seule (touche « \ », Échap pour revenir à la liste) ; onglet « Gestes & disposition » des réglages (actions, inversion au pavé tactile, conversations)

## 1.25.0
- Interface Qt (expérimentale, mintmail --qt) : carte IA du lecteur comme dans la version GTK — résumé, points clés, tâches, alerte d'hameçonnage, suggestion « Ce n'est pas du spam » (avec rangement), traduction, question sur le message, bouton « ✨ Répondre » qui rédige une réponse à relire ; barre « Réponse rapide » avec réponses toutes faites, envoi immédiat avec la signature du bon compte ou alias, et développement du texte par l'IA
- Interface Qt : connexion IMAP « bad login » corrigée à la source — l'interface Qt tournait dans un venv sans le module « keyring », donc sans accès au mot de passe enregistré dans le trousseau ; MintMail le signale désormais clairement (message dans la barre d'état et dans le terminal, avec la commande d'installation) au lieu de tenter une connexion sans mot de passe, et lit le trousseau en fond dès l'ouverture ; le test des traductions couvre maintenant aussi le paquet Qt
- Interface Qt (expérimentale, mintmail --qt) : aide intégrée (F1 ou bouton « ? ») avec accueil, sections, recherche et astuce du jour, même contenu que la version GTK ; mises à jour comme dans la version GTK — bandeau « MintMail X est disponible » (installer, notes, plus tard), pastille dans la barre latérale, recherche 8 s après chaque démarrage puis toutes les heures, installation avec vérification de la signature, relance de MintMail, onglet « Mises à jour » des réglages

## 1.23.0
- Interface Qt (expérimentale, mintmail --qt) : assistant IA comme dans la version GTK — panneau Ctrl+J avec suggestions, plans d'actions à valider un par un ou d'un coup (archiver, supprimer, spam, ranger, créer un dossier ou une règle, bloquer un expéditeur, reporter, rédiger, résumer la boîte, rechercher), classement des messages par l'IA avec création des dossiers seulement après votre accord ; onglet « IA » des réglages (fournisseur NVIDIA / Ollama / autre, clé dans le trousseau, modèle, test de connexion, confidentialité, langue, ton)

## 1.22.0
- Interface Qt (expérimentale, mintmail --qt) : filtres et blocage comme dans la version GTK — expéditeurs bloqués ou envoyés en spam (adresse ou domaine entier), bouton « Bloquer », « Ce n'est pas du spam » pour tout l'expéditeur, règles automatiques (archiver, supprimer, spam, lu, favori, épingle, ranger dans un dossier) appliquées aux seuls nouveaux messages après chaque synchronisation, onglet « Filtres & blocage » des paramètres avec « Appliquer maintenant »

## 1.21.0
- Interface Qt (expérimentale, mintmail --qt) : refonte graphique aux couleurs de MintMail (styles Aurora, Papier et Terminal, clair ou sombre, couleur d'accent, densité de liste) avec pastilles d'initiales, barre latérale à compteurs et lecteur à en-tête ; fenêtre Paramètres (Ctrl+,) pour ajouter, tester, modifier et supprimer des comptes (mot de passe ou connexion Google / Microsoft) et régler l'apparence ; bannière du mode démonstration ; test de synchronisation rendu indépendant de l'ordre de démarrage des deux machines (échec aléatoire à la publication)

## 1.20.1
- Correctif de démarrage : MintMail ne plante plus (« _nav_initial ») quand la dernière vue ouverte est Envoyés, Archives ou un dossier ; la barre latérale la retrouve toute seule

## 1.20.0
- Interface Qt (expérimentale, mintmail --qt) : rédaction complète (nouveau message, répondre, répondre à tous, transférer, brouillons, alias et signatures, pièces jointes, Cc/Cci, envoi différé, annulation de l'envoi) avec boîte d'envoi qui renvoie hors ligne, reporter au lendemain, raccourcis C R A F H J K et /

## 1.19.0
- Interface Qt (expérimentale, mintmail --qt) : dossiers de rangement dans la barre latérale, archiver, supprimer, spam et « ce n'est pas du spam », favori, épingle, non lu, déplacer vers un dossier (raccourcis E, Suppr, !, S, P, U, V), vue « Non lus » qui garde le message ouvert jusqu'à ce qu'on passe à un autre ; actions enregistrées d'abord et rejouées hors ligne

## 1.18.0
- Interface Qt (expérimentale) : « mintmail --qt » ouvre une fenêtre PySide6 avec dossiers, liste des messages et lecteur (HTML assaini, JavaScript coupé, liens filtrés), synchronisation en arrière-plan et message marqué lu sur le serveur ; l'interface habituelle ne change pas, et la CI teste aussi la fenêtre Qt sur Linux, Windows et macOS

## 1.17.0
- Préparation du portage Windows et macOS (interface Qt) : le moteur (courrier, synchro, IA, règles) est isolé de l'interface Linux et vérifié par des tests, les dossiers et notifications passent par une couche système, et une intégration continue teste le moteur sur Linux, Windows et macOS ; rien ne change à l'usage sous Linux

## 1.16.1
- Vue « Non lus » : le message que vous ouvrez y reste affiché (liste et lecteur) tant que vous ne passez pas à un autre ; il n'en sort qu'à ce moment-là, ou si vous agissez dessus (archiver, supprimer…), au lieu de disparaître dès son ouverture

## 1.16.0
- Vue « Non lus » : elle réunit maintenant les messages non lus de la boîte de réception ET de tous vos dossiers de rangement et archives (règles, IA, rangement manuel), sauf Spam, Corbeille, Envoyés et Brouillons ; le badge compte tout. MintMail relit ces dossiers en arrière-plan (environ chaque minute) sans télécharger ce qui est déjà lu, et notifie les non lus récents qui y arrivent
- Sécurité du déplacement côté serveur : une copie ou un déplacement refusé par le serveur est maintenant une erreur franche et ne supprime plus jamais le message d'origine (avant, le refus n'était pas lu) ; l'effacement ne touche que les messages visés (UID EXPUNGE) et plus tout le dossier
- Un dossier où l'on vient de ranger des messages (ex. LTD) est resynchronisé sans attendre : la demande faite pendant une autre synchronisation est conservée et rejouée

## 1.15.1
- Correction : « ranger tous les messages de X dans le dossier Y » créait le dossier mais ne déplaçait rien quand « créer le dossier » et « déplacer » étaient validés d'un coup (double création refusée par le serveur, déplacement abandonné sans message) ; la création est désormais unique, tolère « existe déjà », et le dossier sert immédiatement
- Réplication entre postes : la liste des dossiers est relue toutes les minutes environ (elle ne l'était qu'au démarrage) et aussitôt après un changement signalé par le serveur ; la boîte de réception est resynchronisée chaque minute (épingles, lu, favoris posés sur un autre poste)
- Temps réel : l'écoute IDLE réagit maintenant aussi aux changements de drapeaux faits depuis un autre poste (épingle, lu, favori), pas seulement aux arrivées et départs de messages

## 1.15.0
- Nouveau « Ce n'est pas du spam » (dossier Spam) : bouton « ✔ Pas du spam » dans le lecteur, menus ⋯ / clic droit / Spam ▾ / palette Ctrl+K — le message ET tous ceux du même expéditeur (variante : tout le domaine) retournent en boîte de réception, avec Annuler
- Propagation au serveur : marqueur $Junk retiré et $NotJunk posé, puis sortie du dossier Spam (sur Gmail, le message perd l'étiquette Spam) ; conservé hors ligne et envoyé au retour du réseau ; l'expéditeur sort de la liste « envoyés en spam »
- L'IA le suggère : dans le dossier Spam, un message jugé légitime reçoit « Ce n'est pas du spam » et « Pas du spam, ranger dans … » (carte de résumé et clic droit) ; l'assistant comprend « ce n'est pas du spam » ; aide FR/EN et traductions nl/de/es

## 1.14.2
- Page Paramètres → Mises à jour : bouton « Relancer maintenant » après l'installation (comme sur le bandeau) ; l'état affiche « installé » tant que l'ancienne version tourne encore
- Recherche de mise à jour toutes les heures (et à chaque démarrage) au lieu de toutes les 6 heures

## 1.14.1
- Épingles sur Gmail : étiquette « MintMail-Epingles » (visible dans Gmail, web et mobile) et vue par vos autres postes ; autres serveurs IMAP : mot-clé IMAP ; l'étiquette technique est masquée dans la liste de dossiers
- Nouvelle commande « mintmail --check-pins » : verdict réel du serveur pour chaque compte (connexion, nombre de messages épinglés, essai réversible sur le message le plus récent ; --no-test = lecture seule)

## 1.14.0
- Aide intégrée entièrement refondue : page d'accueil (démarrage en 4 étapes, astuce du jour, cartes vers chaque section), navigation avec icônes, sections illustrées avec accroche, touches de clavier, noms d'écrans en gras, encadrés d'astuces, commandes en blocs, raccourcis en tableau de touches
- Recherche dans l'aide : résultats en cartes, extrait surligné et bouton « Ouvrir la section »
- Style de l'aide adapté aux trois styles (Aurora, Papier, Terminal), en clair comme en sombre

## 1.13.3
- Épingles enregistrées SUR LA BOÎTE (mot-clé IMAP) : visibles sur vos autres postes ; vérification au premier essai et avertissement pour les serveurs qui refusent (Gmail, Outlook.com) ; anciennes épingles envoyées une fois ; commande « Envoyer mes épingles vers la boîte »
- Script de mise à jour du dépôt depuis un correctif (tools/mintmail-maj.sh) : ignore les fichiers non suivis, n'enregistre que ce que le correctif touche, choisit la version la plus haute ; la publication n'est plus bloquée par des fichiers à la racine du dépôt
- Recherche de mise à jour à CHAQUE démarrage (même si une vérification date de moins de 24 h) puis toutes les 6 heures : une version publiée entre-temps est annoncée tout de suite par le bandeau
- Diagnostic : mintmail --check-update indique si une mise à jour est mémorisée pour le bandeau ou repoussée

## 1.13.1
- Mise à jour déjà installée : le bandeau propose « Relancer maintenant » ; notification de bureau ; dernier résultat dans Paramètres → Mises à jour ; commande mintmail --check-update
- Option « Ouvrir la page Aujourd'hui au lancement » (Paramètres → Apparence)
- Clé de signature : sauvegarde contrôlée (tools/backup-signing-key.sh), rotation sans réinstallation (tools/rotate-signing-key.sh, release.sh --rotation), guide docs/KEY-RECOVERY.md
- Relecture des traductions par un locuteur : tools/review_translations.py (export / import CSV validé)

## 1.13.0
- Bandeau de mise à jour visible dès le lancement (installer maintenant, plus tard, notes de version, progression, relance) et pastille dans la barre latérale

## 1.12.2
- Essai de la mise à jour automatique depuis l'application

## 1.12.1
- Correctif des tests : ils n'utilisent plus jamais le trousseau, le dossier personnel ni les réglages réels (sur une machine avec trousseau, la batterie écrasait la clé d'API enregistrée) ; la variable MINTMAIL_NO_KEYRING=1 désactive l'accès au trousseau
- Test de synchronisation plus robuste (attend la fin de l'échange et affiche les valeurs reçues en cas d'échec)

## 1.12.0
- Nouvelles langues de l'interface : néerlandais, allemand et espagnol (traduction par IA, non relue par des locuteurs natifs : signalez les défauts) ; l'aide intégrée (F1) retombe sur l'anglais pour ces langues

## 1.11.0
- Mises à jour automatiques depuis GitHub (Paramètres → Mises à jour) : recherche une fois par jour (désactivable), annonce, installation en un clic ; chaque paquet doit porter une signature RSA vérifiée avec une clé publique intégrée au programme, retour en arrière refusé, mot de passe administrateur demandé (polkit)
- Dépôt versionné : numéro de version unique contrôlé, tools/bump-version.sh, tools/make-signing-key.sh, tools/release.sh (publie une Release signée), docs/UPDATES.md et docs/RELEASING.md
- Traduction : l'interface (≈ 1 000 textes), l'aide intégrée (F1) et la ligne de commande existent en français et en ANGLAIS ; choix dans Paramètres → Apparence → « Langue de l'interface » (Automatique = langue du système ; redémarrage nécessaire)
- Moteur de traduction à catalogues JSON (mintmail/locale/) : le français reste la langue source, sans aucun changement de comportement
- Outils : tools/i18n_wrap.py (enveloppe les nouveaux textes), tools/translate_catalog.py (pré-traduction d'autres langues par un service d'IA, avec validation automatique), tests de couverture exacte
- Détection du mode hors ligne indépendante de la langue des messages ; libellé de synchronisation compact sans découpage de texte traduit

## 1.10.2
- Audit de sécurité (voir SECURITY.md) : nettoyeur HTML à liste blanche + politique de sécurité de contenu (lecteur et rédaction), navigation et liens filtrés (http / https / mailto), WebKit durci, pièces jointes dangereuses bloquées ou confirmées
- Données au repos : dossiers 0700 et fichiers 0600 dès la création (courrier, pièces jointes, journal, réglages)
- Lanceur en mode isolé (-I) : plus de détournement par le dossier courant
- Synchronisation : connexions limitées au réseau local, délai total, ports et tables bornés, code de jumelage faible refusé, nouveau générateur de code
- Désabonnement : plus de requête vers le réseau interne, une seule adresse mailto valide ; noms de dossiers IMAP sans caractères de contrôle

## 1.10.1
- Licence MIT (logiciel libre) ; mention dans « À propos » et dans l'aide

## 1.10.0
- Page Aujourd'hui (T), tâches avec échéances en français (synchronisées), proposition de créneaux d'après Google Agenda, brouillons de réponse préparés (optionnels)

## 1.9.2
- Correctif : le clic droit visait toujours le premier message de la liste (coordonnées relatives à la carte) ; ligne retrouvée via le widget cliqué (liste, mode sélection, dossiers)

## 1.9.1
- Assistant guidé de création de l'identifiant OAuth (liens exacts), identifiants préinstallables (/etc/mintmail/oauth-clients.json), aide mise à jour

## 1.9.0
- Google Agenda : ajout sans doublon des invitations et rendez-vous IA, agenda des 14 jours, nouvel événement, alerte de conflit ; autorisation « calendar.events » ajoutée séparément à celle de Gmail
- Aide mise à jour (Google Agenda, expiration à 7 jours du jeton en mode Test)

## 1.8.1
- Aide intégrée complète et consultable (F1, recherche instantanée) ; mintmail --help ; AIDE.txt installé ; tests d'alignement aide / code

## 1.8.0
- Suppression de la barre d'actions au survol des messages
- Conversations, recherche sur le serveur, OAuth Google/Microsoft, IA locale (Ollama), apprentissage des rangements
- Pièces jointes (aperçu, tout enregistrer, glisser-déposer), mode hors ligne, contacts, invitations, CalDAV, identités d'envoi
- Envoi programmé fenêtre fermée (--send-due + minuterie systemd utilisateur), désabonnement en un clic

## 1.7.0
- IA : classement des emails avec validation, création de dossiers, actions « classer » et « créer un dossier » pour l'assistant, règles « ranger dans un dossier »
- Clic droit : section ✨ IA (ranger, classer, répondre selon l'intention, résumer, traduire, agenda, assistant)
- Résumé : barre d'options supprimée ; affichage du texte du résumé corrigé
- Icône de l'application (SVG + PNG), association fenêtre / lanceur (me.saec.mintmail, classe mintmail)
- Synchro : découverte réseau fiabilisée (toutes les interfaces, VPN, identifiants dupliqués, recherche active, diagnostic)

## 1.6.6
- --remove-local-install : liste d'abord (versions comprises), met de côté avec --yes au lieu de supprimer, ne touche jamais /usr/local ni /opt
- --diagnose : version de chaque lanceur du PATH, sans les exécuter

## 1.6.5
- Nettoyage de l'ancienne installation locale : commande à lancer avec le chemin complet (/usr/bin/mintmail --remove-local-install)

## 1.6.4
- Lanceur : /usr/bin/python3 explicite (Python de conda / pyenv / venv sans PyGObject)
- --diagnose (rapport sans secrets), --reset (mise de côté des données), démarrage protégé avec boîte de dialogue, message clair sans GTK

## 1.6.3
- Paquet .deb avec epoch (1:1.6.3) : remplace toute version précédemment installée, même de numéro plus élevé

## 1.6.2
- Barre d'actions des messages et barre du lecteur : boutons directs Spam ▾ / Bloquer ▾ (message, adresse ou domaine entier, débloquer) et menu ⋯ ; touche B

## 1.6.1
- Correctif : la barre d'actions au survol d'un message clignotait et n'était pas utilisable (masquage différé, boutons surveillés)
- Livraison sous forme de paquet .deb ; option --remove-local-install pour retirer l'ancienne installation locale

## 1.6.0
- Synchro entre machines entièrement automatique : comptes + mots de passe, signatures, IA (clé comprise), modèles de réponse rapide, règles, blocages, recherches, apparence ; ajouts, modifications et suppressions
- Canal chiffré + authentifié (code de jumelage ≥ 12 caractères), détection continue des modifications locales, échange toutes les 30 s et à chaque changement, voyant dans la barre latérale
- Correctif : un compte ajouté sur un poste n'arrivait jamais sur les autres (les comptes n'étaient volontairement pas échangés depuis la 1.3.0)

## 1.5.0
- Dossiers : arborescence IMAP complète par compte (hiérarchie, mUTF-7, non lus par dossier), navigation, anciens messages, déplacer vers un dossier (menu, touche V, palette, IA), création / renommage / suppression
- Design : trois styles (Aurora, Papier, Terminal) clair/sombre, pastilles de comptes, rail de priorité, barre d'outils flottante, filet aurore ; migration automatique vers Aurora sombre à la première ouverture

## 1.4.0
- IA omniprésente : assistant conversationnel à actions confirmées, carte d'analyse par message, tri et résumés dans la liste, bloc « En bref », rédaction assistée, recherche en langage naturel, agenda (.ics), traduction
- Performance : cache allégé (méta sans corps), mises à jour par colonnes en une transaction, liste incrémentale, pagination, connexions IMAP persistantes, lots progressifs, IMAP IDLE
- Un clic ouvre un message (sélection simple) ; multi-sélection à la demande
- Boutons réduire / agrandir / fermer garantis ; plein écran F11
- Design : cartes, actions au survol, thème IA, couleurs prédéfinies, bouton Assistant

## 1.3.0
- Correctif : plantage au démarrage (`httpx` absent) et NameError à l'initialisation de la fenêtre
- Correctif : page des paramètres inutilisable (NameError dans la page de synchro, set_border_width sur Gtk.Label)
- Paramètres : ouverture robuste (repli fenêtre séparée), journal d'erreurs, `--diagnose`, `--settings`
- IA NVIDIA : service réécrit (urllib), endpoint/modèle corrects, erreurs explicites, threads, clé dans le trousseau
- Synchro P2P : réécrite, désactivée par défaut, code de jumelage + HMAC, aucun identifiant échangé, validation des données
- Installeur : `--full-reset` corrigé ; trousseau non bloquant ; enregistrement de la config thread-safe

## 1.2.0
- Page des paramètres intégrée à la fenêtre, accessible via ⚙, Ctrl+, , menu, barre latérale et palette
- Refonte visuelle proche de Spark Mail (cartes, avatars, pastilles, boutons ronds, en-tête épuré)
- Bleu d'accent par défaut mis à jour ; CSS avec repli automatique si le thème GTK refuse les effets

## 1.1.0
- Volets redimensionnables (poignées larges, positions mémorisées), dispositions colonnes / lecture en bas / liste seule
- Interface responsive : barre latérale étendue / réduite / masquée, barres défilantes, mode une colonne
- Gestes de swipe configurables (souris, pavé tactile, tactile)
- Spam d'expéditeur / de domaine, blocage, liste de blocage, règles automatiques
- Recherches enregistrées, rappels sans réponse, modèles de réponse, zoom du lecteur
- Déplacements groupés IMAP (une seule connexion)
- Paramètres : validations, fenêtre unique, remise à zéro, vidage du cache, pages défilantes

## 1.0.0
- Première version
