-- Enable pgvector on first database startup; domain tables belong to feature 002-schema.
CREATE EXTENSION IF NOT EXISTS vector;
