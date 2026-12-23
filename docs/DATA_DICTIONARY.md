# Dictionnaire de données

Fichiers générés par `inventory.py` dans `data/`. Encodage UTF-8, séparateur virgule.

## `records.csv` — 1 ligne par enregistrement Zenodo

| Colonne | Description |
|---|---|
| `record_id` | Identifiant numérique Zenodo |
| `doi` | DOI de l'enregistrement |
| `title` | Titre |
| `published` | Date de publication (AAAA-MM-JJ) |
| `version` | Version déclarée, si présente |
| `resource_type` | Type de ressource déclaré par Zenodo |
| `licence` | Identifiant de licence (ex. `cc-by-4.0`) ; **vide = sans licence renseignée**, à traiter avant toute réutilisation |
| `access_right` | Droit d'accès déclaré par Zenodo |
| `domain` | Domaine déduit du titre (voir liste ci-dessous) |
| `reporting_country` | Pays déclarant déduit du titre (« Greek results from… ») ; vide sinon |
| `n_files` | Nombre de fichiers de l'enregistrement |
| `size_bytes` | Taille totale des fichiers (octets) |
| `url` | URL de la fiche Zenodo |
| `description` | Résumé Zenodo en texte brut (balises HTML retirées, espaces normalisés) |
| `keywords` | Mots-clés Zenodo, séparés par `; ` |
| `subjects` | Sujets GACS/Zenodo (`term`), séparés par `; ` |
| `notes` | Champ `notes` Zenodo en texte brut (pays source, format, contact) |
| `domains` | Domaines EFSA détectés en multi-labels (séparés par `;`, motifs dans titre + résumé + mots-clés + sujets + notes) ; `other` si aucun |
| `food_groups` | Groupes alimentaires heuristiques multi-labels inspirés FoodEx2 / IFS (séparés par `;`) : `meat`, `fish`, `eggs`, `dairy`, `fruit_vegetables`, `cereals`, `beverages`, `oils_fats`, `dry_goods_supplements`, `pet_food` |
| `source_country` | Pays source lu dans `notes` (code ISO-2 ou `EU`), vide sinon — distinct du pays déduit du titre |

> Les colonnes `description` à `source_country` sont **ajoutées en fin de schéma** (les 13
> premières colonnes gardent leur ordre). `domains`, `food_groups` et `source_country` sont des
> heuristiques indicatives, pas une classification officielle EFSA / FoodEx2.

Domaines possibles (`DOMAIN_RULES` dans `inventory.py`, premier motif gagnant,
titre d'abord puis début de description) :

`openfoodtox`, `legal_limits`, `pesticides`, `vmpr` (résidus de médicaments
vétérinaires), `zoonoses_amr_tiac`, `additives_flavourings`, `contaminants`,
`consumption`, `catalogues_tools`, `other`.

⚠️ Classification par motifs : une partie des enregistrements réels tombe en
`other` (santé animale, nutrition, communication…). Ces lignes sont présentes dans
`records.csv` mais absentes de `ifs_coverage.csv`.

## `files.csv` — 1 ligne par fichier

| Colonne | Description |
|---|---|
| `record_id`, `doi` | Rattachement à `records.csv` |
| `name` | Nom du fichier |
| `size` | Taille (octets) |
| `checksum` | Empreinte déclarée (ex. `md5:…`) |
| `url` | URL de téléchargement Zenodo |

## `ifs_coverage.csv` — croisement scope IFS × domaine EFSA

| Colonne | Description |
|---|---|
| `ifs_scope` | Numéro du product scope IFS Food v8 (1–11) |
| `ifs_label_fr` | Intitulé français de travail |
| `ifs_label_en` | Intitulé officiel anglais (IFS Food v8, Annexe 3) |
| `domain` | Domaine EFSA (cf. ci-dessus) |
| `cross_cutting` | `True` si domaine transversal (openfoodtox, consumption, legal_limits, catalogues_tools) : compte pour les 11 scopes |
| `n_records` | Nombre d'enregistrements |
| `size_gb` | Taille totale arrondie (Go décimaux) |

Un même enregistrement peut contribuer à plusieurs scopes (domaines transversaux,
produits combinés). La correspondance scope → domaines est une hypothèse de départ
non confirmée par l'EFSA ni l'IFS (voir `ifs_scopes.py`).

## `rasff_notifications.csv` — 1 ligne par notification RASFF (généré par `rasff_inventory.py`)

| Colonne | Description |
|---|---|
| `reference` | Référence publique (ex. `2026.11346`) |
| `notif_id` | Identifiant interne RASFF Window (URL de détail) |
| `date` | Date de validation EC (AAAA-MM-JJ) |
| `year` | Année de la date de validation |
| `subject` | Sujet libre (produit, danger souvent mentionné en texte) |
| `classification` | Type : alert / information / border rejection… |
| `risk_decision` | Décision de risque déclarée |
| `notifying_country` | Code ISO du pays notifiant |
| `origin_countries` | Codes ISO des pays d'origine, séparés par `;` |
| `product_category` | Catégorie de produit RASFF (texte brut de l'API) |
| `product_type` | food / feed / food contact materials… |
| `ifs_scopes` | Scope(s) IFS déduit(s) de la catégorie (`;`-séparés ; vide = non mappé, ex. matériaux en contact) |
| `url` | URL de la fiche RASFF Window |

## `rasff_by_scope.csv` — statistiques RASFF par scope IFS

| Colonne | Description |
|---|---|
| `ifs_scope`, `ifs_label_en` | Scope IFS Food v8 |
| `year`, `classification` | Année et type de notification |
| `n_notifications` | Nombre de notifications |

Attention : les catégories RASFF « aliments pour animaux » sont rattachées au
scope 11 (pet food) par approximation — l'alimentation animale dépasse le seul
pet food. Les dangers ne figurent pas dans l'endpoint liste : les collecter
exige un appel détail par notification (non implémenté).

## `summary.md`

Synthèse lisible générée à chaque run : totaux par domaine et par licence, et liste
des enregistrements sans licence renseignée (50 premiers).

## Stabilité pour les applications clientes

- Les noms de colonnes ci-dessus sont le contrat publié ; toute évolution doit être
  signalée ici et dans le README.
- Les régénérations complètes écrasent les CSV : comparer les volumes (lignes, Go)
  avant de déployer une mise à jour côté application.
