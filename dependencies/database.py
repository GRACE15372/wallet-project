import os
from sqlite3 import connect, Connection


def get_db_connection() -> Connection:
    # WALLET_DB permet aux tests d'utiliser une base temporaire.
    db_path = os.getenv("WALLET_DB", "wallet.db")
    conn = connect(db_path)
    conn.row_factory = lambda cursor, row: {col[0]: row[idx] for idx, col in enumerate(cursor.description)}
    return conn

def initialize_database():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Create users table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            hashed_password TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT
        )
        """
    )

    # Create accounts table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            account_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            account_type TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 0.0,
            devise TEXT NOT NULL DEFAULT 'XOF',
            created_at TEXT NOT NULL,
            updated_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
        """
    )

    # Petite migration : ajoute "devise" aux bases deja creees
    colonnes = [row["name"] for row in cursor.execute("PRAGMA table_info(accounts)")]
    if "devise" not in colonnes:
        cursor.execute("ALTER TABLE accounts ADD COLUMN devise TEXT NOT NULL DEFAULT 'XOF'")

    # Create transactions table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            transaction_type TEXT NOT NULL
                CHECK(transaction_type IN ('deposit', 'withdrawal', 'transfer_in', 'transfer_out')),
            amount REAL NOT NULL,
            balance_after REAL NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts (account_id)
        )
        """
    )
    conn.commit()
    conn.close()