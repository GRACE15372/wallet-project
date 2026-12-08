from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum

class AccountType(str, Enum):
    SAVINGS = "savings"
    CHECKING = "checking"

class AccountCreate(BaseModel):
    user_id: int
    account_type: AccountType = AccountType.SAVINGS
    balance: float = Field(..., ge=0, description="Initial balance of the account")
    devise: str = Field("XOF", description="Devise ISO du compte (XOF, EUR, USD...)")


class Account(BaseModel):
    account_id: int
    user_id: int
    account_type: AccountType
    balance: float
    devise: str = "XOF"
    created_at: datetime

    class Config:
        # orm_mode = True
        from_attributes = True


class SavingsAccount(Account):
    interest_rate: float

    class Config:
        # orm_mode = True
        from_attributes = True

class CheckingAccount(Account):
    overdraft_limit: float

    class Config:
        # orm_mode = True
        from_attributes = True


class AccountOperation(BaseModel):
    amount: float = Field(..., description="Montant de l'operation (strictement positif)")


class AccountTransfer(BaseModel):
    from_account_id: int
    to_account_id: int
    amount: float = Field(..., description="Montant a debiter du compte source")
    description: str | None = None