from fastapi import FastAPI
from routers.custom import router as custom_router
from routers.account import router as account_router
from dependencies.database import initialize_database
from dependencies.logging_config import configure_logging
from services.exchange import call_exchange_api

configure_logging()
initialize_database()

app = FastAPI()

app.include_router(custom_router)
app.include_router(account_router)

@app.get("/")
def read_root():
    return {"Hello": "World"}


@app.get("/exchange/{currency}")
def get_exchange(currency: str):
    data = call_exchange_api(currency)

    return {"message": "success", "data": data}