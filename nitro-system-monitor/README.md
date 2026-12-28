# NITRO SYSTEM MONITOR

Application locale de diagnostic et de surveillance pour Windows 11, écrite en Python 3.12 avec PySide6 et PyQtGraph. Elle ne modifie pas le système et ne demande pas de droits administrateur pour démarrer.

## Fonctionnalités implémentées

- Tableau de bord sombre avec cartes CPU, GPU, RAM et stockage, courbes temps réel et températures lorsque les capteurs sont accessibles.
- Identification du CPU, des cartes graphiques, de la RAM, des volumes logiques et physiques, de la carte mère et des pilotes via `psutil`, WMI et GPUtil.
- Lecture des événements System et Application, comptage des erreurs/avertissements, classements des processus CPU et mémoire.
- Signaux heuristiques de pilotes à vérifier à partir d'événements critiques et d'états de pilotes ; ces signaux ne constituent pas une preuve de causalité.
- Mesures temps réel et mesure CPU blocking de 3 secondes exécutée dans un thread de travail, détection de saturation CPU/RAM/GPU et recommandations manuelles réversibles.
- Export HTML autonome et export JSON complet du dernier rapport.

## Architecture

```text
nitro-system-monitor/
├── pyproject.toml                 # métadonnées, dépendances et point d'entrée
├── requirements.txt               # dépendances d'exécution
├── requirements-dev.txt           # dépendances de test
├── scripts/
│   ├── install.ps1                # environnement Python 3.12 et installation
│   └── run.ps1                    # lancement depuis l'environnement virtuel
├── src/nitro_monitor/
│   ├── app.py                     # initialisation Qt et erreurs fatales
│   ├── models.py                  # dataclasses des instantanés
│   ├── system.py                  # utilitaires système et formatage
│   ├── services/
│   │   ├── hardware.py            # collecte matérielle et replis
│   │   ├── diagnostics.py         # événements, processus et heuristiques
│   │   ├── performance.py         # mesures, seuils et recommandations
│   │   └── reporting.py           # exports HTML/JSON
│   └── ui/
│       ├── main_window.py         # onglets, workers et actions
│       ├── dashboard.py           # cartes et courbes PyQtGraph
│       ├── hardware_view.py       # vue matériel
│       ├── diagnostics_view.py    # vue diagnostic
│       ├── performance_view.py    # vue performances
│       ├── widgets.py             # cartes et tableaux réutilisables
│       └── theme.py               # feuille de style sombre
└── tests/                         # tests unitaires des services et exports
```

Les collectes WMI longues sont exécutées dans `ReportWorker`, un `QThread`, pour ne pas bloquer l'interface. Le timer temps réel ne lance pas de nouvelle collecte pendant qu'un worker est actif.

## Prérequis

- Windows 11 pour les fonctions WMI, journaux Windows et GPU complets.
- Python 3.12 (le projet refuse les versions différentes via `requires-python`).
- Connexion Internet uniquement pour installer les dépendances.

Les droits administrateur ne sont pas requis pour lancer l'application. Certains numéros de série, pilotes ou journaux peuvent néanmoins être limités dans une session standard ; l'interface l'indique au lieu de simuler une valeur.

## Installation PowerShell

Ouvrir PowerShell dans le dossier du projet, puis :

```powershell
cd C:\chemin\vers\site-web\nitro-system-monitor
powershell -NoProfile -File .\scripts\install.ps1
```

Le script crée `.venv`, vérifie Python 3.12 et installe le projet avec les dépendances de développement :

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Commandes manuelles équivalentes :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Pour installer uniquement les dépendances d'exécution depuis `requirements.txt` :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Lancement

```powershell
powershell -NoProfile -File .\scripts\run.ps1
```

Ou directement :

```powershell
.\.venv\Scripts\python.exe -m nitro_monitor
```

Le point d'entrée installé `nitro-system-monitor` peut aussi être utilisé après activation de l'environnement.

## Tests automatisés

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Les tests couvrent les seuils de performance, les recommandations réversibles, le mapping WMI/GPUtil avec des doublures, la collecte `psutil`, les heuristiques de pilotes, les processus et la sérialisation/échappement des exports. Les tests de l'interface graphique ne sont pas exécutés dans un environnement sans affichage.

## Test manuel de chaque fonctionnalité sous Windows 11

| Fonctionnalité | Procédure de vérification |
|---|---|
| Tableau de bord | Lancer l'application, observer les quatre cartes et les courbes se mettre à jour chaque seconde. Vérifier que les valeurs changent avec la charge réelle. |
| Températures | Ouvrir Matériel et regarder le tableau Températures. Si aucun capteur n'est exposé, le message « non disponibles » doit apparaître ; aucune température inventée ne doit être affichée. |
| CPU et GPU | Ouvrir Matériel et comparer le nom, les cœurs/threads, la fréquence, le pilote et la mémoire avec le Gestionnaire des tâches. L'utilisation GPU peut être absente si GPUtil ne prend pas en charge la carte. |
| RAM et stockage | Comparer les capacités et pourcentages avec les propriétés système Windows et l'Explorateur de fichiers. |
| Carte mère et disques physiques | Ouvrir Matériel ; vérifier que les informations WMI sont affichées ou qu'un avertissement explique leur indisponibilité. |
| Pilotes installés | Ouvrir Matériel et parcourir le tableau des pilotes ; vérifier la présence des fournisseurs, versions, états et chemins lorsqu'ils sont fournis par WMI. |
| Erreurs Windows | Ouvrir Diagnostic Windows > Événements ; contrôler les compteurs et les lignes critiques/erreurs des 24 dernières heures. |
| Processus gourmands | Ouvrir Diagnostic Windows > Processus CPU et Processus mémoire ; vérifier les PID, pourcentages et quantités de RAM. |
| Pilotes à vérifier | Contrôler que chaque ligne indique un indice et que l'interface précise qu'il s'agit d'une heuristique à vérifier. |
| Performances | Observer les mesures en direct puis cliquer sur « Mesurer le CPU pendant 3 s » ; vérifier l'absence de blocage de l'interface pendant la mesure. |
| Goulots d'étranglement | Générer une charge CPU/mémoire suffisante et vérifier l'apparition des seuils documentés dans l'onglet Performances. |
| Optimisations | Vérifier que les propositions sont affichées avec leur action manuelle, leur caractère réversible et l'indication administrateur lorsque nécessaire. Aucune modification système ne doit être faite par l'application. |
| Export HTML | Utiliser Fichier > Exporter le rapport HTML, ouvrir le fichier dans un navigateur et vérifier les sections matériel, diagnostic, performances et avertissements. |
| Export JSON | Utiliser Fichier > Exporter le rapport JSON, puis valider le fichier avec `Get-Content .\nitro-rapport.json \| ConvertFrom-Json`. |

## Limites assumées

- WMI et les journaux Windows sont spécifiques à Windows ; sur un autre système, la collecte de base `psutil` reste possible mais les fonctions Windows affichent leur indisponibilité.
- GPUtil ne fournit pas toujours l'utilisation, la mémoire ou la température de toutes les cartes graphiques. Les noms et pilotes sont aussi recherchés via WMI.
- Les températures dépendent des capteurs exposés par le BIOS, WMI ou `psutil`.
- La détection de goulots d'étranglement utilise des seuils explicites, pas une preuve causale. Le débit disque seul n'est pas assimilé à une saturation.
- Les optimisations sont des recommandations ; l'application n'exécute aucune suppression de processus, aucun changement de plan d'alimentation et aucune modification de pilote.
