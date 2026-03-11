# PIPELINE ARTICLES – EXPORT & WEEKLY PROCESSING

## INSTALLATION ET EXECUTION

Sur linux, un backend ODBC MS Access est nécessaire. Pour debian:

```
# apt install mdbtools odbc-mdbtools unixodbc
```

Pour installer les dépendances du script:

```
pip install -e .
```

## OBJECTIF DU PROJET

Automatiser le traitement hebdomadaire des ventes articles :

1.  Extraction des données depuis une base Access (.mdb)
2.  Export vers Google Sheets
3.  Calcul des ventes hebdomadaires
4.  Historisation des ventes hebdomadaires
5.  Publication d’un snapshot final dans Google Drive

Le projet est conçu pour être :

- Modulaire
- Rejouable
- Testable étape par étape
- Automatisable

## STRUCTURE DU PROJET

### run_pipeline.py

Point d’entrée principal du projet.

Permet d’exécuter une étape spécifique via :

```bash
python run_pipeline.py –step
```

Étapes disponibles :

- export
- weekly
- weekly_history
- all

### auth_google.py

Gère l’authentification OAuth2 et la connexion aux APIs :

- Google Sheets
- Google Drive


### access_ops.py

Responsable de :

- Connexion à la base Access (.mdb)
- Exécution des requêtes SQL
- Récupération des données brutes

### sheets_ops.py

- `step_export()`
  - Lit les données depuis Access
  - Écrit dans l’onglet “Articles”
  - Retourne export_ts (YYYY-MM-DD)
- `step_publish(export_ts)`
  - Copie la Google Sheet dans le dossier Drive final
  - Supprime les anciens snapshots
  - Archive le fichier MDB si activé

### weekly_ops.py

- step_weekly()
  - Lit l’onglet “Articles”
  - Calcule QteVendu_Semaine
  - Écrit dans l’onglet “Articles_Weekly”
- step_weekly_history()
  - Lit “Articles_Weekly”
  - Filtre QteVendu_Semaine > 0
  - Append dans “Articles_Weekly_History”
  - Anti-doublons basé sur (Week_Ending, ID)

### drive_ops.py

Fonctions techniques Drive :

- publish_sheet_snapshot()
- delete_previous_snapshots()
- archive_mdb_with_date()

### config.py

Contient :

- IDs Google Sheet
- IDs dossiers Drive
- Paramètres colonnes
- Options d’archivage

## UTILISATION

Exécuter une seule étape :

```
python run_pipeline.py --step export
python run_pipeline.py --step weekly
python run_pipeline.py --step weekly_history
```

Exécuter le pipeline complet :

```
python run_pipeline.py --step all
```

Ordre d’exécution du mode ALL :

1. export
2. weekly
3. weekly_history
4. publish

## ONGLETS GOOGLE SHEET

- Articles: Données brutes issues de Access
- Articles_Weekly: Résultats du calcul hebdomadaire
- Articles_Weekly_History: Historique cumulé des ventes hebdomadaires

## ARCHITECTURE

Chaque étape est indépendante :

- Aucune dépendance mémoire entre steps
- Les données sont relues depuis Google Sheets
- Compatible exécution séparée ou complète

## RESUME

Ce pipeline automatise :

- L’extraction des données
- Le calcul hebdomadaire
- L’historisation
- La publication finale
- Le nettoyage automatique des snapshots
