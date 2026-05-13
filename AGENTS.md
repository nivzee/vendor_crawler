# AGENTS.md

## Project

This project is a procurement operating system for hospitality purchasing.

Core goals:
- quotation normalization
- semantic item resolution
- vendor item mapping
- procurement intelligence
- review workflow
- normalized quotation layer

## Stack

- Python 3.12
- PostgreSQL
- SQLAlchemy
- Streamlit
- Pandas

## Database

Main schemas:
- core
- raw
- staging

Important tables:
- core.items
- core.vendor_items
- core.item_vendor_mappings
- core.rfq_quote_lines
- core.normalized_quote_lines
- core.review_tasks
- core.mapping_knowledge
- core.quotation_import_profiles

## Key Concepts

core.items
= internal procurement item master

core.vendor_items
= actual vendor products from quotations

item_vendor_mappings
= semantic relationship between internal items and vendor products

quotation_import_profiles
= learned schema profiles for each vendor quotation format

## Current Direction

We are building:
- semantic procurement engine
- quotation normalization engine
- self-learning mapping workflow

Priority:
1. deterministic normalization
2. semantic matching
3. AI fallback only for unresolved items

Avoid:
- hardcoded vendor logic
- vendor-specific import scripts
- direct fuzzy auto-approval

## Coding Rules

- prefer generic reusable functions
- avoid duplicated SQL
- preserve procurement auditability
- unresolved item is safer than wrong auto-match

## Important Scripts

038_detect_quotation_profile.py
039_save_quotation_profile.py
040_import_quotation_with_profile.py
041_validate_quotation_import.py
042_canonicalize_product_text.py
