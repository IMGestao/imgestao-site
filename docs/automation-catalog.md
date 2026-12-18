# Automation catalog

Observed 2026-12-18. Inventory of filenames on main and PR 75 snapshot; not a complete cross-branch audit. Status: definition observed unless explicitly stated. Never infer enabled state or successful runs from a filename. Inspect live YAML before use.

## Verified definitions on main

| Workflow | Trigger / guard | Purpose and constraints |
| --- | --- | --- |
| ci.yml | PR to main; push to main | Node 22, npm ci, lint, build, output checks; read-only |
| institution-registration.yml | manual; resolver or historical academic branch | institutions, max_calls, create_pr; optional proposal PR; API credentials required |
| openalex-collection.yml | manual; historical academic branch only | bounded dates, rows 25/50/100, max_calls 1/3/5; temporary artifacts, checkpoint on partial result |

## PR 75 snapshot inventory

All paths below are under .github/workflows at SHA a12621584e0964d10b5d45fd21944cafc279dad7. Names indicate candidate routing only; inspect each definition before dispatch.

| Area | Existing workflow filenames |
| --- | --- |
| Academic collection | institution-registration.yml, international-pilot.yml, openalex-annual-calendar.yml, openalex-collection.yml |
| Academic processing | academic-beta03.yml, academic-gold-dropbox.yml, academic-gold-persist.yml, academic-gold-poc.yml, academic-macroareas.yml, academic-package-benchmark.yml, academic-package-replacement.yml, academic-parquet-monthly.yml, academic-parquet-poc.yml, academic-sqlite-recovery.yml, academic-topic-discovery.yml, persist-academic-audit-dropbox.yml |
| Academic validation | academic-observatory-validation.yml, annual-classification-validation.yml, observatorio-institution-filter.yml |
| Market | afp-display.yml, market-architecture-smoke.yml, market-bigquery-wif.yml, market-discovery-poc.yml, market-qualification.yml, market-qualification-v2.yml, market-qualification-v3.yml, market-r2-cutover.yml |
| Integration and UI | baseline-integrated-tests.yml, beta04-deployed-verification.yml, ci.yml, knowledge-hub-tests.yml, observatorio-baseline-unificada.yml, observatorio-beta04-release.yml, observatorio-beta04.yml, observatorio-preview-smoke.yml, observatorio-preview.yml, observatorio-strategic-monthly.yml |
| Quality and access | observatorio-data-quality.yml, dropbox-app-access-probe.yml, dropbox-credentials.yml |

40 filenames observed. Academic Topic Discovery definition uses a branch/path-specific push trigger and private package processing; do not rerun via trigger modification. Data quality definition targets PRs to the unified baseline and pushes to the quality branch. Its fetched YAML contains literal backslash-n sequences in the added topic-discovery step; verify syntax and CI in PR 75 before relying on it. No repair or run was performed as part of this documentation change.

## Execution checklist

For each selected workflow record: exact ref/SHA, path, trigger and branch guard, inputs/defaults, permissions/environment, dependencies, estimated cost/quota, data destination, side effects, recovery/checkpoint, latest run and conclusion. Unknown values remain unknown until inspected. Do not copy secret values or private storage identifiers into public records.

Use existing CI for code checks. For BigQuery use bounded dry runs and byte limits; for API collection respect quotas and checkpoints; for R2/private storage verify destination and persistence before publication. Separate authentication, processing, persistence and deployment failures. Do not dispatch historical or superseded workflows without verifying the current contract.

## Maintenance

Update the catalog when workflows are added, removed, superseded or their operational contract changes. Link run evidence in the relevant PR or issue. Do not create a new workflow solely to duplicate an existing capability. A full inventory of triggers, costs, destinations and run history across divergent branches remains pending.
