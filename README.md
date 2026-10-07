# Cross Price

**Automated Product Price Comparison & Data Engineering Platform**

Cross Price is an end-to-end data engineering platform that automatically collects, cleans, matches, and analyzes product prices across multiple e-commerce stores, helping users find the best deals quickly and reliably.

---

## 📌 Project Overview

E-commerce prices change constantly and vary across stores. Cross Price solves this by scraping product data from multiple sources on a daily schedule, processing it through a layered data pipeline (Bronze → Silver → Gold), and presenting a clear, up-to-date price comparison through a web interface and API.

This project is built with a **Data Engineering-first** mindset: the website is only the final consumer layer, while the core of the project is an automated, scheduled data pipeline.

### Goals
- Automatically collect product prices from multiple e-commerce websites (currently: Amazon, Noon)
- Match the same product across different stores
- Track price history and detect price drops
- Ensure data quality through validation and quarantine of bad records
- Present results through a simple web interface and REST API

### Current Scope
- **Category:** Mobile phones (first phase — designed to be extendable to other categories later)
- **Sources:** Amazon, Noon

---

## 🚀 Features (Planned)

- [x] Project architecture & data contract defined
- [ ] Automated scraping (Amazon, Noon)
- [ ] Raw data ingestion into Data Lake (Bronze)
- [ ] Data cleaning & standardization (Silver)
- [ ] Product matching & deduplication (Silver)
- [ ] Data validation & quarantine
- [ ] Data Warehouse loading — Star Schema (Gold)
- [ ] Scheduled orchestration (Airflow DAG, daily run)
- [ ] REST API for price comparison data
- [ ] Web dashboard for browsing comparisons
- [ ] Price history tracking
- [ ] Pipeline monitoring & alerts

> Update this checklist as features are implemented.

---

## 🏗️ Architecture

Cross Price follows a **Medallion Architecture** (Bronze → Silver → Gold), split across two storage systems:

![Architecture Diagram](docs/architecture.png)

**Flow summary:**

1. **Sources** (Amazon, Noon) → scraped via **Selenium (Python)** → raw data held in-memory as JSON
2. **Data Lake — MinIO**
   - 🥉 **Bronze**: raw JSON, as-is
   - 🥈 **Silver**: after Cleaning → Validation → Matching, stored as Parquet
3. **Data Warehouse — SQL Server**
   - 🥇 **Gold**: Star Schema (`fact_price`, `dim_product`, `dim_platform`, `dim_date`)
4. **Serving API** (FastAPI) → **Website** (Frontend)

**Key principle:** Bronze and Silver (raw + cleaned data) live in **MinIO** (object storage), while only the final, business-ready Gold layer is loaded into **SQL Server** (the relational Data Warehouse). The whole pipeline is orchestrated by **Apache Airflow**, scheduled to run daily.

See `docs/architecture.png` and `docs/data_contract.md` for full details.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Scraping / Data Collection | Python + Selenium |
| Orchestration | Apache Airflow |
| Data Lake (Bronze/Silver) | MinIO (S3-compatible object storage) |
| File Formats | JSON (Bronze), Parquet (Silver) |
| Processing | Python (Pandas) |
| Data Warehouse (Gold) | SQL Server — Star Schema |
| Backend / API | FastAPI |
| Frontend | HTML + CSS + JavaScript |
| Containerization | Docker & Docker Compose |
| Version Control | Git + GitHub |

---

## 📂 Project Structure

```
cross-price/
├── docker-compose.yml          # SQL Server + Airflow + MinIO
├── .env.example                 # Environment variable names (no secrets)
├── .gitignore
├── README.md
│
├── dags/                        # Airflow DAGs — orchestrates the full pipeline
│   └── mobile_pipeline_dag.py
│
├── scrapers/                    # Data collection (→ produces Bronze)
│   ├── amazon_scraper.py
│   └── noon_scraper.py
│
├── ingestion/                   # Uploads raw scraped data to MinIO (Bronze)
│   └── upload_to_minio.py
│
├── transform/                   # Cleaning, validation, matching (→ produces Silver)
│   ├── cleaning.py
│   ├── validation.py
│   └── product_matching.py
│
├── warehouse/                   # Star Schema + loaders (→ produces Gold)
│   ├── schema.sql
│   └── loaders/
│       └── load_to_sql_server.py
│
├── api/                         # FastAPI backend
│   └── main.py
│
├── frontend/                    # Web interface
│   ├── front.html
│   ├── front_cs.css
│   └── front_javasc.js
│
├── tests/                       # Unit tests
│   └── test_mini.py
│
└── docs/                        # Documentation
    ├── architecture.png
    ├── data_contract.md
    └── sprint_notes/
```

---

## ⚙️ Getting Started

### Prerequisites
- [Docker](https://www.docker.com/) & Docker Compose
- Git

### Installation
```bash
# Clone the repository
git clone https://github.com/<your-org>/cross-price.git
cd cross-price

# Create your local environment file, then fill in your own local credentials inside .env
cp .env.example .env

# After that, make sure to have uv installed and run the following command to automatically setup python's virtual environment
uv sync
```

### Running the Project
```bash
# Start all services (SQL Server, Airflow, MinIO)
docker compose up

# MinIO Console:      http://localhost:9001
# Airflow Webserver:  http://localhost:8080
# SQL Server:         localhost:1433
```

> ⚠️ Each team member runs their own local environment — the database and MinIO data are **not shared** between machines during development. Only the code and schema (via Git) are shared. A shared deployment environment will be set up before final submission.

---

## 👥 Team

| Name | Role |
|---|---|
| Ali Saad | Team Leader |
| Ibrahim Alaa | Team Member |
| George Bassem | Team Member |
| Anas Mahmoud | Team Member |
| Ahmed Hani | Team Member |

---

## 🗺️ Roadmap (Agile — 10-day Sprints)

Project timeline: **27/9/2026 → 25/11/2026**

- [x] Sprint 1 — Environment setup, repo structure, data contract, initial scraping tests
- [ ] Sprint 2 — Full ingestion pipeline (scrapers + Airflow DAG) into Bronze layer
- [ ] Sprint 3 — Cleaning, validation, quarantine, unit tests (Silver layer)
- [ ] Sprint 4 — Product matching + Data Warehouse loading (Gold layer)
- [ ] Sprint 5 — API + Frontend + Price history (Serving layer)
- [ ] Sprint 6 — Monitoring, dashboard, bug fixing, documentation, final demo

See `docs/sprint_notes/` for detailed sprint logs.

---

## 🤝 Contributing

- **Branches:** `main` (stable) · `dev` (integration) · `feature/*` (individual work)
- No direct pushes to `main` or `dev` — all changes go through Pull Requests with at least one review
- **Definition of Done:** runs inside Docker, reviewed, documented, and merged

---

## 📄 License

TBD

---

## 📬 Contact

For questions about this project, reach out to the team lead, **Ali Saad**, or any team member listed above.
