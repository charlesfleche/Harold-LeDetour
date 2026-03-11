#access_ops.py

# =========================
# Imports standards Python
# =========================
from decimal import Decimal

# =========================
# Imports tiers (libs externes)
# =========================
import pyodbc

# =========================
# Imports local (autres fichiers python)
# =========================
import config


# =========================
# Helpers - Access / ODBC
# =========================
def connect_access() -> pyodbc.Connection:
    """ 
    Ouvre une connexion ODBC vers le fichier Access (.mdb) téléchargé localement. 
    Important : On utilise le DSN (driver Access 32 bits) configuré sur Windows.
    """
    connect_str_mask = "DRIVER={};DBQ={};"
    try:
        connect_str = connect_str_mask.format(config.DSN_NAME_UNIX, config.LOCAL_MDB_PATH)
        return pyodbc.connect(connect_str)
    except pyodbc.Error:
        connect_str = connect_str_mask.format(config.DSN_NAME_WINDOWS, config.LOCAL_MDB_PATH)
        return pyodbc.connect(connect_str)


def build_safe_select_sql(limit: int | None) -> str:
    """
    Construit une requête SELECT compatible Access/ODBC.
    - Les noms de colonnes sont mis entre crochets [ ] pour éviter les mots réservés.
    - Si limit=None => export complet
    """
    access_cols = [c for c in config.COLUMNS if c != "ExportDate"]     # Colonnes réellement présentes dans Access (on exclut ExportDate)
    col_sql = ", ".join(f"[{c}]" for c in access_cols)

    if limit is None:
        return f"SELECT {col_sql} FROM [{config.TABLE_NAME}]"
    else:
        return f"SELECT TOP {limit} {col_sql} FROM [{config.TABLE_NAME}]"
    

 # --- Fonctions de support (debug / exploration) ---
def get_row_count(conn: pyodbc.Connection) -> int:
    """Return row count for TABLE_NAME."""
    cur = conn.cursor()
    cur.execute(f"SELECT COUNT(*) FROM [{config.TABLE_NAME}]")
    return cur.fetchone()[0]

# --- Fonctions de support (debug / exploration) ---
def get_columns_via_metadata(conn: pyodbc.Connection) -> list[str]:
    """Return column names for TABLE_NAME using ODBC metadata (no SELECT *)."""
    cur = conn.cursor()
    cols = cur.columns(table=config.TABLE_NAME)
    return [c.column_name for c in cols]

# =========================
# Helpers - Google Sheets (normalisation & écriture)
# =========================

def normalize_cell_value(v):
    """Convert values to something Google Sheets accepts (no Decimal objects)."""
    if v is None:
        return ""
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return str(v)


# =========================
# 3) Steps
# =========================
def step_columns() -> None:
    """Step: connect, print row count, print columns."""
    conn = connect_access()
    try:
        count = get_row_count(conn)
        cols = get_columns_via_metadata(conn)

        print(f"✅ Connected. Table '{config.TABLE_NAME}' row count: {count:,}\n")
        print("Columns:")
        for c in cols:
            print(" -", c)
    finally:
        conn.close()


def step_sample() -> None:
    """Step: fetch a small sample using a safe SELECT."""
    conn = connect_access()
    count = get_row_count(conn)
    print(f"DEBUG row count: {count:,}")

    try:
        sql = build_safe_select_sql(config.SAMPLE_ROWS)
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
        
        print(f"DEBUG fetched rows: {len(rows)}")


        print(f"✅ Sample fetched from '{config.TABLE_NAME}'")
        print(f"SQL used:\n{sql}\n")

        print("Columns (export contract):")
        for c in config.COLUMNS:
            print(" -", c)

        print(f"\nSample rows (top {config.SAMPLE_ROWS}, ordered by ID desc):")
        for r in rows:
            print(tuple(r))
    finally:
        conn.close()