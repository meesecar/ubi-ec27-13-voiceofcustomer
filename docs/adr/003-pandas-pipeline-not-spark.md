# ADR-003: Use `pandas` + Parquet Locally Instead of Apache Spark / Delta Lake

- **Status**: Accepted
- **Date**: 2026-12-30
- **Feature**: `003-pipeline` (supports `AC-01`, `AC-03`, `AC-07`)

## Context

VoiceOfCustomer loads ~100,000+ public US CFPB complaint rows across 3 products (`Credit card`, `Mortgage`, `Checking or savings account`), cleans them through a bronze → silver → gold medallion layout, runs 5+ data quality checks with a strict gate before loading, and upserts them into PostgreSQL 16.

The pipeline must run from a single command on a standard **8 GB RAM laptop** (`AC-07`), require zero paid API keys or AWS services (`Constitution Principle III`), and remain simple enough to explain clearly in a live 15-minute demo.

## Options Considered

1. **`pandas` + `pyarrow` writing local CSV/Parquet files (`pipelines/data/{bronze,silver,gold}`)**
   - Pros: Small footprint (100k–250k complaint rows fit comfortably in ~100–300 MB RAM); instant startup with zero JVM or cluster setup; typed, compressed Parquet storage; fast offline `pytest` suite; straightforward Python code.
   - Cons: Single-machine memory ceiling (not suited for tens of millions of rows or multi-GB daily batches without moving to chunked/out-of-core processing).
2. **Apache Spark / PySpark + Delta Lake**
   - Pros: Built for distributed multi-node processing, multi-TB datasets, and ACID/time-travel data lakes.
   - Cons: Heavy JVM runtime (RAM pressure and slow startup on an 8 GB laptop), much larger container image, and steep debugging overhead for a 100k-row CSV workload.
3. **Cloud ETL (AWS Glue / Databricks / BigQuery)**
   - Pros: Managed elastic scaling.
   - Cons: Violates Constitution Principle III (no paid API keys or AWS required).

## Decision

Use **`pandas` + `pyarrow`** with local `pipelines/data/bronze`, `pipelines/data/silver`, and `pipelines/data/gold` folders. Keep file I/O behind clean module boundaries so storage remains swappable later without changing transformation logic. Do not add Spark or Delta Lake.

## Trade-offs & Consequences

- Fast, single-command medallion pipeline running in seconds on an 8 GB laptop and inside GitHub Actions CI.
- Clean offline unit tests against tiny CSV fixtures and easy demo walkthrough.
- Scale ceiling: if complaint volume later grows into tens of millions of rows exceeding single-node RAM, move to an out-of-core engine (e.g., DuckDB/Polars) or Spark and supersede this ADR explicitly.
