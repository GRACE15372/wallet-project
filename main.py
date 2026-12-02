from fastapi import FastAPI
from routers.custom import router as custom_router
from dependencies.database import initialize_database

initialize_database()

app = FastAPI()

app.include_router(custom_router)

@app.get("/")
def read_root():
    return {"Hello": "World"}


@app.get("/items/{item_id}")
def read_item(item_id: int, q: str | None = None):
    return {"item_id": item_id, "q": q}