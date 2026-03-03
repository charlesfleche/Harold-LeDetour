# weekly_ops.py

# =========================
# Calcul hebdomadaire (sans pandas)
# =========================

# =========================
# Imports standards Python
# =========================
from __future__ import annotations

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
from auth_google import get_oauth_creds  # on va créer ce fichier à l'étape 3 si besoin


# =========================
# Configuration (projet)
# =========================

SOURCE_SHEET_TAB = "Articles"
TARGET_SHEET_TAB = "Articles_Weekly"

DATE_COL = "ExportDate"
KEY_COL = "ID"
CUMUL_COL = "QteVendu"

# Colonnes que tu veux conserver + colonnes calculées
OUT_COLUMNS = [
    "Export_Date",
    "ID",
    "NoArticle",
    "Description",
    "Departement",
    "QteVendu",
    "QteVendu_Prev",
    "QteVendu_Semaine",
    "DateCree",
    "DateVendu",
    "DateModifie",
    "Flag",
]

# Nom de l’onglet qui contiendra l’historique hebdomadaire (format long / append)
HISTORY_SHEET_TAB = "Articles_Weekly_History"

# Structure finale des colonnes dans l’historique
HEADER_HISTORY = [
    "Week_Ending",        # = ExportDate du snapshot courant
    "ID",
    "NoArticle",
    "Description",
    "Departement",
    "QteVendu_Semaine",   # Delta hebdomadaire (calculé plus tard)
    "Flag",               # Indicateur métier (NEW / OK / RESET...)
]


# =========================
# Helpers
# =========================


# Pour weekly history
def ensure_history_tab(sh, sheet_name: str, header: list[str]) -> None:
    """
    Crée l'onglet s'il n'existe pas et écrit l'en-tête si la feuille est vide.
    """
    try:
        ws = sh.worksheet(sheet_name)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=sheet_name, rows=100, cols=len(header))

    existing = ws.get_all_values()
    # Vérifie si la feuille est vide OU si la première ligne est vide
    if not existing or not existing[0] or all(str(c).strip() == "" for c in existing[0]):
        ws.update("A1", [header])


def parse_float_fr(v: str) -> float | None:
    """Convertit '12,3' ou '12.3' en float. Retourne None si vide/invalide."""
    s = str(v).strip()
    if s == "":
        return None
    s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def build_rows_to_append_from_articles_weekly(weekly_rows: list[list[str]]) -> tuple[str, list[list]]:
    """
    Transforme les lignes de Articles_Weekly en lignes prêtes à append dans Articles_Weekly_History.
    - Renomme Export_Date -> Week_Ending (dans la sortie)
    - Filtre QteVendu_Semaine > 0
    Retourne: (week_ending, rows_to_append)
    """
    if not weekly_rows or len(weekly_rows) < 2:
        raise SystemExit("❌ Onglet 'Articles_Weekly' vide (ou sans données).")

    header = weekly_rows[0]
    data = weekly_rows[1:]

    required = ["Export_Date", "ID", "NoArticle", "Description", "Departement", "QteVendu_Semaine", "Flag"]
    idx = {}
    for c in required:
        if c not in header:
            raise SystemExit(f"❌ Colonne manquante dans 'Articles_Weekly': {c}")
        idx[c] = header.index(c)

    rows_to_append: list[list] = []
    week_ending = ""

    for r in data:
        # Sécurité longueur
        if len(r) <= max(idx.values()):
            continue

        week_ending = r[idx["Export_Date"]].strip()
        q = parse_float_fr(r[idx["QteVendu_Semaine"]])

        # Filtre demandé : seulement les ventes > 0
        if q is None or q <= 0:
            continue

        rows_to_append.append([
            week_ending,                 # Week_Ending
            r[idx["ID"]],
            r[idx["NoArticle"]],
            r[idx["Description"]],
            r[idx["Departement"]],
            q,                           # QteVendu_Semaine
            r[idx["Flag"]],
        ])

    if week_ending == "":
        raise SystemExit("❌ Export_Date vide dans Articles_Weekly. Impossible de déterminer Week_Ending.")

    return week_ending, rows_to_append


def get_existing_ids_for_week(ws_history, week_ending: str) -> set[str]:
    """
    Lit Articles_Weekly_History et retourne l'ensemble des ID déjà présents
    pour un Week_Ending donné (anti-doublons).
    """
    rows = ws_history.get_all_values()
    if not rows or len(rows) < 2:
        return set()

    header = rows[0]
    data = rows[1:]

    if "Week_Ending" not in header or "ID" not in header:
        raise SystemExit("❌ En-tête invalide dans Articles_Weekly_History (Week_Ending/ID manquants).")

    i_week = header.index("Week_Ending")
    i_id = header.index("ID")

    existing = set()
    for r in data:
        if len(r) <= max(i_week, i_id):
            continue
        if r[i_week].strip() == week_ending:
            existing.add(r[i_id].strip())
    return existing


# =========================
#  Etape principale
# =========================

def step_weekly() -> None:
    """
    Calcule la quantité vendue de la semaine (delta) à partir de QteVendu (cumul),
    en comparant le dernier snapshot Export_Date vs le snapshot précédent.
    Écrit le résultat dans un nouvel onglet : Articles_Weekly (remplacement complet).
    """
    truststore.inject_into_ssl()

    # 1) Ouvrir la Google Sheet (OAuth user)
    scopes = [
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/spreadsheets",
    ]
    creds = get_oauth_creds(scopes)
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(config.GSHEET_ID)

    # 2) Lire toutes les lignes de l'onglet source
    ws_src = sh.worksheet(SOURCE_SHEET_TAB)
    rows = ws_src.get_all_values()

    if not rows or len(rows) < 2:
        print("❌ Onglet 'Articles' vide (ou sans données). Rien à calculer.")
        return

    header = rows[0]
    data = rows[1:]

    # 3) Index des colonnes
    idx = {name: i for i, name in enumerate(header)}
    for required in [DATE_COL, KEY_COL, CUMUL_COL]:
        if required not in idx:
            raise SystemExit(f"❌ Colonne manquante dans 'Articles': {required}")

    # 4) Trouver les 2 dates de snapshot (dernière + précédente)
    dates = sorted({r[idx[DATE_COL]] for r in data if r[idx[DATE_COL]]})
    if len(dates) < 2:
        print("❌ Il faut au moins 2 dates Export_Date pour calculer un delta hebdo.")
        return

    current_date = dates[-1]
    prev_date = dates[-2]
    print(f"DEBUG snapshots: current={current_date} prev={prev_date}")

    # 5) Construire maps ID -> ligne pour current et prev
    def safe_float(v: str):
        if v is None:
            return None
        s = str(v).strip()
        if s == "":
            return None
        # Tolérance virgule éventuelle
        s = s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None

    curr_by_id = {}
    prev_by_id = {}

    for r in data:
        d = r[idx[DATE_COL]]
        key = r[idx[KEY_COL]]
        if not key:
            continue
        if d == current_date:
            curr_by_id[key] = r
        elif d == prev_date:
            prev_by_id[key] = r

    # 6) Construire les lignes de sortie
    out_values = [OUT_COLUMNS]

    def get_cell(r, colname):
        if r is None:
            return ""
        i = idx.get(colname)
        if i is None:
            return ""
        return r[i] if i < len(r) else ""

    for key, r_curr in curr_by_id.items():
        r_prev = prev_by_id.get(key)

        curr_cumul = safe_float(get_cell(r_curr, CUMUL_COL))
        prev_cumul = safe_float(get_cell(r_prev, CUMUL_COL)) if r_prev else None

        flag = "OK"
        qte_semaine = ""

        if curr_cumul is None:
            flag = "INVALID_VALUE"
        elif prev_cumul is None:
            flag = "NEW_ITEM"
            qte_semaine = curr_cumul
        elif curr_cumul < prev_cumul:
            flag = "RESET_OR_ROLLOVER"
            qte_semaine = curr_cumul
        else:
            qte_semaine = curr_cumul - prev_cumul

        out_row = [
            current_date,
            get_cell(r_curr, "ID"),
            get_cell(r_curr, "NoArticle"),
            get_cell(r_curr, "Description"),
            get_cell(r_curr, "Departement"),
            get_cell(r_curr, "QteVendu"),
            "" if prev_cumul is None else prev_cumul,
            "" if qte_semaine == "" else qte_semaine,
            get_cell(r_curr, "DateCree"),
            get_cell(r_curr, "DateVendu"),
            get_cell(r_curr, "DateModifie"),
            flag,
        ]
        out_values.append(out_row)

    # 7) Écrire (remplacer) dans l'onglet cible
    try:
        ws_tgt = sh.worksheet(TARGET_SHEET_TAB)
        ws_tgt.clear()
    except gspread.WorksheetNotFound:
        ws_tgt = sh.add_worksheet(title=TARGET_SHEET_TAB, rows=100, cols=len(OUT_COLUMNS))

    # Ajuster la grille si besoin
    required_rows = len(out_values)
    required_cols = len(OUT_COLUMNS)
    if ws_tgt.row_count < required_rows:
        ws_tgt.add_rows(required_rows - ws_tgt.row_count)
    if ws_tgt.col_count < required_cols:
        ws_tgt.add_cols(required_cols - ws_tgt.col_count)

    # gspread: values d'abord, range_name ensuite
    ws_tgt.update(out_values, range_name="A1")

    print(f"✅ Onglet '{TARGET_SHEET_TAB}' mis à jour : {len(out_values)-1} lignes.")



def step_weekly_history() -> None:
    """
    Nouvelle étape dédiée à l’historique hebdomadaire.
    
    Pour l’instant :
    - Ouvre la Google Sheet
    - S’assure que l’onglet History existe
    - Ne fait aucun calcul (étape isolée pour validation)
    """

    # Sécurise SSL (cohérent avec sheets_ops.py)
    truststore.inject_into_ssl()

    # 1) Ouvrir la Google Sheet (OAuth user)
    scopes = [
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/spreadsheets",
    ]
    creds = get_oauth_creds(scopes)
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(config.GSHEET_ID)

    # 2) Création / validation de l’onglet History
    ensure_history_tab(sh, HISTORY_SHEET_TAB, HEADER_HISTORY)
    ws_history = sh.worksheet(HISTORY_SHEET_TAB)

    # 3) Lire la source (Articles_Weekly) et construire les lignes à append
    ws_weekly = sh.worksheet(TARGET_SHEET_TAB)
    weekly_rows = ws_weekly.get_all_values()

    week_ending, rows_to_append = build_rows_to_append_from_articles_weekly(weekly_rows)
    print(f"DEBUG week_ending={week_ending} | candidates={len(rows_to_append)}")

    # 4) Anti-doublons : ne pas réinsérer les mêmes ID pour la même semaine
    existing_ids = get_existing_ids_for_week(ws_history, week_ending)
    filtered = [r for r in rows_to_append if str(r[1]).strip() not in existing_ids]

    # 5) Append
    if not filtered:
        print(f"✅ Rien à append : tous les ID existent déjà pour Week_Ending={week_ending}.")
        return
    
    ws_history.append_rows(filtered, value_input_option="RAW")
    print(f"✅ Append terminé : {len(filtered)} lignes ajoutées dans '{HISTORY_SHEET_TAB}' (Week_Ending={week_ending}).")


    