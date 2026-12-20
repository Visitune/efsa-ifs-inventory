#!/usr/bin/env python3
"""Inventaire RASFF (alertes alimentaires UE) structure par les product scopes IFS Food v8.

Source : RASFF Window (DG SANTE), endpoint public POST sans authentification
  https://webgate.ec.europa.eu/rasff-window/backend/public/notification/search/consolidated/en/
(connecteur deja utilise dans les depots Visitune visipilot-veille-rappels et
FOOD-SAFETY-HORIZON-SCAN ; en-tetes Origin/Referer/X-Requested-With requis).

Produit, dans le dossier de sortie :
  rasff_notifications.csv  1 notification / ligne, scope(s) IFS deduit(s) de la
                           categorie de produit RASFF
  rasff_by_scope.csv       statistiques : notifications par scope x annee x classification
  rasff_raw/               pages JSON brutes (cache : reprise sans re-telecharger)

Les pages sont triees de la plus recente a la plus ancienne ; l'arret intervient
quand la page ne contient plus que des notifications anterieures a --from-year.

Aucune dependance externe (bibliotheque standard uniquement), Python 3.9+.
Usage :
  python3 rasff_inventory.py --out data --from-year 2015 --email vous@exemple.eu
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

from ifs_scopes import SCOPES

API_URL = ("https://webgate.ec.europa.eu/rasff-window/backend/public/"
           "notification/search/consolidated/en/")
PAGE_SIZE = 100
SCREEN_URL = "https://webgate.ec.europa.eu/rasff-window/screen/notification/{notif_id}"

# Correspondance categorie RASFF (description renvoyee par l'API, en minuscules)
# -> product scope(s) IFS Food v8. Hypothese de travail, a valider contre votre
# analyse de dangers : les categories RASFF ne sont ni FoodEx2 ni les scopes IFS.
RASFF_CATEGORY_SCOPES = {
    "poultry meat and poultry meat products": (1,),
    "meat and meat products (other than poultry)": (1,),
    "fish and fish products": (2,),
    "cephalopods and products thereof": (2,),
    "crustaceans and products thereof": (2,),
    "bivalve molluscs and products thereof": (2,),
    "gastropods": (2,),
    "eggs and egg products": (3,),
    "milk and milk products": (4,),
    "fruits and vegetables": (5,),
    "cereals and bakery products": (6,),
    "confectionery": (6,),
    "prepared dishes and snacks": (7,),
    "other food product / mixed": (7,),
    "non-alcoholic beverages": (8,),
    "alcoholic beverages": (8,),
    "cocoa and cocoa preparations, coffee and tea": (8,),
    "fats and oils": (9,),
    "nuts, nut products and seeds": (10,),
    "herbs and spices": (10,),
    "soups, broths, sauces and condiments": (10,),
    "food additives and flavourings": (10,),
    "dietetic foods, food supplements and fortified foods": (10,),
    # glaces/desserts lactes : rattachement au scope 4 (exemples IFS : ice cream) - hypothese
    "ices and desserts": (4,),
    "honey and royal jelly": (6,),
    "natural mineral waters": (8,),
    "water for human consumption (other)": (8,),
    "wine": (8,),
    "feed materials": (11,),
    "feed premixtures": (11,),
    "pet food": (11,),
    "compound feeds": (11,),
    "feed additives": (11,),
    # Hors scopes alimentaires humains : volontairement non mappes.
    "food contact materials": (),
    "animal by-products": (),
    "live animals": (),
    "plant protection products": (),
}


def scopes_for_rasff_category(category: str) -> tuple:
    return RASFF_CATEGORY_SCOPES.get((category or "").strip().lower(), ())


def parse_date(value: str) -> dt.date | None:
    try:
        return dt.datetime.strptime(value or "", "%d-%m-%Y %H:%M:%S").date()
    except ValueError:
        return None


def fetch_page(page: int, headers: dict, raw_dir: Path, refresh: bool = False) -> dict:
    cache = raw_dir / f"page_{page:04d}.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text(encoding="utf-8"))
    body = json.dumps({"parameters": {"pageNumber": page, "itemsPerPage": PAGE_SIZE}}).encode()
    delay = 2.0
    for _ in range(6):
        req = urllib.request.Request(API_URL, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.load(resp)
            cache.write_text(json.dumps(data), encoding="utf-8")
            return data
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                wait = float(e.headers.get("Retry-After") or delay)
                print(f"  HTTP {e.code} page {page}, nouvelle tentative dans {wait:.0f}s",
                      file=sys.stderr)
                time.sleep(wait)
                delay = min(delay * 2, 60)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"  reseau page {page}: {e}, nouvelle tentative dans {delay:.0f}s",
                  file=sys.stderr)
            time.sleep(delay)
            delay = min(delay * 2, 60)
    raise RuntimeError(f"Echec apres 6 tentatives : page {page}")


def normalise(item: dict) -> dict:
    date = parse_date(item.get("ecValidationDate") or "")
    category = (item.get("productCategory") or {}).get("description") or ""
    scopes = scopes_for_rasff_category(category)
    origins = ";".join(c.get("isoCode") or c.get("organizationName") or ""
                       for c in item.get("originCountries") or [])
    return {
        "reference": item.get("reference") or "",
        "notif_id": item.get("notifId") or "",
        "date": date.isoformat() if date else "",
        "year": date.year if date else "",
        "subject": item.get("subject") or "",
        "classification": (item.get("notificationClassification") or {}).get("description") or "",
        "risk_decision": (item.get("riskDecision") or {}).get("description") or "",
        "notifying_country": (item.get("notifyingCountry") or {}).get("isoCode") or "",
        "origin_countries": origins,
        "product_category": category,
        "product_type": (item.get("productType") or {}).get("description") or "",
        "ifs_scopes": ";".join(str(s) for s in scopes),
        "url": SCREEN_URL.format(notif_id=item.get("notifId") or ""),
    }


def build_stats(rows: list[dict]) -> list[dict]:
    labels_en = {s.id: s.label_en for s in SCOPES}
    agg = Counter()
    for r in rows:
        for sid in filter(None, r["ifs_scopes"].split(";")):
            agg[(int(sid), r["year"], r["classification"])] += 1
    out = []
    for (sid, year, classification), n in sorted(agg.items()):
        out.append({"ifs_scope": sid, "ifs_label_en": labels_en[sid], "year": year,
                    "classification": classification, "n_notifications": n})
    return out


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data")
    ap.add_argument("--from-year", type=int, default=2015)
    ap.add_argument("--to-year", type=int, default=dt.date.today().year)
    ap.add_argument("--max-pages", type=int, default=0, help="0 = pas de plafond manuel")
    ap.add_argument("--refresh", action="store_true", help="re-telecharger les pages en cache")
    ap.add_argument("--email", default="", help="contact ajoute au User-Agent (bonne pratique)")
    args = ap.parse_args(argv)

    out = Path(args.out)
    raw_dir = out / "rasff_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Origin": "https://webgate.ec.europa.eu",
        "Referer": "https://webgate.ec.europa.eu/rasff-window/screen/search",
        "X-Requested-With": "XMLHttpRequest",
        "User-Agent": f"efsa-ifs-inventory/0.2 ({args.email or 'contact non renseigne'})",
    }
    cutoff = dt.date(args.from_year, 1, 1)
    rows, seen = [], set()
    page = 0
    while True:
        page += 1
        if args.max_pages and page > args.max_pages:
            break
        data = fetch_page(page, headers, raw_dir, refresh=args.refresh)
        notifications = data.get("notifications") or []
        if not notifications:
            break
        page_dates = []
        for item in notifications:
            row = normalise(item)
            if item.get("notifId") is not None:
                page_dates.append(parse_date(item.get("ecValidationDate") or ""))
            if row["notif_id"] in seen:
                continue
            seen.add(row["notif_id"])
            if row["date"] and not (cutoff <= dt.date.fromisoformat(row["date"])
                                     <= dt.date(args.to_year, 12, 31)):
                continue
            rows.append(row)
        total_pages = data.get("totalPages") or 0
        if page == 1:
            print(f"RASFF : {data.get('totalElements')} notifications au total")
        dates = [d for d in page_dates if d]
        if dates and min(dates) < cutoff:  # page descendante : la suite est hors perimetre
            break
        if total_pages and page >= int(total_pages):
            break
        time.sleep(0.3)

    fields = ["reference", "notif_id", "date", "year", "subject", "classification",
              "risk_decision", "notifying_country", "origin_countries",
              "product_category", "product_type", "ifs_scopes", "url"]
    write_csv(out / "rasff_notifications.csv", rows, fields)
    stats = build_stats(rows)
    write_csv(out / "rasff_by_scope.csv", stats,
              ["ifs_scope", "ifs_label_en", "year", "classification", "n_notifications"])
    unmapped = Counter(r["product_category"] for r in rows if not r["ifs_scopes"])
    for cat, n in unmapped.most_common():
        print(f"  non mappe ({n}) : {cat}", file=sys.stderr)
    print(f"Termine : {len(rows)} notifications ({len(stats)} lignes de stats) -> {out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
