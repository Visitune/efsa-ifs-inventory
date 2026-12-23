# EFSA × IFS Food v8 — inventaire structuré des données

Inventaire structuré (CSV) des enregistrements de la communauté **EFSA Knowledge Junction**
sur Zenodo, classés par domaine de données et croisés avec les **11 product scopes IFS Food v8**
(Annexe 3). Pensé comme source de données réutilisable par des applications clientes :
les CSV versionnés dans `data/` sont le produit ; les scripts servent à les régénérer.

**Publics visés** : industriels, consultants et auditeurs de l'agroalimentaire.
**Usages** : identifier les données sous-jacentes pertinentes pour un produit ou un scope,
faire sa propre analyse de risque, produire ses propres statistiques.
Les données sont produites conjointement avec les notifications **RASFF** (alertes alimentaires UE).
Catalogue des sources explorées : [docs/SOURCES.md](docs/SOURCES.md).

## Données publiées (`data/`)

| Fichier | Contenu |
|---|---|
| `data/records.csv` | 1 ligne / enregistrement : DOI, titre, date, **licence**, domaine(s), pays (titre + source), nombre et taille des fichiers, **résumé, mots-clés, sujets, notes, groupes alimentaires** |
| `data/files.csv` | 1 ligne / fichier : nom, taille, checksum, URL de téléchargement |
| `data/ifs_coverage.csv` | Croisement scope IFS × domaine EFSA : nombre d'enregistrements, Go |
| `data/summary.md` | Synthèse par domaine et par licence, dont les enregistrements **sans licence renseignée** |
| `data/rasff_notifications.csv` | Notifications RASFF (alertes UE) avec scope IFS déduit de la catégorie de produit |
| `data/rasff_by_scope.csv` | Statistiques RASFF : notifications par scope × année × classification |
| `data/raw/`, `data/rasff_raw/` | Réponses JSON brutes Zenodo / RASFF (non versionnées, régénérables) |

Schéma complet des colonnes : [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

## Régénérer l'inventaire

Aucune dépendance externe (Python 3.9+, bibliothèque standard uniquement).

```bash
python3 inventory.py --out data --from-year 2015 --to-year 2026 --email vous@exemple.eu
# régénération hors ligne depuis les réponses JSON déjà téléchargées (data/raw) :
python3 inventory.py --out data --from-raw data/raw
# optionnel : export ZENODO_TOKEN=... pour des limites plus souples
python3 rasff_inventory.py --out data --from-year 2015 --email vous@exemple.eu
python3 -m unittest test_offline -v   # tests hors ligne
```

Le script fait une requête par année de publication (plafond Zenodo ~10 000 résultats/requête,
taille de page maximale acceptée : 25).

## Les 11 product scopes IFS Food v8 (Annexe 3, intitulés anglais officiels)

1. Red and white meat, poultry and meat products · 2. Fish and fish products ·
3. Egg and egg products · 4. Dairy products · 5. Fruit and vegetables ·
6. Grain products, cereals, industrial bakery and pastry, confectionary, snacks ·
7. Combined products · 8. Beverages · 9. Oils and fats ·
10. Dry goods, other ingredients and supplements · 11. Pet food

Correspondances scope → domaines EFSA et scope → groupes FoodEx2 : voir `ifs_scopes.py`.

## Limites connues (à lire avant exploitation)

- La correspondance scope → domaines de données et scope → groupes FoodEx2 est une
  **hypothèse de départ**, confirmée ni par l'EFSA ni par l'IFS. À valider contre le
  catalogue FoodEx2/MTX et votre propre analyse de dangers.
- Le domaine principal (`domain`) est déduit du titre et du début de description par motifs :
  sur 2015–2026, 1 382/2 390 enregistrements (58 %) tombent en `other` (santé animale, nutrition,
  etc., hors des domaines d'occurrence) et sont exclus de `ifs_coverage.csv`. La colonne
  `domains` donne tous les domaines détectés (multi-labels) dans le titre, le résumé, les
  mots-clés, les sujets et les notes ; il reste 1 028 enregistrements sans autre domaine.
- Le pays déclarant (`reporting_country`) reste déduit du titre avec un garde-fou (un titre entier
  n'est plus pris pour un pays) ; la colonne `source_country` lit le pays dans les notes Zenodo
  (2 236/2 390 renseignés, ex. `DE; PDF; …`).
- Les colonnes `food_groups` (groupes alimentaires inspirés de FoodEx2 / IFS, 1 048
  enregistrements classés), `domains` et le rattachement des références `other` aux scopes restent
  des **hypothèses heuristiques multi-labels**, pas une classification officielle EFSA ni FoodEx2.
- Scope 11 (pet food) : couverture EFSA partielle (alimentation animale) — à traiter à part.
- Scope 7 (combined products) : se décompose par ingrédient.
- RASFF : le connecteur réutilise l'endpoint public RASFF Window déjà employé dans
  les dépôts Visitune `visipilot-veille-rappels` et `FOOD-SAFETY-HORIZON-SCAN` ;
  les dangers ne sont pas dans l'endpoint liste (appel détail par notification à venir).
- Les enregistrements **sans licence** figurent dans `records.csv` et `summary.md` :
  ne pas les réutiliser commercialement sans vérification (licence par enregistrement).

## Application web — bibliographie & analyse de risque HACCP

Page statique autonome (`webapp/index.html`, thème sombre **VisiPilot** par défaut,
pleine largeur, version mobile simplifiée avec navigation des vues intégrée au contenu) qui interroge
les CSV du dépôt directement dans le navigateur :

- **Multi-scopes IFS Food v8** : tuiles cumulables (union) avec compteur RASFF qui suit les autres
  filtres, plus une tuile « Hors scopes IFS » (matériaux au contact, sous-produits…). Mobile : bandeau défilant.
- **Interface simple en deux temps** : on choisit d'abord la vue (Synthèse HACCP, Alertes RASFF,
  Bibliographie EFSA), puis on filtre dans **une seule barre** : recherche FR/EN commune aux trois vues
  (exclusion `-terme`), bouton « Scopes IFS » avec compteur, période + « Autres critères » RASFF, ou
  « Filtres EFSA » en Bibliographie. Pastilles supprimables et **état dans l'URL** (bouton « Copier le lien »).
- **Graphiques SVG cliquables** (un clic applique le filtre) : carte thermique dangers × années, pays
  d'origine, tendance mensuelle, saisonnalité, gravité, alertes vs rejets, matrice dangers × catégories,
  dangers émergents (12 mois vs 12 mois précédents, effectif minimal 10). Export SVG combiné.
- **Recherche bilingue FR / EN** sur les 3 modules : dictionnaire agroalimentaire intégré
  (matrices, pathogènes, mycotoxines, contaminants, allergènes, corps étrangers, pays et codes ISO)
  avec bandeau indiquant en direct la traduction FR → EN appliquée et rappel de l'usage de l'anglais
  pour les molécules très spécifiques (les bases sources EFSA & RASFF étant publiées en anglais).
- **Bibliographie EFSA** : recherche de datasets par scope IFS, domaine (multi-labels), mot-clé
  FR/EN, licence (statut ou licence précise), année de publication, type de ressource, accès
  Zenodo, présence de fichiers, groupe alimentaire, pays source et danger détecté, avec tri par
  pertinence (titre direct d'abord) et badge indiquant la raison du match sur chaque ligne.
  La recherche et la détection des dangers / scopes exploitent aussi le **résumé, les
  mots-clés/sujets, les notes et les noms de fichiers** (`files.csv`) exportés par `inventory.py`,
  avec affichage d'un extrait de résumé, des mots-clés et des fichiers sur chaque ligne.
  Le mode de recherche est réglable : « Auto » (direct, sinon dangers liés,
  sinon périmètre), « Direct + dangers liés » ou « Direct strict » (aucun repli, résultat vide
  explicite). Même sélecteur de mode sur la Synthèse HACCP, qui indique « 8 affichées sur N ».
  Dans l'application, les enregistrements du domaine `other` (exclus de `ifs_coverage.csv`) sont
  rattachés aux scopes par domaines multi-labels, groupes alimentaires et mots-clés des
  métadonnées (hypothèse indicative, sans modifier les CSV).
  Si la recherche ne trouve aucun titre EFSA direct (ex. ingrédient « pistache »), l'application
  affiche les références transversales du périmètre liées aux dangers associés (ex. aflatoxines,
  mycotoxines) avec un bandeau l'indiquant explicitement, ou à défaut les références du périmètre.
- **Matières premières** : une matière par ligne (FR/EN), origine facultative (`dattes : Tunisie`).
  Pour chaque matière : notifications RASFF de la période, part des graves, origines (rang de l'origine
  déclarée), et tableau des familles de dangers avec tendance 12 mois, **signal RASFF proposé**
  (fréquence × part de graves, indicateur de veille et non évaluation du risque) et **référence
  réglementaire UE** (EUR-Lex). Export **Excel** (CSV `;`) avec colonnes vides pour l'évaluation,
  la décision CCP/oPRP/PRP et la mesure de maîtrise de l'équipe HACCP.
- **Détection des dangers RASFF** par mots-clés du sujet : substances actives de pesticides
  (suffixes -thrin, -conazole, -fos…), corps étrangers et nuisibles, allergènes « not declared »,
  autres microbes (entérobactéries, Cronobacter…) et OGM non autorisés.
- **Alertes RASFF** : tableau triable (date, sujet, gravité, origine), dangers détectés par ligne, fiche détail avec notifications proches, export CSV.
- **Analyse de risque HACCP** : pour un scope donné, rapport Markdown télécopiable/téléchargeable
  croisant signaux RASFF (dangers détectés par mots-clés, répartitions), bibliographie EFSA
  associée (DOI, licences) et limites d'usage - en appui à l'identification des dangers du
  plan HACCP. Un **guide d'utilisation** (modal, affiché à la première visite) reste accessible
  via le bouton « Guide ».
- Logo discret et lien vers [visipilot.com](https://visipilot.com).

En local : `python3 -m http.server` à la racine du dépôt, puis ouvrir
`http://localhost:8000/webapp/`. En ligne : GitHub Pages du dépôt (branche `main`, racine).

## Licence

- Code : MIT (voir [LICENSE](LICENSE)).
- Données : métadonnées Zenodo/EFSA, majoritairement CC-BY-4.0 — vérifier la colonne
  `licence` de chaque enregistrement avant réutilisation.
