class JWTException(Exception):
    def __init__(self, message: str = "Invalid token"):
        self.message = message
        super().__init__(self.message)


class DuplicateEmailError(Exception):
    def __init__(self, email: str):
        self.email = email
        super().__init__(f"Email already registered: {email}")


class AccountNotFoundError(Exception):
    """Le compte demande n'existe pas."""

    def __init__(self, account_id: int):
        self.account_id = account_id
        super().__init__(f"Account not found: {account_id}")


class TransfertInvalideError(Exception):
    """Le virement est invalide (meme compte, devise inconnue...)."""


class PlafondDepasseError(Exception):
    """Le plafond de retrait journalier serait depasse (extension E2)."""


class SoldeMinimumError(Exception):
    """Le solde minimum du compte serait franchi (extension E2)."""