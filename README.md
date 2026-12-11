# 💳 Wallet - Service de gestion de portefeuille numérique

> Projet Python réalisé dans le cadre de la formation Python pour les débutants.

> Le but de ce projet est de mettre en pratique les éléments acquis tout au long
> du cours de développement avec le langage Python.

### 📚 Formateur : Arnaud ADJIMON F.

### 🏛️ Organisme : QAVAA INNOVATE

---

## 💡 Contexte du projet

**Wallet project** est une API REST qui simule les services d'un portefeuille
numérique. Elle permet de :

- créer un client et sécuriser son accès avec un token JWT ;
- ouvrir un compte bancaire numérique (courant ou épargne) dans une devise ;
- déposer et retirer de l'argent ;
- virer de l'argent entre deux comptes, avec conversion automatique de devise ;
- consulter l'historique des opérations dans une page HTML.

---

## 🛠 Stack technique

- **Backend :** Python 3.13+, FastAPI
- **Base de données :** SQLite (fichier local `wallet.db`)
- **Authentification :** JWT (token d'accès) + bcrypt (hashage des mots de passe)
- **Templates :** Jinja2 (page de relevé)
- **Appels externes :** `requests` vers l'API de taux de change
- **Tests :** `pytest` + `TestClient`

---

## 🚀 Fonctionnalités clés

### 1. Authentification sécurisée

- Inscription avec validation de l'email et du mot de passe (6 caractères minimum).
- Mot de passe hashé avec `bcrypt` avant stockage.
- Connexion qui renvoie un token JWT valable 60 minutes.
- Routes protégées : sans token valide, la réponse est `401`.

### 2. Gestion des comptes clients et bancaires (CRUD)

- **Création :** ouverture d'un compte courant ou épargne, avec une devise.
- **Lecture :** liste de mes comptes, détail d'un compte.
- **Mise à jour :** modification des informations du client.
- **Suppression :** suppression d'un compte.
- **Isolation :** un client ne peut jamais lire ou modifier le compte d'un autre
  client (`403`).

### 3. Opérations bancaires

- Dépôt et retrait avec validation du montant.
- Découvert autorisé sur le compte courant (valeur `OVERDRAFT_LIMIT`).
- Virement entre comptes, y compris entre deux devises différentes.
- Chaque opération écrit **deux choses** dans la même transaction SQL :
  le nouveau solde du compte et une ligne dans l'historique `transactions`.

### 4. Journalisation

Les opérations réussies et les opérations refusées sont écrites :

- dans la console ;
- dans le fichier `logs/wallet.log`.

---

## ⭐ Extension E2 - Plafonds et alertes

Deux règles de sécurité s'ajoutent aux règles métier :

| Règle | Configuration | Comportement |
|---|---|---|
| Plafond de retrait par jour | `DAILY_WITHDRAWAL_LIMIT` | si le total retiré aujourd'hui + le nouveau retrait dépasse le plafond : **refus HTTP 400** |
| Solde minimum | `MIN_BALANCE` | un compte épargne doit garder au moins ce solde : **refus HTTP 400** |

Un refus E2 ne modifie **pas** le solde et **ne crée pas** de transaction. En
revanche, une alerte est écrite dans le journal avec le mot-clé `ALERTE` :

```text
WARNING | repositories.account | ALERTE plafond journalier compte 11 : deja 150000.0 + demande 60000.0 > plafond 200000.0
WARNING | repositories.account | ALERTE solde minimum compte 12 : solde apres retrait 4000.0 < minimum 5000.0
```

> Le solde minimum s'applique aux comptes **épargne**. Les comptes **courants**
> conservent leur découvert autorisé (`OVERDRAFT_LIMIT`).

---

## ⚙️ Installation

### Pré-requis

- Python 3.13 ou plus récent
- Git

### 1. Cloner le projet

```bash
git clone https://github.com/GRACE15372/wallet-project.git
cd wallet-project
```

### 2. Créer et activer l'environnement virtuel

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 4. Créer le fichier `.env`

Copier le modèle :

```powershell
# Windows
Copy-Item .env.example .env
```

```bash
# Linux / macOS
cp .env.example .env
```

Puis générer une vraie clé secrète :

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Copier le résultat dans `SECRET_KEY` du fichier `.env`.

Variables disponibles :

| Variable | Rôle | Exemple |
|---|---|---|
| `SECRET_KEY` | clé de signature des tokens JWT | `c52ad6...` |
| `ALGORITHM` | algorithme JWT | `HS256` |
| `OVERDRAFT_LIMIT` | découvert autorisé d'un compte courant | `100.0` |
| `INTEREST_RATE` | taux utilisé pour calculer les intérêts d'épargne | `1.5` |
| `EXCHANGE_RATE_URL` | URL de l'API de taux de change | `https://open.er-api.com/v6/latest` |
| `DAILY_WITHDRAWAL_LIMIT` | plafond de retrait par jour (E2) | `200000.0` |
| `MIN_BALANCE` | solde minimum d'un compte épargne (E2) | `5000.0` |

### 5. Créer la base de données

La base `wallet.db` est créée automatiquement au démarrage de l'application.
On peut aussi la créer explicitement :

```bash
python init_db.py
```

Sortie attendue :

```text
Base wallet.db prete. Tables : accounts, transactions, users
```

---

## ▶️ Lancer l'application

### Méthode rapide (Windows, recommandée pour la démonstration)

```powershell
.\lancer_demo.ps1 -Reset
```

Le script arrête un éventuel ancien serveur, repart d'une base vide, crée le
client **Ariane** et ses trois comptes, puis affiche l'URL Swagger, le token et
l'URL du relevé. Si `.env` n'existe pas, il le crée à partir de `.env.example`.

Sans remise à zéro (on garde les comptes existants) :

```powershell
.\lancer_demo.ps1
```

### Ouvrir le relevé pendant la démonstration

```powershell
.\ouvrir_releve.ps1            # relevé du compte 2
.\ouvrir_releve.ps1 -Compte 1  # relevé du compte 1
```

Le script se connecte en Ariane, récupère un token frais et ouvre directement la
page du relevé dans le navigateur. Pratique quand on ne veut pas copier le token
à la main devant le jury. Option `-SansNavigateur` pour seulement afficher l'URL.

### Vérifier avant la démonstration

```powershell
.\verifier_demo.ps1
```

Ce contrôle ne modifie rien. Il vérifie : `.venv`, `8 passed`, le serveur, la
connexion d'Ariane, ses comptes, et si les tests E2 sont réalisables (solde
suffisant et quota du jour intact).

### Méthode manuelle

```bash
uvicorn main:app --reload
```

- API : `http://127.0.0.1:8000`
- Documentation Swagger : `http://127.0.0.1:8000/docs`
- Documentation ReDoc : `http://127.0.0.1:8000/redoc`

> Si le port 8000 est déjà occupé par un ancien processus, lancer
> `uvicorn main:app --port 8001` et ouvrir `http://127.0.0.1:8001/docs`.

---

## 🔌 Endpoints principaux

### Authentification (`/custom`)

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/custom/register` | créer un client |
| `POST` | `/custom/login` | se connecter (formulaire `username` + `password`) et récupérer un token |
| `GET` | `/custom/me` | consulter son profil |
| `PUT` | `/custom/update` | modifier son profil |

### Comptes (`/accounts`)

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/accounts/create` | ouvrir un compte |
| `GET` | `/accounts/all` | lister ses comptes |
| `GET` | `/accounts/{account_id}` | consulter un compte |
| `DELETE` | `/accounts/{account_id}` | supprimer un compte |
| `POST` | `/accounts/{account_id}/deposit` | déposer de l'argent |
| `POST` | `/accounts/{account_id}/withdraw` | retirer de l'argent |
| `POST` | `/accounts/transfer` | virer entre deux comptes |
| `GET` | `/accounts/{account_id}/statement` | page HTML du relevé (`?token=...`) |

### Change

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/exchange/{currency}` | taux de change depuis une devise |

---

## 🧱 Architecture du code

Le projet est découpé en couches pour que chaque fichier ait une seule
responsabilité :

| Dossier | Rôle |
|---|---|
| `routers/` | reçoit les requêtes HTTP et traduit les erreurs métier en codes HTTP |
| `repositories/` | lit et écrit dans SQLite |
| `models/` | formulaires Pydantic (`account.py`, `custom.py`) et classes métier (`domain.py`) |
| `dependencies/` | configuration, connexion SQLite, exceptions, journalisation |
| `services/` | appel de l'API de change + fichier de secours |
| `templates/` | page HTML du relevé |
| `tests/` | tests automatisés `pytest` |

Points importants à retenir :

- **Encapsulation :** le solde est protégé (`_solde`) et ne se modifie que par
  `deposer()` ou `retirer()`.
- **Héritage et polymorphisme :** `CompteCourant` et `CompteEpargne` héritent de
  `Compte` et redéfinissent `solde_minimum()`.
- **Composition :** un `Client` possède une liste de `Compte`.
- **Exceptions métier :** `MontantInvalideError`, `SoldeInsuffisantError`,
  `PlafondDepasseError`, `SoldeMinimumError` sont traduites en HTTP `400`.
- **Transaction SQL atomique :** un virement écrit le débit, le crédit et les
  deux historiques ; en cas d'erreur, un `rollback` annule tout.
- **Secours hors ligne :** si l'API de change est indisponible, les taux sont
  lus dans `data/rates_fallback.json`.

---

## 🧪 Lancer les tests

```bash
python -m pytest -q
```

Résultat attendu :

```text
........
8 passed
```

Les tests utilisent une base SQLite temporaire (variable `WALLET_DB`), donc ils
ne touchent jamais à la base `wallet.db` de développement.

Couverture :

1. inscription, doublon d'email, connexion, mauvais mot de passe ;
2. dépôt et retrait avec vérification de l'historique ;
3. montants invalides et solde insuffisant ;
4. isolation entre deux clients (`401` / `403`) ;
5. virement multi-devises ;
6. plafond de retrait journalier (E2) ;
7. solde minimum sur compte épargne (E2) ;
8. page de relevé HTML.

---

## 📁 Structure du projet

```text
wallet-project/
├── main.py
├── init_db.py
├── lancer_demo.ps1
├── verifier_demo.ps1
├── ouvrir_releve.ps1
├── pytest.ini
├── requirements.txt
├── .env.example
├── data/
│   └── rates_fallback.json
├── dependencies/
│   ├── database.py
│   ├── exceptions.py
│   ├── helpers.py
│   └── logging_config.py
├── models/
│   ├── account.py
│   ├── custom.py
│   └── domain.py
├── repositories/
│   └── account.py
├── routers/
│   ├── account.py
│   └── custom.py
├── services/
│   └── exchange.py
├── templates/
│   └── releve.html
└── tests/
    ├── conftest.py
    └── test_wallet.py
```

---

## 🔗 Dépôt GitHub

- Projet : [GRACE15372/wallet-project](https://github.com/GRACE15372/wallet-project)
- Projet d'origine : [arnaud2210/wallet-project](https://github.com/arnaud2210/wallet-project)
