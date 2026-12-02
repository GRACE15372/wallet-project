from pydantic import BaseModel
from datetime import datetime

class Account(BaseModel):
    account_id: int
    user_id: int
    account_type: str
    balance: float
    created_at: datetime

    class Config:
        orm_mode = True


class SavingsAccount(Account):
    interest_rate: float

    class Config:
        orm_mode = True

class CheckingAccount(Account):
    overdraft_limit: float

    class Config:
        orm_mode = True