"""Tests du wallet : authentification, comptes, operations, E2.

Chaque test utilise une base SQLite temporaire (voir conftest.py)
et un utilisateur Ariane unique.
"""

from dependencies.database import get_db_connection
from dependencies.helpers import DAILY_WITHDRAWAL_LIMIT, MIN_BALANCE


def test_auth_register_login_and_me(client, user):
    me = client.get("/custom/me", headers=user["headers"])
    assert me.status_code == 200
    assert me.json()["data"]["email"] == user["email"]

    duplicate = client.post(
        "/custom/register",
        json={"username": "Ariane", "email": user["email"], "password": "secret123"},
    )
    assert duplicate.status_code == 409

    wrong_password = client.post(
        "/custom/login",
        data={"username": user["email"], "password": "mauvais"},
    )
    assert wrong_password.status_code == 401


def test_deposit_and_withdraw(client, user, make_account):
    account_id = make_account(user, "checking", 100_000)

    response = client.post(
        f"/accounts/{account_id}/deposit",
        headers=user["headers"],
        json={"amount": 50_000},
    )
    assert response.status_code == 200
    assert response.json()["data"]["balance"] == 150_000

    response = client.post(
        f"/accounts/{account_id}/withdraw",
        headers=user["headers"],
        json={"amount": 20_000},
    )
    assert response.status_code == 200
    assert response.json()["data"]["balance"] == 130_000

    conn = get_db_connection()
    rows = conn.execute(
        """SELECT transaction_type, amount, balance_after FROM transactions
           WHERE account_id = ? ORDER BY transaction_id""",
        (account_id,),
    ).fetchall()
    conn.close()

    assert [row["transaction_type"] for row in rows] == ["deposit", "withdrawal"]
    assert rows[0]["amount"] == 50_000
    assert rows[0]["balance_after"] == 150_000
    assert rows[1]["amount"] == 20_000
    assert rows[1]["balance_after"] == 130_000


def test_invalid_amounts_are_refused(client, user, make_account):
    account_id = make_account(user, "checking", 10_000)

    for amount in (-100, 0):
        response = client.post(
            f"/accounts/{account_id}/deposit",
            headers=user["headers"],
            json={"amount": amount},
        )
        assert response.status_code == 400

    response = client.post(
        f"/accounts/{account_id}/withdraw",
        headers=user["headers"],
        json={"amount": 999_999},
    )
    assert response.status_code == 400

    account = client.get(f"/accounts/{account_id}", headers=user["headers"])
    assert account.json()["data"]["balance"] == 10_000


def test_client_isolation(client, user, other_user, make_account):
    account_id = make_account(user, "checking", 10_000)

    assert client.post(
        f"/accounts/{account_id}/deposit",
        headers=other_user["headers"],
        json={"amount": 1_000},
    ).status_code == 403

    assert client.get(
        f"/accounts/{account_id}",
        headers=other_user["headers"],
    ).status_code == 403

    assert client.get(
        f"/accounts/{account_id}/statement?token={other_user['token']}",
    ).status_code == 403

    assert client.post(
        f"/accounts/{account_id}/deposit",
        json={"amount": 1_000},
    ).status_code == 401

    assert client.delete(
        f"/accounts/{account_id}",
        headers=other_user["headers"],
    ).status_code == 403


def test_multi_currency_transfer(client, user, make_account):
    source = make_account(user, "checking", 100_000, "XOF")
    target = make_account(user, "savings", 0, "EUR")

    response = client.post(
        "/accounts/transfer",
        headers=user["headers"],
        json={
            "from_account_id": source,
            "to_account_id": target,
            "amount": 10_000,
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["from_balance"] == 90_000
    assert data["converted_amount"] > 0
    assert data["to_balance"] == data["converted_amount"]

    conn = get_db_connection()
    rows = conn.execute(
        """SELECT transaction_type FROM transactions
           WHERE account_id IN (?, ?) ORDER BY transaction_id""",
        (source, target),
    ).fetchall()
    conn.close()

    assert [row["transaction_type"] for row in rows] == [
        "transfer_out",
        "transfer_in",
    ]


def test_daily_withdrawal_limit(client, user, make_account):
    account_id = make_account(user, "checking", DAILY_WITHDRAWAL_LIMIT + 100_000)

    first = client.post(
        f"/accounts/{account_id}/withdraw",
        headers=user["headers"],
        json={"amount": DAILY_WITHDRAWAL_LIMIT - 10_000},
    )
    assert first.status_code == 200, first.text
    balance_after_first = first.json()["data"]["balance"]

    second = client.post(
        f"/accounts/{account_id}/withdraw",
        headers=user["headers"],
        json={"amount": 20_000},
    )
    assert second.status_code == 400
    assert "Plafond" in second.json()["detail"]

    current = client.get(f"/accounts/{account_id}", headers=user["headers"])
    assert current.json()["data"]["balance"] == balance_after_first


def test_minimum_balance_on_savings(client, user, make_account):
    account_id = make_account(user, "savings", MIN_BALANCE * 2)

    refused = client.post(
        f"/accounts/{account_id}/withdraw",
        headers=user["headers"],
        json={"amount": MIN_BALANCE + 1_000},
    )
    assert refused.status_code == 400
    assert "solde minimum" in refused.json()["detail"].lower()

    allowed = client.post(
        f"/accounts/{account_id}/withdraw",
        headers=user["headers"],
        json={"amount": MIN_BALANCE - 1_000},
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["data"]["balance"] == MIN_BALANCE + 1_000


def test_statement_page(client, user, other_user, make_account):
    account_id = make_account(user, "checking", 50_000)
    client.post(
        f"/accounts/{account_id}/deposit",
        headers=user["headers"],
        json={"amount": 5_000},
    )

    page = client.get(f"/accounts/{account_id}/statement?token={user['token']}")
    assert page.status_code == 200
    assert "Releve de compte" in page.text
    assert "deposit" in page.text

    assert client.get(f"/accounts/{account_id}/statement").status_code == 401
    assert client.get(
        f"/accounts/{account_id}/statement?token={other_user['token']}",
    ).status_code == 403
