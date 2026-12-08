"""Cree la base SQLite wallet.db et ses tables.

Usage :
    python init_db.py

La base est aussi creee automatiquement au demarrage de l'application
(voir main.py), mais ce script permet de le faire explicitement.
"""

from dependencies.database import get_db_connection, initialize_database


def main() -> None:
    initialize_database()

    conn = get_db_connection()
    tables = [
        row["name"]
        for row in conn.execute(
            """SELECT name FROM sqlite_master
               WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
               ORDER BY name"""
        )
    ]
    conn.close()

    print("Base wallet.db prete. Tables :", ", ".join(tables))


if __name__ == "__main__":
    main()
