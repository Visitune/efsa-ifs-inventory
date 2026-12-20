#!/usr/bin/env python3
"""Inventaire des enregistrements Zenodo de la communaute EFSA (Knowledge Junction).

Produit, dans le dossier de sortie :
  records.csv       un enregistrement par ligne (DOI, titre, date, licence, domaine, pays, taille...)
  files.csv         un fichier par ligne (nom, taille, checksum, URL de telechargement)
  ifs_coverage.csv  croisement scope IFS Food x domaine EFSA (nb d'enregistrements, Go)
  summary.md        synthese lisible, y compris les enregistrements SANS licence exploitable
  raw/              reponses JSON brutes (reprise possible et audit)

Aucune dependance externe (bibliotheque standard uniquement), Python 3.9+.
Usage :
  python3 inventory.py --out out --email vous@exemple.eu
  ZENODO_TOKEN=... python3 inventory.py --out out      # jeton optionnel (limites plus souples)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

from ifs_scopes import CROSS_CUTTING, SCOPES, scopes_for_domain

API = "https://zenodo.org/api/records"
PAGE_SIZE = 25  # maximum accepte par l'API Zenodo actuelle (100 -> HTTP 400, verifie en ligne)

# Ordre = priorite : le premier motif qui correspond gagne.
DOMAIN_RULES = [
    ("openfoodtox", r"openfoodtox"),
    ("legal_limits", r"legal limits?"),
    ("pesticides", r"pesticide"),
    ("vmpr", r"veterinary (medicinal|drug)|\bvmpr\b"),
    ("zoonoses_amr_tiac", r"zoonos|one health|food-?borne outbreak|antimicrobial resistance|\bamr\b"),
    ("additives_flavourings", r"food additive|flavouring"),
    ("contaminants", r"contaminant|occurrence"),
    ("consumption", r"food consumption|eu menu"),
    ("catalogues_tools", r"catalogue|\btools?\b|template|ssd2|foodex"),
]

# Adjectif -> pays, pour les titres du type "Greek results from the monitoring of..."
ADJ_TO_COUNTRY = {
    "greek": "Greece", "german": "Germany", "french": "France", "italian": "Italy",
    "spanish": "Spain", "dutch": "Netherlands", "belgian": "Belgium", "polish": "Poland",
    "irish": "Ireland", "danish": "Denmark", "swedish": "Sweden", "finnish": "Finland",
    "austrian": "Austria", "czech": "Czechia", "slovak": "Slovakia", "slovenian": "Slovenia",
    "croatian": "Croatia", "hungarian": "Hungary", "romanian": "Romania", "bulgarian": "Bulgaria",
    "portuguese": "Portugal", "lithuanian": "Lithuania", "latvian": "Latvia",
    "estonian": "Estonia", "maltese": "Malta", "luxembourgish": "Luxembourg",
    "norwegian": "Norway", "icelandic": "Iceland", "swiss": "Switzerland",
}


def classify_domain(title: str, description: str = "") -> str:
    # Titre d'abord (plus fiable) ; la description ne sert que si le titre ne tranche pas.
    for text in (title, description[:600]):
        for domain, pattern in DOMAIN_RULES:
            if re.search(pattern, text or "", re.IGNORECASE):
                return domain
    return "other"


def guess_country(title: str) -> str:
    m = re.match(r"\s*(.+?)\s+results\s+from\b", title, re.IGNORECASE)
    if not m:
        return ""
    raw = m.group(1).strip()
    known = ADJ_TO_COUNTRY.get(raw.lower())
    if known:
        return known
    # Un « pays » est court et sans ponctuation de phrase : evite de recuperer tout un titre
    # (ex. « Metal kitchen utensils: Do substances transfer into food? results from... »).
    if len(raw.split()) <= 4 and re.fullmatch(r"[A-Z][\w'’ .-]{2,40}", raw) and not re.search(r"[:?]", raw):
        return raw
    return ""


def licence_of(meta: dict) -> str:
    lic = meta.get("license")
    if isinstance(lic, dict) and lic.get("id"):
        return str(lic["id"])
    if isinstance(lic, str) and lic:
        return lic
    rights = meta.get("rights")
    if isinstance(rights, list) and rights:
        first = rights[0]
        if isinstance(first, dict):
            return str(first.get("id") or first.get("title", {}).get("en", "") or "")
    return ""


def files_of(rec: dict) -> list[dict]:
    """Gere l'ancien format (liste) et le nouveau (dict avec 'entries')."""
    raw = rec.get("files") or []
    if isinstance(raw, dict):
        raw = list((raw.get("entries") or {}).values())
    out = []
    for f in raw:
        out.append({
            "name": f.get("key") or f.get("filename") or "",
            "size": int(f.get("size") or 0),
            "checksum": f.get("checksum") or "",
            "url": (f.get("links") or {}).get("self") or (f.get("links") or {}).get("download") or "",
        })
    return out


def normalise(rec: dict) -> tuple[dict, list[dict]]:
    meta = rec.get("metadata") or {}
    title = meta.get("title") or ""
    desc = re.sub(r"<[^>]+>", " ", meta.get("description") or "")
    files = files_of(rec)
    domain = classify_domain(title, desc)
    row = {
        "record_id": rec.get("id") or rec.get("recid") or "",
        "doi": rec.get("doi") or meta.get("doi") or "",
        "title": title,
        "published": meta.get("publication_date") or "",
        "version": meta.get("version") or "",
        "resource_type": (meta.get("resource_type") or {}).get("type", ""),
        "licence": licence_of(meta),
        "access_right": meta.get("access_right") or "",
        "domain": domain,
        "reporting_country": guess_country(title),
        "n_files": len(files),
        "size_bytes": sum(f["size"] for f in files),
        "url": (rec.get("links") or {}).get("self_html") or (rec.get("links") or {}).get("html") or "",
    }
    file_rows = [{"record_id": row["record_id"], "doi": row["doi"], **f} for f in files]
    return row, file_rows


def fetch_json(url: str, headers: dict, retries: int = 6) -> dict:
    delay = 2.0
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                wait = float(e.headers.get("Retry-After") or delay)
                print(f"  HTTP {e.code}, nouvelle tentative dans {wait:.0f}s", file=sys.stderr)
                time.sleep(wait)
                delay = min(delay * 2, 60)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"  reseau: {e}, nouvelle tentative dans {delay:.0f}s", file=sys.stderr)
            time.sleep(delay)
            delay = min(delay * 2, 60)
    raise RuntimeError(f"Echec apres {retries} tentatives : {url}")


def iter_records(community: str, from_year: int, to_year: int, headers: dict, raw_dir: Path,
                 fetch=fetch_json):
    """Une fenetre par annee : contourne le plafond de ~10 000 resultats par requete."""
    for year in range(from_year, to_year + 1):
        query = f"publication_date:[{year}-01-01 TO {year}-12-31]"
        params = {"communities": community, "q": query, "size": PAGE_SIZE,
                  "sort": "mostrecent", "page": 1}
        url = f"{API}?{urllib.parse.urlencode(params)}"
        page = 0
        while url:
            page += 1
            data = fetch(url, headers)
            (raw_dir / f"{year}_{page:03d}.json").write_text(json.dumps(data), encoding="utf-8")
            hits = (data.get("hits") or {}).get("hits") or []
            total = (data.get("hits") or {}).get("total")
            if page == 1:
                print(f"{year}: {total} enregistrement(s)")
            for rec in hits:
                yield rec
            url = (data.get("links") or {}).get("next")
            time.sleep(1.1)  # reste sous la limite des requetes non authentifiees


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def build_coverage(rows: list[dict]) -> list[dict]:
    agg = defaultdict(lambda: [0, 0])
    for r in rows:
        for sid in scopes_for_domain(r["domain"]):
            agg[(sid, r["domain"])][0] += 1
            agg[(sid, r["domain"])][1] += r["size_bytes"]
    labels = {s.id: s.label_fr for s in SCOPES}
    labels_en = {s.id: s.label_en for s in SCOPES}
    out = []
    for (sid, domain), (n, size) in sorted(agg.items()):
        out.append({"ifs_scope": sid, "ifs_label_fr": labels[sid], "ifs_label_en": labels_en[sid],
                    "domain": domain,
                    "cross_cutting": domain in CROSS_CUTTING, "n_records": n,
                    "size_gb": round(size / 1e9, 3)})
    return out


def write_summary(path: Path, rows: list[dict]) -> None:
    by_domain = defaultdict(lambda: [0, 0])
    for r in rows:
        by_domain[r["domain"]][0] += 1
        by_domain[r["domain"]][1] += r["size_bytes"]
    no_lic = [r for r in rows if not r["licence"]]
    lic_count = defaultdict(int)
    for r in rows:
        lic_count[r["licence"] or "(aucune)"] += 1
    lines = [f"# Inventaire EFSA Knowledge Junction ({dt.date.today().isoformat()})", "",
             f"{len(rows)} enregistrements, {sum(r['size_bytes'] for r in rows) / 1e9:.1f} Go.", "",
             "## Par domaine", "", "| Domaine | Enregistrements | Go |", "|---|---:|---:|"]
    for d, (n, size) in sorted(by_domain.items(), key=lambda kv: -kv[1][1]):
        lines.append(f"| {d} | {n} | {size / 1e9:.2f} |")
    lines += ["", "## Licences", "", "| Licence | Enregistrements |", "|---|---:|"]
    for lic, n in sorted(lic_count.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {lic} | {n} |")
    lines += ["", f"## Sans licence renseignee : {len(no_lic)}", "",
              "A traiter avant toute reutilisation commerciale : demander a l'EFSA "
              "(data.collection@efsa.europa.eu) ou verifier la fiche Zenodo.", ""]
    for r in no_lic[:50]:
        lines.append(f"- {r['doi'] or r['record_id']} : {r['title']}")
    if len(no_lic) > 50:
        lines.append(f"- ... et {len(no_lic) - 50} autres (voir records.csv)")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None, fetch=fetch_json) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--community", default="efsa-kj")
    ap.add_argument("--out", default="out")
    ap.add_argument("--from-year", type=int, default=2015)
    ap.add_argument("--to-year", type=int, default=dt.date.today().year)
    ap.add_argument("--email", default="", help="contact ajoute au User-Agent (bonne pratique)")
    args = ap.parse_args(argv)

    out = Path(args.out)
    raw_dir = out / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": f"efsa-ifs-inventory/0.1 ({args.email or 'contact non renseigne'})",
               "Accept": "application/json"}
    token = os.environ.get("ZENODO_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    rows, file_rows, seen = [], [], set()
    for rec in iter_records(args.community, args.from_year, args.to_year, headers, raw_dir, fetch):
        row, frows = normalise(rec)
        if row["record_id"] in seen:
            continue
        seen.add(row["record_id"])
        rows.append(row)
        file_rows.extend(frows)

    write_csv(out / "records.csv", rows, list(rows[0].keys()) if rows else ["record_id"])
    write_csv(out / "files.csv", file_rows,
              ["record_id", "doi", "name", "size", "checksum", "url"])
    write_csv(out / "ifs_coverage.csv", build_coverage(rows),
              ["ifs_scope", "ifs_label_fr", "ifs_label_en", "domain", "cross_cutting", "n_records", "size_gb"])
    write_summary(out / "summary.md", rows)
    print(f"Termine : {len(rows)} enregistrements, {len(file_rows)} fichiers -> {out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
