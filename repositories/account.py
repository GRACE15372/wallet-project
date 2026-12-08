import logging
from datetime import datetime, timezone
from models.account import (
    Account,
    AccountType,
    SavingsAccount,
    CheckingAccount,
    AccountCreate,
)
from dependencies.database import get_db_connection
from dependencies.helpers import (
    OVERDRAFT_LIMIT,
    INTEREST_RATE,
    DAILY_WITHDRAWAL_LIMIT,
    MIN_BALANCE,
)
from dependencies.exceptions import (
    AccountNotFoundError,
    TransfertInvalideError,
    PlafondDepasseError,
    SoldeMinimumError,
)
from models.domain import Compte, CompteCourant, CompteEpargne, MontantInvalideError
from services.exchange import get_rate

logger = logging.getLogger(__name__)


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
        "INSERT INTO accounts (user_id, account_type, balance, devise, created_at) VALUES (?, ?, ?, ?, ?)",
        (account.user_id, account.account_type.value, account.balance, account.devise, created_at),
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
            devise=account.devise,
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
            devise=account.devise,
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
            devise=account_row["devise"],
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
            devise=account_row["devise"],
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
                devise=account_row["devise"],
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
                devise=account_row["devise"],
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
        logger.info("Depot compte %s : +%s %s (solde=%s)", compte.account_id, amount, compte.devise, compte.solde)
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

        # Extension E2 : plafond journalier de retrait
        deja_retire = _daily_withdrawn(conn, account_id)
        if deja_retire + amount > DAILY_WITHDRAWAL_LIMIT:
            logger.warning(
                "ALERTE plafond journalier compte %s : deja %s + demande %s > plafond %s",
                account_id, deja_retire, amount, DAILY_WITHDRAWAL_LIMIT,
            )
            raise PlafondDepasseError(
                f"Plafond de retrait journalier depasse ({DAILY_WITHDRAWAL_LIMIT} {compte.devise})."
            )

        # Extension E2 : solde minimum (comptes epargne uniquement)
        if isinstance(compte, CompteEpargne) and compte.solde < MIN_BALANCE:
            logger.warning(
                "ALERTE solde minimum compte %s : solde apres retrait %s < minimum %s",
                account_id, compte.solde, MIN_BALANCE,
            )
            raise SoldeMinimumError(
                f"Le solde minimum de {MIN_BALANCE} {compte.devise} doit rester sur le compte."
            )

        _save_operation(conn, compte, "withdrawal", amount)
        conn.commit()
        logger.info("Retrait compte %s : -%s %s (solde=%s)", compte.account_id, amount, compte.devise, compte.solde)
        return compte
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _daily_withdrawn(conn, account_id: int) -> float:
    """Somme des retraits deja faits aujourd'hui (UTC) sur ce compte."""
    today = datetime.now(timezone.utc).date().isoformat()
    row = conn.execute(
        """SELECT COALESCE(SUM(amount), 0) AS total FROM transactions
           WHERE account_id = ? AND transaction_type = 'withdrawal' AND created_at LIKE ?""",
        (account_id, f"{today}%"),
    ).fetchone()
    return float(row["total"])


def get_transactions(account_id: int) -> list[dict]:
    conn = get_db_connection()
    rows = conn.execute(
        """SELECT * FROM transactions
           WHERE account_id = ?
           ORDER BY created_at DESC, transaction_id DESC""",
        (account_id,),
    ).fetchall()
    conn.close()
    return rows


def transfer_money(
    from_account_id: int,
    to_account_id: int,
    amount: float,
    description: str | None = None,
) -> tuple[Compte, Compte, float]:
    if from_account_id == to_account_id:
        raise TransfertInvalideError("On ne peut pas virer vers le meme compte.")

    conn = get_db_connection()
    try:
        from_row = conn.execute(
            "SELECT * FROM accounts WHERE account_id = ?", (from_account_id,)
        ).fetchone()
        to_row = conn.execute(
            "SELECT * FROM accounts WHERE account_id = ?", (to_account_id,)
        ).fetchone()
        if from_row is None:
            raise AccountNotFoundError(from_account_id)
        if to_row is None:
            raise AccountNotFoundError(to_account_id)

        source = _row_to_compte(from_row)
        destination = _row_to_compte(to_row)

        taux = get_rate(source.devise, destination.devise)
        montant_converti = round(amount * taux, 2)
        if montant_converti <= 0:
            raise MontantInvalideError("Le montant converti est trop petit.")

        source.retirer(amount)

        # E2 : un virement depuis un compte epargne doit aussi laisser le solde minimum
        if isinstance(source, CompteEpargne) and source.solde < MIN_BALANCE:
            logger.warning(
                "ALERTE solde minimum compte %s : solde apres virement %s < minimum %s",
                source.account_id, source.solde, MIN_BALANCE,
            )
            raise SoldeMinimumError(
                f"Le solde minimum de {MIN_BALANCE} {source.devise} doit rester sur le compte."
            )

        destination.deposer(montant_converti)

        _save_operation(
            conn, source, "transfer_out", amount,
            description or f"Virement vers le compte {to_account_id}",
        )
        _save_operation(
            conn, destination, "transfer_in", montant_converti,
            description or f"Virement du compte {from_account_id}",
        )
        conn.commit()
        logger.info(
            "Virement compte %s -> %s : %s %s => %s %s (taux=%s)",
            source.account_id, destination.account_id,
            amount, source.devise, montant_converti, destination.devise, taux,
        )
        return source, destination, montant_converti
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()