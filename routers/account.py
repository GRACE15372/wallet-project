import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from models.account import AccountCreate, AccountOperation, AccountTransfer
from models.custom import CustomUser
from models.domain import MontantInvalideError, SoldeInsuffisantError
from dependencies.exceptions import (
    TransfertInvalideError,
    PlafondDepasseError,
    SoldeMinimumError,
)
from repositories.account import (
    create_account,
    get_account_by_id,
    get_my_accounts,
    remove_account,
    deposit_money,
    withdraw_money,
    transfer_money,
    get_transactions,
)
from auth.user import get_current_user, get_current_user_optional, get_user_by_id
from dependencies.helpers import decode_access_token
from dependencies.exceptions import JWTException

logger = logging.getLogger(__name__)

templates = Jinja2Templates(directory="templates")

router = APIRouter(
    tags=["Account Management"],
    prefix="/accounts"
)

@router.post("/create")
def create_account_endpoint(account: AccountCreate, current_user: CustomUser = Depends(get_current_user)):
    """
    Choose 'savings' or 'checking' as account_type when creating an account."""
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only create accounts for yourself.")
    
    new_account = create_account(account)
    return {"message": "Account created successfully", "data": new_account}

@router.get("/all")
def get_my_accounts_endpoints(current_user: CustomUser = Depends(get_current_user)):
    accounts = get_my_accounts(current_user.user_id)
    return {"message": "Account list", "data": accounts}


@router.get("/{account_id}")
def get_account_by_id_endpoint(account_id: int, current_user: CustomUser = Depends(get_current_user)):
    account = get_account_by_id(account_id)
    
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own accounts.")
    
    return {"message": "Account retrieved successfully", "data": account}


@router.delete("/{account_id}")
def remove_user_account(account_id: int, current_user: CustomUser = Depends(get_current_user)):
    account = get_account_by_id(account_id)

    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
        
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own accounts.")

    remove_account(current_user.user_id, account_id)

    return {"message": "Account delete successfully", "data": None}


@router.post("/{account_id}/deposit")
def deposit_endpoint(
    account_id: int,
    operation: AccountOperation,
    current_user: CustomUser = Depends(get_current_user),
):
    account = get_account_by_id(account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is not yours.")

    try:
        compte = deposit_money(account_id, operation.amount)
    except MontantInvalideError as exc:
        logger.warning("Depot refuse compte %s montant %s : %s", account_id, operation.amount, exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {
        "message": "Deposit successful",
        "data": {"account_id": compte.account_id, "balance": compte.solde, "devise": compte.devise},
    }


@router.post("/{account_id}/withdraw")
def withdraw_endpoint(
    account_id: int,
    operation: AccountOperation,
    current_user: CustomUser = Depends(get_current_user),
):
    account = get_account_by_id(account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is not yours.")

    try:
        compte = withdraw_money(account_id, operation.amount)
    except MontantInvalideError as exc:
        logger.warning("Retrait refuse compte %s montant %s : %s", account_id, operation.amount, exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except SoldeInsuffisantError as exc:
        logger.warning("Retrait refuse compte %s montant %s : %s", account_id, operation.amount, exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except (PlafondDepasseError, SoldeMinimumError) as exc:
        # L'alerte detaillee est deja ecrite dans le journal par le depot (ALERTE ...).
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {
        "message": "Withdrawal successful",
        "data": {"account_id": compte.account_id, "balance": compte.solde, "devise": compte.devise},
    }


@router.post("/transfer")
def transfer_endpoint(
    payload: AccountTransfer,
    current_user: CustomUser = Depends(get_current_user),
):
    source = get_account_by_id(payload.from_account_id)
    destination = get_account_by_id(payload.to_account_id)
    if source is None or destination is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if source.user_id != current_user.user_id or destination.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only transfer between your own accounts.")

    try:
        src, dst, montant_converti = transfer_money(
            payload.from_account_id,
            payload.to_account_id,
            payload.amount,
            payload.description,
        )
    except (MontantInvalideError, SoldeInsuffisantError, TransfertInvalideError, SoldeMinimumError) as exc:
        logger.warning("Virement refuse %s -> %s montant %s : %s", payload.from_account_id, payload.to_account_id, payload.amount, exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except (KeyError, ValueError):
        logger.warning("Virement refuse : devise non supportee %s -> %s", payload.from_account_id, payload.to_account_id)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported currency for exchange rate")

    return {
        "message": "Transfer successful",
        "data": {
            "from_account_id": src.account_id,
            "from_balance": src.solde,
            "from_devise": src.devise,
            "to_account_id": dst.account_id,
            "to_balance": dst.solde,
            "to_devise": dst.devise,
            "amount": payload.amount,
            "converted_amount": montant_converti,
        },
    }


@router.get("/{account_id}/statement", response_class=HTMLResponse)
def statement_page(
    request: Request,
    account_id: int,
    token: str | None = None,
    current_user: CustomUser | None = Depends(get_current_user_optional),
):
    # Le token peut venir du header Authorization OU du parametre ?token=...
    if current_user is None and token:
        try:
            payload = decode_access_token(token)
            current_user = get_user_by_id(payload.get("user_id"))
        except JWTException:
            current_user = None

    if current_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    account = get_account_by_id(account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is not yours.")

    transactions = get_transactions(account_id)
    credits = sum(t["amount"] for t in transactions if t["transaction_type"] in ("deposit", "transfer_in"))
    debits = sum(t["amount"] for t in transactions if t["transaction_type"] in ("withdrawal", "transfer_out"))

    return templates.TemplateResponse(
        request=request,
        name="releve.html",
        context={
            "account": account,
            "transactions": transactions,
            "client": current_user,
            "credits": credits,
            "debits": debits,
        },
    )
    

