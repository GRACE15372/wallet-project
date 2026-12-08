import json
from pathlib import Path

import requests

from dependencies.helpers import EXCHANGE_RATE_URL

FALLBACK_FILE = Path(__file__).resolve().parent.parent / "data" / "rates_fallback.json"


def fetch_rates(base: str) -> dict:
    """Recupere les taux depuis l'API (necessite Internet)."""
    response = requests.get(f"{EXCHANGE_RATE_URL}/{base}", timeout=5)
    response.raise_for_status()
    data = response.json()
    if data.get("result") != "success":
        raise ValueError("L'API de change a renvoye une erreur")
    return data["rates"]


def fallback_rates(base: str) -> dict:
    """Taux de secours, lus dans un fichier JSON local (sans Internet)."""
    with open(FALLBACK_FILE, encoding="utf-8") as fichier:
        toutes_les_devises = json.load(fichier)
    return toutes_les_devises[base]


def get_rate(base: str, target: str) -> float:
    """Combien vaut 1 unite de `base` en `target`."""
    if base == target:
        return 1.0
    try:
        return float(fetch_rates(base)[target])
    except Exception:
        return float(fallback_rates(base)[target])


def call_exchange_api(currency: str) -> dict:
    """Route de demonstration /exchange/{currency}."""
    try:
        return {"base": currency, "source": "api", "rates": fetch_rates(currency)}
    except Exception:
        return {"base": currency, "source": "fallback", "rates": fallback_rates(currency)}
