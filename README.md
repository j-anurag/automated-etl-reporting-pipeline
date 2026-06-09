# automated-etl-reporting-pipeline

This repository contains an end-to-end analytics pipeline that generates transactional raw retail data, validates it via business rules, transforms it into an optimized Dimension/Fact schema, loads it into a PostgreSQL relational model, and automatically generates high-fidelity Excel and PDF reports.

## Architecture & Tech Stack

```
[Raw CSV Generator] ──> [Business Rule Validation] ──> [Transform Dim/Fact]
                                                            │
[PDF Report] <── [PostgreSQL Reporting Views] <── [SQLAlchemy Load]
```

- **Data Processing**: Python, Pandas, Numpy, SQLAlchemy, Psycopg2
- **Database Model**: PostgreSQL 16 (4-Table Normalized Schema + Indexes + Auto-Generated Columns)
- **Reporting**: ReportLab (PDF), openpyxl & xlsxwriter (Excel), Matplotlib (Embedded Charts)
- **Automation**: GitHub Actions workflow running on a cron schedule

---

## Getting Started

### 1. Requirements & Database Setup
Spin up the local PostgreSQL database using docker-compose:
```bash
docker compose up -d
```

Copy the `.env.example` file to `.env` and adjust database credentials if necessary:
```bash
cp .env.example .env
```

Install the required Python packages:
```bash
pip install -r requirements.txt
```

### 2. Running the Pipeline
Run the full ingestion, validation, transform, load, and report generation pipeline:
```bash
python run_pipeline.py
```

Generated reports will be available in:
- `reports/output/Retail_Sales_KPI_Report.xlsx`
- `reports/output/Retail_Sales_KPI_Report.pdf`
