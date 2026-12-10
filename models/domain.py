class MontantInvalideError(Exception):
    """Le montant doit être strictement positif."""


class SoldeInsuffisantError(Exception):
    """Le solde ne permet pas l'opération."""


class Compte:
    def __init__(self, account_id: int, user_id: int, devise: str = "XOF", solde: float = 0.0):
        self.account_id = account_id
        self.user_id = user_id
        self.devise = devise
        self._solde = float(solde)

    @property
    def solde(self) -> float:
        return self._solde

    def solde_minimum(self) -> float:
        return 0.0

    def _verifier_montant(self, montant: float) -> None:
        if montant <= 0:
            raise MontantInvalideError("Le montant doit être strictement positif.")

    def deposer(self, montant: float) -> None:
        self._verifier_montant(montant)
        self._solde += montant

    def retirer(self, montant: float) -> None:
        self._verifier_montant(montant)
        if self._solde - montant < self.solde_minimum():
            raise SoldeInsuffisantError("Solde insuffisant pour ce retrait.")
        self._solde -= montant

    def __repr__(self) -> str:
        return f"{type(self).__name__}(id={self.account_id}, solde={self._solde}, devise={self.devise})"


class CompteCourant(Compte):
    def __init__(self, account_id: int, user_id: int, devise: str = "XOF",
                 solde: float = 0.0, decouvert: float = 0.0):
        super().__init__(account_id, user_id, devise, solde)
        self.decouvert = float(decouvert)

    def solde_minimum(self) -> float:
        return -self.decouvert


class CompteEpargne(Compte):
    def __init__(self, account_id: int, user_id: int, devise: str = "XOF",
                 solde: float = 0.0, taux_interet: float = 0.0):
        super().__init__(account_id, user_id, devise, solde)
        self.taux_interet = float(taux_interet)

    def calculer_interets(self) -> float:
        return round(self._solde * self.taux_interet / 100, 2)


class Client:
    def __init__(self, user_id: int, username: str, email: str):
        self.user_id = user_id
        self.username = username
        self.email = email
        self.comptes: list[Compte] = []

    def ajouter_compte(self, compte: Compte) -> None:
        self.comptes.append(compte)

    def __repr__(self) -> str:
        return f"Client({self.user_id}, {self.username}, {len(self.comptes)} comptes)"