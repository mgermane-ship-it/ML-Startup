"""
Collecte des données Tech.eu Funding Explorer (licence CC BY 4.0, gratuite, sans clé).
Source : https://funding.tech.eu  -  Documentation API : https://funding.tech.eu/api-docs

Usage :  pip install requests pandas
         python collecte_techeu.py

Durée : environ 5 à 15 minutes. Le script respecte la limite de l'API (120 requêtes/min, 600/heure).
Résultat : rounds.csv (tous les tours depuis 2015) et exits.csv (toutes les sorties depuis 2015).
Si le script est interrompu, relance-le : il reprend là où il s'était arrêté.
"""
import json
import os
import time

import pandas as pd
import requests

BASE = "https://funding.tech.eu/api/v1"
START = "2015-01-01"
END = time.strftime("%Y-%m-%d")


def fetch_all(endpoint, params, cache_file):
    """Récupère toutes les pages d'un endpoint (pagination par curseur 'after')."""
    rows, cursor = [], None
    if os.path.exists(cache_file):  # reprise après interruption
        with open(cache_file) as f:
            state = json.load(f)
        rows, cursor = state["rows"], state["cursor"]
        if cursor is None:
            return rows
        print(f"Reprise : {len(rows)} lignes déjà récupérées")

    page = 0
    while True:
        p = dict(params, limit=100)
        if cursor:
            p["after"] = cursor
        r = requests.get(f"{BASE}/{endpoint}", params=p, timeout=60)
        if r.status_code == 429:  # limite atteinte : on attend
            wait = int(r.headers.get("retry-after", 60))
            print(f"Limite atteinte, pause {wait}s...")
            time.sleep(wait + 1)
            continue
        r.raise_for_status()
        js = r.json()
        rows.extend(js.get("data", []))
        cursor = js.get("nextCursor")
        page += 1
        if page % 10 == 0:
            print(f"{endpoint} : {len(rows)} lignes")
            with open(cache_file, "w") as f:
                json.dump({"rows": rows, "cursor": cursor}, f)
        if not cursor or not js.get("data"):
            break
        time.sleep(0.6)  # reste sous 120 requêtes/minute

    with open(cache_file, "w") as f:
        json.dump({"rows": rows, "cursor": None}, f)
    return rows


# 1) Tous les tours depuis 2015
rounds_raw = fetch_all("rounds", {"from": START, "to": END}, "_cache_rounds.json")
rounds = pd.DataFrame([{
    "round_id": r.get("id"),
    "date": r.get("date"),
    "stage": r.get("stage"),
    "raw_round_type": r.get("rawRoundType"),
    "amount_eur": r.get("amountEur"),
    "company_id": (r.get("company") or {}).get("id"),
    "company_name": (r.get("company") or {}).get("name"),
    "country": (r.get("company") or {}).get("country"),
    "city": (r.get("company") or {}).get("city"),
    "founded": (r.get("company") or {}).get("founded"),
    "sectors": "|".join((r.get("company") or {}).get("sectors") or []),
    "investors": "|".join(r.get("investors") or []),
    "n_investors": len(r.get("investors") or []),
    "confidence": r.get("confidence"),
} for r in rounds_raw])
rounds.to_csv("rounds.csv", index=False)
print(f"rounds.csv : {len(rounds)} tours")

# 2) Toutes les sorties (rachats, IPO) depuis 2015
exits_raw = fetch_all("exits", {"from": START, "to": END}, "_cache_exits.json")
exits = pd.DataFrame([{
    "exit_id": e.get("id"),
    "exit_date": e.get("date"),
    "exit_type": e.get("type"),
    "exit_value_eur": e.get("valueEur"),
    "company_id": (e.get("company") or {}).get("id"),
    "company_name": (e.get("company") or {}).get("name"),
    "country": (e.get("company") or {}).get("country"),
} for e in exits_raw])
exits.to_csv("exits.csv", index=False)
print(f"exits.csv : {len(exits)} sorties")

# Petit résumé pour vérifier que tout est cohérent
print("\nTours par stade :")
print(rounds["stage"].value_counts().head(15))
rounds["year"] = pd.to_datetime(rounds["date"], errors="coerce").dt.year
print("\nSeeds par année :")
print(rounds[rounds["stage"].str.contains("Seed", case=False, na=False)]["year"].value_counts().sort_index())