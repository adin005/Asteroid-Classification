# Fragile Labels, Guaranteed Recall
### Orbit-Uncertainty Label Stability and Conformal Triage for Potentially Hazardous Asteroid (PHA) Classification, on a PHP + Angular + Python stack with CI/CD, Docker, AWS EC2 and Ansible

**Author:** Nida Sakina (232040) · BSSE Semester VII, DevOps Lab capstone
**Repository:** https://github.com/adin005/Asteroid-Classification
**Manuscript:** [`paper/Journal_Manuscript.pdf`](paper/Journal_Manuscript.pdf) (LaTeX source in [`paper/`](paper/), target journal: *IEEE Access*)

[![backend-ci](https://github.com/adin005/Asteroid-Classification/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/adin005/Asteroid-Classification/actions/workflows/backend-ci.yml)
[![frontend-ci](https://github.com/adin005/Asteroid-Classification/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/adin005/Asteroid-Classification/actions/workflows/frontend-ci.yml)
[![ml-service-ci](https://github.com/adin005/Asteroid-Classification/actions/workflows/ml-service-ci.yml/badge.svg)](https://github.com/adin005/Asteroid-Classification/actions/workflows/ml-service-ci.yml)
[![integration-e2e](https://github.com/adin005/Asteroid-Classification/actions/workflows/integration-e2e.yml/badge.svg)](https://github.com/adin005/Asteroid-Classification/actions/workflows/integration-e2e.yml)

---

## 1. Research contribution and dataset

### Problem
NASA calls an asteroid *potentially hazardous* when **MOID ≤ 0.05 AU and H ≤ 22**. ML papers on this
dataset, including our base paper, treat that flag as exact truth and also feed MOID and H to the model.
Two problems follow:

1. **Leakage:** the model can relearn the two-number rule, so near-perfect scores mean little.
2. **Label uncertainty:** MOID and H are *measurements* with error. Near the boundary, the label itself
   is uncertain, and no paper we found measures how uncertain.

### Baseline paper
B. B. J. Jacques (Boukar), *"Explainable Deep-Learning Based Potentially Hazardous Asteroids Classification
Using Graph Neural Networks,"* arXiv:2504.18605, 2025. It uses a k=5 kNN graph, 3×GCN + GAT layers and SMOTE,
and reports PHA precision 0.24, recall 0.78, F1 0.37.
Our reproduction is in [`research/asteroid_code.py`](research/asteroid_code.py), with results in
[`results/metrics_summary.csv`](results/metrics_summary.csv).

### Novel contribution (approved)
| # | Contribution | What is new |
|---|---|---|
| N1 | **Orbit-Uncertainty Label Stability (OULS)** | Uses each asteroid's *own* catalogued 1σ uncertainties (`sigma_e, sigma_q, sigma_i, sigma_om, sigma_w`, ignored by every PHA ML paper we found), our own vectorised MOID solver and Monte-Carlo resampling to compute **p_PHA = P(label holds)**. Labels with 0.05 < p < 0.95 are **fragile**. |
| N2 | **Uncertainty-aware soft-label training** | The classifier is trained on p_PHA instead of the hard flag. |
| N3 | **Mondrian conformal triage** | Each output is **HAZARDOUS / SAFE / FOLLOW-UP**, with a finite-sample bound: P(a true PHA is called SAFE) ≤ α. |
| N4 | **Leakage-aware benchmark** | Everything is repeated **without MOID and H**. |

> Novelty claim: our literature search (Dec 2026) found no ML work on PHA classification that estimates label
> stability from catalogued orbit uncertainty or applies conformal prediction. This is a search result,
> not proof that no such work exists.

### Dataset
NASA/JPL Small-Body Database (Kaggle export): 958,524 objects, of which **932,337** remain after cleaning,
with **2,066 PHAs (0.22%)**. The full CSV (456 MB) is too large for GitHub. The [`dataset/`](dataset/) folder
holds a documented 23k-row sample, the data dictionary and the preprocessing script.

### Key results (5 seeds, full catalogue, ≈186k test objects)

| Finding | Number |
|---|---|
| MOID solver vs JPL (30,051 objects) | median error **1.3e-4 AU**, 99.90% same side of 0.05 AU |
| Fragile labels (σ_H = 0.3) | **1,880**, including **362 of 2,066 catalogued PHAs (17.5%)** |
| Fragile from orbit uncertainty alone | 1,155 |
| Catalogue flag contradicts the PHA rule | 56 rows, **all within 0.3 mag of H = 22** |
| PR-AUC with MOID & H → without | **0.998 → 0.31** (leakage) |
| Conformal miss rate at α = 0.01 (full / leakage-free) | 0.05–0.39% / 0.77–1.02% |
| Fragile objects routed to FOLLOW-UP, hard → soft labels | 10% → **35%** (α=0.01), 23% → **69%** (α=0.05) |

Figures are in [`results/novelty/figures/`](results/novelty/figures/) and tables in [`results/novelty/`](results/novelty/).
To reproduce everything: `python research/uncertainty_conformal.py --data path/to/dataset.csv`
(about 30 min; `--quick` runs a 3-minute smoke test; `--reuse-mc` skips the Monte-Carlo).

---

## 2. Multi-technology architecture

```
 Browser ──HTTP:80──▶ frontend (nginx + Angular 22) ──/api proxy──▶ backend-php (Apache + PHP 8.4) ──REST──▶ ml-service (Flask/gunicorn)
                                                                     │  users, tokens, predictions,          │  /predict  : boosting + conformal triage
                                                                     │  catalogue (SQLite volume)            │  /stability: OULS Monte-Carlo (1024 samples)
                                                                     └──────────── Docker bridge network "asteroid-net" ──────────┘
```

| Tier | Folder | Tech | Responsibilities |
|---|---|---|---|
| Frontend | [`frontend/`](frontend/) | Angular 22, nginx | Catalogue + filters, asteroid detail with live OULS Monte-Carlo, triage form (full / leakage-free), sign in / register, history. Runtime API URL via `env.js`. |
| Backend (mandatory PHP) | [`backend-php/`](backend-php/) | PHP 8.4, Composer, PHPUnit, PHPStan L8 | REST API, registration/login (bcrypt + hashed bearer tokens), catalogue CRUD-read, input validation, persists every prediction, CORS, orchestrates the ML service |
| Research engine | [`ml-service/`](ml-service/) | Python 3.12, Flask, scikit-learn | Soft-label gradient boosting, Mondrian conformal triage, MOID solver, OULS Monte-Carlo. Internal only. |
| Research code | [`research/`](research/) | Python | Base-paper reproduction + novelty experiment |

### REST API (PHP, prefix `/api`)
| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | | DB + ML-service health, catalogue size |
| POST | `/auth/register`, `/auth/login` | | returns `{user, token}` |
| GET / POST | `/auth/me`, `/auth/logout` | Bearer | session |
| GET | `/asteroids?search=&status=fragile\|pha\|neo\|stable&page=&limit=` | | catalogue listing |
| GET | `/asteroids/{id}` | | details + orbital elements + p_PHA |
| POST | `/asteroids/{id}/stability` | | runs the OULS Monte-Carlo via ml-service |
| POST | `/predictions` | Bearer | validate → ml-service → store → return the result record |
| GET | `/predictions`, `/predictions/{id}` | Bearer | the user's own result history |
| GET | `/model-info` | | deployed model metadata |

**CORS.** Browser traffic is same-origin through the nginx `/api` reverse proxy. The PHP API also answers
cross-origin requests (preflight included) for the origins listed in `CORS_ALLOWED_ORIGINS`. Set
`API_BASE_URL=http://<host>:8080/api` to make the UI call PHP directly across origins.

---

## 3. Local and Docker Compose guide

### Prerequisites
Docker Desktop / Docker Engine with the Compose plugin. For non-Docker development you also need Node 22, PHP 8.4 + Composer and Python 3.12.

### One command
```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up -d --build
docker compose ps
```
Open http://localhost (or the `FRONTEND_PORT` you set). The PHP API is also published on http://localhost:8080/api/health.

Images get semantic tags: `adin005/asteroid-{frontend,backend-php,ml-service}:1.0.0` **and** `:latest`
(set `APP_VERSION` / `IMAGE_PREFIX` in `.env`). CI also publishes `ghcr.io/adin005/asteroid-*:v1.0.0 / latest / sha-*`.

### Environment variables (`.env`)
| Variable | Default | Used by |
|---|---|---|
| `APP_VERSION`, `IMAGE_PREFIX` | `1.0.0`, `adin005` | image tags |
| `FRONTEND_PORT`, `BACKEND_PORT` | `80`, `8080` | host ports |
| `ML_SERVICE_URL` | `http://ml-service:5000` | PHP → ML |
| `CORS_ALLOWED_ORIGINS` | `http://localhost,http://localhost:4200` | PHP CORS |
| `DB_DSN` | `sqlite:/var/www/data/app.sqlite` | PHP database (named volume) |
| `TOKEN_TTL_SECONDS` | `86400` | session lifetime |
| `API_BASE_URL` | `/api` | Angular runtime config |

### Running each tier without Docker
```bash
# ML service
cd ml-service && python -m venv .venv && .venv/Scripts/activate && pip install -r requirements-dev.txt && python app.py      # :5000
# PHP API
cd backend-php && composer install && ML_SERVICE_URL=http://localhost:5000 CATALOG_CSV=../dataset/catalog_seed.csv php -S localhost:8080 -t public
# Angular (proxies /api to :8080)
cd frontend && npm ci && npm start                                                                                             # :4200
```

### Tests
```bash
cd backend-php && composer lint && composer stan && composer test     # php -l, PHPStan L8, PHPUnit (28)
cd frontend && npm run lint && npm run typecheck && npm test           # ESLint, tsc, Vitest (15)
cd ml-service && pytest                                                # pytest (11)
pytest tests/e2e                                                       # E2E vs running stack (16)
```

---

## 4. Decoupled and combined CI/CD

| Pipeline | File | Trigger | Steps |
|---|---|---|---|
| 1 · PHP backend | [`backend-ci.yml`](.github/workflows/backend-ci.yml) | `backend-php/**` only | setup-php 8.4 → `composer validate` → `composer install` → `php -l` → PHPStan L8 → PHPUnit (JUnit) → archive build tarball → docker build |
| 2 · Angular frontend | [`frontend-ci.yml`](.github/workflows/frontend-ci.yml) | `frontend/**` only | setup-node 22 → `npm ci` → ESLint/angular-eslint → `tsc` → Vitest → production build → archive dist → docker build |
| (extra) ML service | [`ml-service-ci.yml`](.github/workflows/ml-service-ci.yml) | `ml-service/**` only | pytest |
| 3 · Combined E2E gate | [`integration-e2e.yml`](.github/workflows/integration-e2e.yml) | push/PR to `main`, `develop` | `docker compose up -d --build --wait` → 16 E2E tests + curl smoke → evidence artefacts → **`publish-images` and `deploy-ec2` declare `needs: e2e`**, so any failed assertion blocks deployment |

**Failure isolation:** path filters keep each pipeline independent. A failing PHP test turns `backend-ci`
red without triggering, or affecting the status of, `frontend-ci`.

**Branching:** `main` (deployable) ← `develop` (integration) ← `feature/*`.

**Evidence (add screenshots after pushing):** put green-check screenshots of the four workflows in
`docs/screenshots/` and link them here:
`ci-backend.png`, `ci-frontend.png`, `ci-integration-e2e.png`.

---

## 5. AWS EC2 and Ansible proof of work

### EC2 provisioning
* **Console route:** launch an *Ubuntu Server 24.04 LTS* instance (t3.small, 20 GB gp3, IMDSv2 required)
  with a new key pair. Paste [`deploy/aws/user-data.sh`](deploy/aws/user-data.sh) into
  *Advanced → User data*. It installs Docker Engine, the Compose plugin and Ansible, clones this repo,
  writes `.env` with the instance's public IP in `CORS_ALLOWED_ORIGINS`, and runs `docker compose up -d --build`.
* **CLI route:** `bash deploy/aws/provision-ec2.sh` (key pair, security group, AMI lookup and launch).
* **CD:** add repo secrets `EC2_HOST`, `EC2_USER` (`ubuntu`) and `EC2_SSH_KEY`. Each green push to `main`
  then redeploys over SSH after the E2E gate passes.

### Security group (least privilege)
| Type | Port | Source | Why |
|---|---|---|---|
| SSH | 22 | **your IP /32 only** | administration, CD |
| HTTP | 80 | 0.0.0.0/0 | web UI + `/api` through nginx |
| HTTPS | 443 | 0.0.0.0/0 | reserved for TLS (e.g. Caddy/Let's Encrypt) |
| *(optional)* | 8080 | your IP /32 | direct PHP API / CORS demo. Closed by default |

The ML service (5000) is never published. It is reachable only from PHP over `asteroid-net`.

### Live verification
```bash
bash deploy/aws/verify-live.sh <EC2-PUBLIC-IP>   # UI, PHP API, catalogue, register→predict, latency
```
| Item | Value |
|---|---|
| Instance | `t3.micro` (2 vCPU, 1 GiB + 2 GiB swap), Ubuntu Server 24.04 LTS, `ap-southeast-2` (Sydney), 20 GB gp3, IMDSv2 required |
| Public URL | http://13.236.162.219/ (health: http://13.236.162.219/api/health) |
| `/api/health` median latency | 0.62 s round trip (median of 11 requests from a remote client) |
| Screenshots | `docs/screenshots/ec2-instance.png`, `ec2-security-group.png`, `live-ui.png` |

### Ansible
[`ansible/inventory.ini`](ansible/inventory.ini) targets the three running containers through
`community.docker.docker`. [`ansible/install_monitoring.yml`](ansible/install_monitoring.yml) installs and
verifies **htop, curl and net-tools** in Debian and Alpine containers in one run, and it is idempotent:

```
run 1: asteroid-backend-php ok=6 changed=1 | asteroid-frontend ok=6 changed=1 | asteroid-ml-service ok=6 changed=1
run 2: asteroid-backend-php ok=5 changed=0 | asteroid-frontend ok=5 changed=0 | asteroid-ml-service ok=5 changed=0
```
The full terminal output is in [`ansible/logs/run1.txt`](ansible/logs/run1.txt) and
[`ansible/logs/run2.txt`](ansible/logs/run2.txt). Usage is in [`ansible/README.md`](ansible/README.md).

---

## 6. Research manuscript and citation
* PDF: [`paper/Journal_Manuscript.pdf`](paper/Journal_Manuscript.pdf) · source: [`paper/main.tex`](paper/main.tex), [`paper/refs.bib`](paper/refs.bib)
* Target journal: **IEEE Access** (IEEE, open access, ISSN 2169-3536). See [`paper/README.md`](paper/README.md)
  for moving the source into the official IEEE Access Overleaf template.
* Includes the required section *"System Architecture, DevOps Pipeline & Reproducibility"*.

```bibtex
@misc{sakina2026fragile,
  author = {Nida Sakina},
  title  = {Fragile Labels, Guaranteed Recall: Orbit-Uncertainty Label Stability and Conformal Triage
            for Potentially Hazardous Asteroid Classification},
  year   = {2026},
  note   = {Manuscript prepared for IEEE Access. https://github.com/adin005/Asteroid-Classification}
}
```

---

## Repository layout
```
├── backend-php/        PHP 8.4 API (Composer, PHPUnit, PHPStan, Dockerfile, .dockerignore)
├── ml-service/         Python inference microservice (Flask, models/*.joblib, pytest, Dockerfile)
├── frontend/           Angular 22 UI (ESLint, Vitest, Dockerfile, nginx config)
├── dataset/            data sample, data dictionary, preprocessing script
├── research/           base-paper reproduction + novelty experiment
├── results/            metrics and figures (base paper + novelty)
├── tests/e2e/          full-stack end-to-end tests
├── ansible/            inventory.ini, install_monitoring.yml, run logs
├── deploy/aws/         EC2 user-data, CLI provisioning, live verification
├── paper/              LaTeX manuscript, figures, compiled PDF
├── .github/workflows/  backend-ci, frontend-ci, ml-service-ci, integration-e2e (+ pages)
├── compose.yaml        single-command multi-container orchestration
└── .env.example        documented configuration template
```

*Research/teaching prototype. This is not an official impact-hazard assessment.*
