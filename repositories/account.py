from datetime import datetime, timezone
from models.account import (
    Account,
    AccountType,
    SavingsAccount,
    CheckingAccount,
    AccountCreate,
)
from dependencies.database import get_db_connection
from dependencies.helpers import OVERDRAFT_LIMIT, INTEREST_RATE
from dependencies.exceptions import AccountNotFoundError
from models.domain import Compte, CompteCourant, CompteEpargne


def _row_to_compte(row: dict) -> Compte:
    if row["account_type"] == AccountType.CHECKING.value:
        return CompteCourant(
            account_id=row["account_id"],
            user_id=row["user_id"],
            devise=row["devise"],
            solde=row["balance"],
            decouvert=OVERDRAFT_LIMIT,
        )
    return CompteEpargne(
        account_id=row["account_id"],
        user_id=row["user_id"],
        devise=row["devise"],
        solde=row["balance"],
        taux_interet=INTEREST_RATE,
    )


def _save_operation(conn, compte: Compte, operation: str, amount: float, description: str | None = None) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "UPDATE accounts SET balance = ?, updated_at = ? WHERE account_id = ?",
        (compte.solde, now, compte.account_id),
    )
    conn.execute(
        """INSERT INTO transactions
           (account_id, transaction_type, amount, balance_after, description, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (compte.account_id, operation, amount, compte.solde, description, now),
    )


def create_account(account: AccountCreate) -> Account:
    conn = get_db_connection()
    cursor = conn.cursor()
    created_at = str(datetime.now())
    cursor.execute(
        "INSERT INTO accounts (user_id, account_type, balance, created_at) VALUES (?, ?, ?, ?)",
        (account.user_id, account.account_type.value, account.balance, created_at),
    )
    conn.commit()
    account_id = cursor.lastrowid
    conn.close()

    if account.account_type == AccountType.SAVINGS:
        savings_account = SavingsAccount(
            account_id=account_id,
            user_id=account.user_id,
            account_type=account.account_type,
            balance=account.balance,
            created_at=created_at,
            interest_rate=INTEREST_RATE
        )

        return savings_account
    
    elif account.account_type == AccountType.CHECKING:
        checking_account = CheckingAccount(
            account_id=account_id,
            user_id=account.user_id,
            account_type=account.account_type,
            balance=account.balance,
            created_at=created_at,
            overdraft_limit=OVERDRAFT_LIMIT
        )

        return checking_account


def get_account_by_id(account_id: int) -> Account | None:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,))
    account_row = cursor.fetchone()
    conn.close()

    if account_row is None:
        return None

    account_type = account_row["account_type"]
    if account_type == AccountType.SAVINGS:
        savings_account = SavingsAccount(
            account_id=account_row["account_id"],
            user_id=account_row["user_id"],
            account_type=account_row["account_type"],
            balance=account_row["balance"],
            created_at=account_row["created_at"],
            interest_rate=INTEREST_RATE
        )
        return savings_account
    
    elif account_type == AccountType.CHECKING:
        checking_account = CheckingAccount(
            account_id=account_row["account_id"],
            user_id=account_row["user_id"],
            account_type=account_row["account_type"],
            balance=account_row["balance"],
            created_at=account_row["created_at"],
            overdraft_limit=OVERDRAFT_LIMIT
        )
        return checking_account

    return None

def get_my_accounts(user_id: int) -> list[Account]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts WHERE user_id = ?", (user_id,))
    account_rows = cursor.fetchall()
    conn.close()

    accounts = []
    for account_row in account_rows:
        account_type = account_row["account_type"]
        if account_type == AccountType.SAVINGS:
            savings_account = SavingsAccount(
                account_id=account_row["account_id"],
                user_id=account_row["user_id"],
                account_type=account_row["account_type"],
                balance=account_row["balance"],
                created_at=account_row["created_at"],
                interest_rate=INTEREST_RATE
            )
            accounts.append(savings_account)
        
        elif account_type == AccountType.CHECKING:
            checking_account = CheckingAccount(
                account_id=account_row["account_id"],
                user_id=account_row["user_id"],
                account_type=account_row["account_type"],
                balance=account_row["balance"],
                created_at=account_row["created_at"],
                overdraft_limit=OVERDRAFT_LIMIT
            )
            accounts.append(checking_account)

    return accounts


def remove_account(user_id: int, account_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM accounts WHERE account_id = ? AND user_id = ?", (account_id, user_id))

    conn.commit()
    conn.close()

    deleted = cursor.rowcount > 0

    return deleted


def deposit_money(account_id: int, amount: float) -> Compte:
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT * FROM accounts WHERE account_id = ?", (account_id,)
        ).fetchone()
        if row is None:
            raise AccountNotFoundError(account_id)

        compte = _row_to_compte(row)
        compte.deposer(amount)

        _save_operation(conn, compte, "deposit", amount)
        conn.commit()
        return compte
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def withdraw_money(account_id: int, amount: float) -> Compte:
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT * FROM accounts WHERE account_id = ?", (account_id,)
        ).fetchone()
        if row is None:
            raise AccountNotFoundError(account_id)

        compte = _row_to_compte(row)
        compte.retirer(amount)

        _save_operation(conn, compte, "withdrawal", amount)
        conn.commit()
        return compte
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()