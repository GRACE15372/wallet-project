import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# IMPORTANT : on definit WALLET_DB AVANT d'importer main,
# pour que initialize_database() cree une base temporaire et pas wallet.db.
_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["WALLET_DB"] = str(Path(_TMP_DIR.name) / "test_wallet.db")

# Un clone neuf n'a pas de .env (fichier local, non versionne).
# On fournit donc des valeurs de test pour que pytest fonctionne partout.
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("ALGORITHM", "HS256")

from main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def _register(client, password: str = "secret123") -> dict:
    """Cree un client Ariane unique et renvoie ses identifiants + token."""
    email = f"ariane.{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/custom/register",
        json={"username": "Ariane", "email": email, "password": password},
    )
    assert response.status_code == 200, response.text

    response = client.post(
        "/custom/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/custom/me", headers=headers)
    assert me.status_code == 200, me.text

    return {
        "email": email,
        "password": password,
        "token": token,
        "headers": headers,
        "user_id": me.json()["data"]["user_id"],
    }


@pytest.fixture()
def user(client):
    return _register(client)


@pytest.fixture()
def other_user(client):
    return _register(client)


@pytest.fixture()
def make_account(client):
    """Fabrique un compte pour un utilisateur et renvoie son account_id."""

    def _make(user: dict, account_type: str = "checking",
              balance: float = 100_000, devise: str = "XOF") -> int:
        response = client.post(
            "/accounts/create",
            headers=user["headers"],
            json={
                "user_id": user["user_id"],
                "account_type": account_type,
                "balance": balance,
                "devise": devise,
            },
        )
        assert response.status_code == 200, response.text
        return response.json()["data"]["account_id"]

    return _make
