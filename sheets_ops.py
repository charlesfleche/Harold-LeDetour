# sheets_ops.py

# =========================
# Imports standards Python
# =========================
import os
from datetime import datetime

# =========================
# Imports tiers (libs externes)
# =========================
import gspread
import truststore

# =========================
# Imports local (autres fichiers python)
# =========================
import config
from auth_google import get_oauth_creds
from access_ops import connect_access, build_safe_select_sql, normalize_cell_value
from drive_ops import download_mdb_and_get_modified_time, publish_sheet_snapshot, delete_previous_snapshots, archive_mdb_with_date

# =========================
# 3) Steps
# =========================
    
def step_export() -> str:
    """
    Exporte la table Access vers Google Sheets (append).
    Pipeline :
    1) Télécharge le .mdb depuis Google Drive (Drive partagé) et récupère modifiedTime
    2) Lit la table Access via ODBC (pyodbc)
    3) Ajoute les lignes dans Google Sheets (avec ExportDate)
    4) Supprime le .mdb local temporaire
    """
    truststore.inject_into_ssl()

    # 0) Télécharger le fichier .mdb depuis Google Drive et utiliser sa date de modification comme ExportDate
    drive_modified = download_mdb_and_get_modified_time()
    export_ts = datetime.fromisoformat(
        drive_modified.replace("Z", "+00:00")
    ).strftime(config.EXPORT_DATE_FORMAT)

    try:
        # 1) Lire les données depuis Access (ODBC)
        conn = connect_access()
        try:
            limit = None if config.EXPORT_FULL else config.SAMPLE_ROWS
            sql = build_safe_select_sql(limit)
            cur = conn.cursor()
            cur.execute(sql)
            rows = cur.fetchall()
        finally:
            conn.close()

        # 2) Connexion Google Sheets via OAuth utilisateur
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = get_oauth_creds(scopes)
        gc = gspread.authorize(creds)

        sh = gc.open_by_key(config.GSHEET_ID)

        # 3) Ouvrir (ou créer) l'onglet destination
        try:
            ws = sh.worksheet(config.GWORKSHEET_NAME)
        except gspread.WorksheetNotFound:
            ws = sh.add_worksheet(title=config.GWORKSHEET_NAME, rows=100, cols=len(config.COLUMNS))

        # 4) S'assurer que l'en-tête existe
        existing = ws.get_all_values()
        if not existing:
            ws.update("A1", [config.COLUMNS])
            next_row = 2
        else:
            next_row = len(existing) + 1  # 1-based (première ligne vide)

        # 5) Préparer les valeurs à écrire (ExportDate + colonnes Access)
        values = []
        for r in rows:
            row_vals = [normalize_cell_value(x) for x in r]
            values.append([export_ts] + row_vals)

        # 6) Écrire dans Google Sheets (append) + redimensionnement automatique
        if values:
            # S'assurer que la grille Google Sheets est suffisamment grande (nombre de lignes et de colonnes) avant l'écriture
            required_rows = next_row - 1 + len(values)  # inclut l'en-tête + les nouvelles lignes à ajouter
            required_cols = len(config.COLUMNS)

            if ws.row_count < required_rows:
                ws.add_rows(required_rows - ws.row_count)

            if ws.col_count < required_cols:
                ws.add_cols(required_cols - ws.col_count)
            ws.update(values, range_name=f"A{next_row}")

        print(f"✅ Appended {len(rows)} rows to '{config.GWORKSHEET_NAME}' with ExportDate={export_ts}.")

        return export_ts

    finally:
        # 10) Nettoyage : supprimer le .mdb local temporaire
        if os.path.exists(config.LOCAL_MDB_PATH):
            os.remove(config.LOCAL_MDB_PATH)


def step_publish(export_ts: str) -> None:
    """
    Publie un snapshot de la Google Sheet + nettoyage + archive MDB.
    export_ts attendu au format YYYY-MM-DD.
    """

    # 1) Préparer la date au format YYYYMMDD et publier un snapshot du Google Sheet
    export_date = export_ts.replace("-", "")  # YYYYMMDD
    new_snapshot_id = publish_sheet_snapshot(export_date)

    # 2) Supprime les anciens snapshots Google Sheets du Drive partagé
    deleted_count = delete_previous_snapshots(keep_file_id=new_snapshot_id)
    print(f"✅ Nettoyage terminé : {deleted_count} ancien(s) snapshot(s) supprimé(s).")

    # 3) Optionnel: Copie le fichier MDB source dans le dossier d’archives
    if config.ARCHIVE_MDB_ENABLED:
        archive_mdb_with_date(export_date)
