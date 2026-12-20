# Sources de données — catalogue d'exploration

Objectif de l'outil : permettre aux **industriels, consultants et auditeurs**
de l'agroalimentaire d'**identifier les données sous-jacentes** pertinentes pour
leur produit/activité, de faire **leur propre analyse de risque** et de produire
**leurs propres statistiques**, sur l'ensemble des **11 product scopes IFS Food v8**.

## Sources EFSA

| Source | Accès | Contenu | Rôle dans l'outil | Statut |
|---|---|---|---|---|
| EFSA Knowledge Junction (Zenodo, communauté `efsa-kj`) | API publique Zenodo | Datasets publiés par l'EFSA : monitoring pesticides, résidus de médicaments vétérinaires (VMPR), contaminants, zoonoses/AMR/TIAC, additifs/arômes, consommation, limites légales, catalogues | Inventaire + croisement IFS (`inventory.py`, `ifs_coverage.csv`) | ✅ Implémenté |
| Données d'occurrence EFSA (SSD2, extraits DWH) | Fichiers déposés sur Zenodo (référencés dans `files.csv`) | Occurrences chimiques/biologiques par produit (FoodEx2), pays, année | Analyse de risque quantitative par scope | 🔶 Inventoriées, structuration à venir |
| OpenFoodTox | Zenodo / EFSA | Toxicologie des dangers chimiques (études, valeurs de référence) | Identification des dangers, support d'analyse de risque | 🔶 Inventoriée (domaine `openfoodtox`) |
| EU Menu / consommation alimentaire | Zenodo / EFSA | Données de consommation par produit/pays | Côté exposition des analyses de risque | 🔶 Inventoriée (domaine `consumption`) |
| FoodEx2 / catalogue MTX (EFSA) | Catalogue browser EFSA | Classification des aliments en hiérarchie (niveaux 1–7) + facettes | Référentiel de correspondance scopes IFS ↔ produits | 🔶 Hypothèses v1 dans `ifs_scopes.py`, à valider |
| Rapports annuels EFSA (zoonoses, AMR, VMPR, pesticides) | Zenodo / EFSA Journal | Synthèses et données complémentaires des États membres | Contexte et séries temporelles | 🔶 Inventoriés via Zenodo |

## RASFF (DG SANTE, Commission européenne)

| Aspect | Détail |
|---|---|
| Portail public | RASFF Window — notifications publiques : alertes, notifications d'information, rejets aux frontières (pas de marques ni d'opérateurs : données commerciales exclues) |
| Connecteur existant | Déjà utilisé dans les dépôts Visitune `visipilot-veille-rappels` (`pipeline/connectors/rasff.py`) et `FOOD-SAFETY-HORIZON-SCAN` (`scrapers/eu_wide/rasff.py`) : POST sans authentification sur `https://webgate.ec.europa.eu/rasff-window/backend/public/notification/search/consolidated/en/` (en-têtes `Origin`/`Referer`/`X-Requested-With` requis). Réutilisé ici par `rasff_inventory.py` — aucune clé SANTE requise pour cet endpoint public |
| Champs obtenus (liste) | Référence, date de validation, sujet (texte libre, contient souvent le danger), classification, décision de risque, pays notifiant, pays d'origine, catégorie de produit, type de produit. ⚠️ Les dangers ne sont pas dans l'endpoint liste : ils exigent un appel détail par notification (amélioration future) |
| Correspondence IFS | Les catégories de produits RASFF ne sont ni FoodEx2 ni les scopes IFS : table `RASFF_CATEGORY_SCOPES` dans `rasff_inventory.py` (produits combinés : scope 7 ; aliments pour animaux → scope 11, approximation signalée) |
| Statut | ✅ Connecteur intégré (v2) : `data/rasff_notifications.csv` + statistiques `data/rasff_by_scope.csv` |
| Usage conjoint visé | Statistiques propres par scope × classification × année, en regard des données d'occurrence EFSA (signaux faibles RASFF vs occurrence/monitoring) |

Hors périmètre public : iRASFF / réseau AAC-FF (coopération administrative entre
autorités), non accessibles au public.

## Usages visés par audience

- **Industriels** : pour leur(s) scope(s) IFS, repérer les datasets d'occurrence
  disponibles, les dangers fréquemment notifiés en RASFF sur leur catégorie, et
  produire leurs tendances (comptages par danger/pays/année).
- **Consultants** : benchmarks multi-scopes, cartographie de sources pour des
  missions d'analyse de risque ou de due diligence fournisseur.
- **Auditeurs** : veille structurée sur les dangers émergents par scope (appui à
  l'analyse de dangers), sans valeur de preuve de certification en soi.

## Feuille de route

1. **v1** — inventaire EFSA/Zenodo structuré + couverture IFS.
2. **v2 (actuel)** — connecteur RASFF (réutilisation des connecteurs Visitune
   existants) + table de correspondance catégories RASFF → scopes IFS +
   statistiques RASFF par scope. Reste à enrichir : dangers via l'endpoint
   détail par notification.
3. **v3** — structuration des datasets d'occurrence sous-jacents (SSD2/FoodEx2)
   pour analyses de risque reproductibles par scope.
