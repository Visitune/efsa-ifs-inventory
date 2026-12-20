"""Correspondance IFS Food v8 (11 product scopes) -> domaines de donnees EFSA / groupes FoodEx2.

Les intitules anglais (`label_en`) sont ceux de l'Annexe 3 de la norme IFS Food v8 (avril 2023),
version anglaise officielle. Les intitules francais (`label_fr`) restent une traduction de travail.

ATTENTION : les colonnes `occurrence_domains` et `foodex_l1` sont des HYPOTHESES DE DEPART,
a valider contre le catalogue MTX (FoodEx2) et contre vos propres analyses de dangers.
Elles ne sont pas une position de l'EFSA ni de l'IFS.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Domaines de donnees d'occurrence (monitoring) publies par l'EFSA
PESTICIDES = "pesticides"
VMPR = "vmpr"                      # residus de medicaments veterinaires
CONTAMINANTS = "contaminants"
ADDITIVES = "additives_flavourings"
ZOONOSES = "zoonoses_amr_tiac"

ALL_OCCURRENCE = (PESTICIDES, VMPR, CONTAMINANTS, ADDITIVES, ZOONOSES)

# Domaines transversaux (utiles pour tous les scopes)
CROSS_CUTTING = ("openfoodtox", "consumption", "legal_limits", "catalogues_tools")


@dataclass(frozen=True)
class Scope:
    id: int
    label_fr: str
    foodex_l1: tuple          # regex (insensibles a la casse) sur les libelles FoodEx2 de niveau 1
    occurrence_domains: tuple
    note: str = ""
    label_en: str = ""        # intitule officiel anglais (IFS Food v8, Annexe 3)


SCOPES = (
    Scope(1, "Viandes rouges et blanches, volaille et produits carnes",
          (r"\bmeat",), (VMPR, CONTAMINANTS, ZOONOSES),
          label_en="Red and white meat, poultry and meat products"),
    Scope(2, "Poissons et produits de la peche",
          (r"fish|seafood",), (VMPR, CONTAMINANTS, ZOONOSES),
          label_en="Fish and fish products"),
    Scope(3, "Oeufs et produits a base d'oeufs",
          (r"\begg",), (VMPR, CONTAMINANTS, ZOONOSES),
          label_en="Egg and egg products"),
    Scope(4, "Produits laitiers",
          (r"milk|dairy",), (VMPR, CONTAMINANTS, ZOONOSES),
          label_en="Dairy products"),
    Scope(5, "Fruits et legumes",
          # ancre au debut : evite "Animal and vegetable fats and oils" (-> scope 9 seul)
          (r"^(?!.*juice)(vegetable|fruit|legume|starchy|tuber)",),
          (PESTICIDES, CONTAMINANTS, ZOONOSES),
          label_en="Fruit and vegetables"),
    Scope(6, "Produits cerealiers, boulangerie et patisserie industrielles, confiserie, snacks",
          (r"grain|cereal|bread|bakery|sugar|confection|snack|dessert",),
          (PESTICIDES, CONTAMINANTS, ADDITIVES),
          label_en="Grain products, cereals, industrial bakery and pastry, confectionary, snacks"),
    Scope(7, "Produits combines",
          (r"composite|mixed|dish",), ALL_OCCURRENCE,
          note="Union des domaines des ingredients : decomposer par ingredient.",
          label_en="Combined products"),
    Scope(8, "Boissons",
          (r"beverage|juice|water|coffee|cocoa|\btea\b|infusion|alcohol",),
          (PESTICIDES, CONTAMINANTS, ADDITIVES),
          label_en="Beverages"),
    Scope(9, "Huiles et graisses",
          (r"\b(fats?|oils?)\b",), (PESTICIDES, CONTAMINANTS, ADDITIVES),
          label_en="Oils and fats"),
    Scope(10, "Produits secs, autres ingredients et complements alimentaires",
          (r"spice|herb|condiment|supplement|additive|ingredient|special nutritional|infant|flavouring|flavoring|non-standard diet",),
          (PESTICIDES, CONTAMINANTS, ADDITIVES, ZOONOSES),
          note="Complements : voir aussi le Compendium of botanicals de l'EFSA.",
          label_en="Dry goods, other ingredients and supplements"),
    Scope(11, "Aliments pour animaux de compagnie",
          (r"\bfeed\b|pet",), (CONTAMINANTS,),
          note="Alimentation animale : couverture EFSA partielle, a analyser separement.",
          label_en="Pet food"),
)

SCOPE_BY_ID = {s.id: s for s in SCOPES}


def scopes_for_foodex(label: str) -> list[int]:
    """Scopes IFS candidats pour un libelle FoodEx2 de niveau 1 (peut en renvoyer plusieurs)."""
    hits = []
    for s in SCOPES:
        if any(re.search(p, label, re.IGNORECASE) for p in s.foodex_l1):
            hits.append(s.id)
    return hits


def scopes_for_domain(domain: str) -> list[int]:
    """Scopes IFS pour lesquels un domaine d'occurrence est pertinent.
    Les domaines transversaux concernent les 11 scopes."""
    if domain in CROSS_CUTTING:
        return [s.id for s in SCOPES]
    return [s.id for s in SCOPES if domain in s.occurrence_domains]
