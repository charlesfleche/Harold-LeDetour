# file: run_pipeline.py
"""
Objectif
--------
Télécharger un fichier Access (.mdb) depuis un Google Drive partagé (OAuth utilisateur),
lire des tables/colonnes spécifiques via ODBC, puis ajouter les données dans Google Sheets
en mode incrémental (append), avec une colonne ExportDate basée sur la date de modification
du fichier dans Google Drive.

Fonctionnalités principales
----------------------------
- Authentification OAuth (compte utilisateur) pour Google Drive et Google Sheets
- Téléchargement temporaire du fichier .mdb, puis suppression locale
- Lecture Access via pyodbc (driver Access 32 bits)
- Ajout incrémental dans Google Sheets avec redimensionnement automatique

Run examples:
- python run_pipeline.py --step columns
"""

# =========================
# Imports standards Python
# =========================
import argparse

# =========================
# Imports tiers (libs externes)
# =========================

# =========================
# Imports local (autres fichiers python)
# =========================
from auth_google import get_oauth_creds
from access_ops import connect_access, build_safe_select_sql, normalize_cell_value, step_columns, step_sample
from drive_ops import debug_list_snapshots, debug_get_file, debug_delete_one
from sheets_ops import step_export, step_publish
from weekly_ops import step_weekly, step_weekly_history


# =========================
# 2) Helpers - fonctions utilitaires
# =========================

# =========================
# 3) Steps
# =========================        

# =========================
# 4) CLI
# =========================
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    # Étape à exécuter
    parser.add_argument(
        "--step",
        choices=["columns", "sample", "export", "weekly", "weekly_history", "all", "debug_list","debug_delete_one","debug_get_file"],
        default="columns",
        help="Étape à exécuter : columns (diagnostic), sample (échantillon), export (export complet).",
    )
    # ID de fichier Drive (utilisé uniquement pour debug_delete_one)
    parser.add_argument(
        "--file_id",
        help="ID Drive à supprimer (utilisé avec --step debug_delete_one)",
        default=None,
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.step == "columns":
        step_columns()
    elif args.step == "sample":
        step_sample()
    elif args.step == "export":
        step_export()
    elif args.step == "weekly":
        step_weekly()
    elif args.step == "weekly_history":
        step_weekly_history()
    elif args.step == "all":
        print("▶️ Step 1/3: export")
        export_ts = step_export()
        
        print("▶️ Step 2/3: weekly")
        step_weekly()

        print("▶️ Step 3/3: weekly_history")
        step_weekly_history()

        step_publish(export_ts)

        print("✅ Pipeline complet terminé.")
    elif args.step == "debug_list":
        debug_list_snapshots()
    elif args.step == "debug_delete_one":
        if not args.file_id:
            raise SystemExit("❌ --file_id est requis pour debug_delete_one")
        debug_delete_one(args.file_id)
    elif args.step == "debug_get_file":
        debug_get_file(args.file_id)

if __name__ == "__main__":
    main()
