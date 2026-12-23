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

## Operational audit: priority routes (2026-12-18)

Definitions inspected at the PR 75 SHA above unless otherwise stated. A branch/path push trigger is not a manual dispatch interface. Do not manufacture marker commits to bypass authorization. Timeouts are runtime limits, not cost estimates.

| Workflow | Trigger / branch | Dependencies and effects | Limits / recovery | Operational assessment |
| --- | --- | --- | --- | --- |
| market-bigquery-wif.yml | push, market-bigquery-hf-poc, specific marker | OIDC/GCP, BigQuery, private Dropbox/R2; discovery, AFP and references | 12 min; byte caps; weekly 1 GiB, November 5 GiB; inspect mode and remaining quota | partial success; reference extraction failed |
| market-r2-cutover.yml | push, market-bigquery-hf-poc, specific marker | S3 client, private R2; transfers audited snapshots | 5 min; configuration check and verification | definition inspected; run unverified |
| afp-display.yml | push, market-bigquery-hf-poc, AFP display script path | aggregate reconciliation | 5 min; validate counts | definition inspected; run unverified |
| market-qualification-v3.yml | push, market-bigquery-hf-poc, specific marker | Media Cloud, private R2; immutable qualification | 180 min; explicit mode, request/quota caps, input verification | definition inspected; run unverified |
| academic-topic-discovery.yml | push, fix/persist-academic-audit-dropbox, specific YAML path | private Dropbox, DuckDB, PyArrow | 45 min; package integrity and count checks | historical trigger; run unverified |
| observatorio-data-quality.yml | push quality branch; PR to unified baseline | Node/Python tests, audit and site build | 10 min; no external collection intended | blocked: failed run without jobs; suspected malformed YAML |
| baseline-integrated-tests.yml | push designated baseline/fix branches; PR to unified baseline | integrated regression tests | 20 min | successful run on unified baseline |
| ci.yml (main) | PR/push to main | Node 22, lint/build and output checks | 10 min | successful on initial PR 76 head |

### Execution evidence (commit-scoped, not exhaustive latest-per-workflow history)

- [50340811463](https://github.com/IMGestao/imgestao-site/actions/runs/50340811463): initial PR 76 head f0819e87; npm ci, lint, build and compiled output checks succeeded.
- [50331241738](https://github.com/IMGestao/imgestao-site/actions/runs/50331241738): PR 75 head push; failure, no jobs returned. Literal escaped newline in YAML is a suspected cause, not a confirmed server diagnostic.
- PR 75 head PR event: [50331250974](https://github.com/IMGestao/imgestao-site/actions/runs/50331250974), [50331250860](https://github.com/IMGestao/imgestao-site/actions/runs/50331250860), [50331250776](https://github.com/IMGestao/imgestao-site/actions/runs/50331250776) succeeded; these do not establish success of the dedicated quality workflow.
- [50201564272](https://github.com/IMGestao/imgestao-site/actions/runs/50201564272): historical market head 1d826d2b; authentication, bounded discovery, private persistence and AFP annual coverage steps succeeded; matched AFP display metadata extraction failed; artifact upload skipped. Root cause not verified; do not rerun paid processing blindly.
- Unified baseline head ee20d3da: [50325168556](https://github.com/IMGestao/imgestao-site/actions/runs/50325168556) and [50325168507](https://github.com/IMGestao/imgestao-site/actions/runs/50325168507) succeeded.

### Routing decisions and remaining audit

For quality work, repair and validate the dedicated PR 75 workflow before trusting its results. For AFP references, investigate the failed extraction step and existing private persistence before any new query. For market classification, inspect existing code in PR 75 before creating another pipeline. Preserve historical qualification versions until equivalence and supersession are verified. No dispatch, rerun, quota increase or private data access was performed during this audit.

The connector supports commit-scoped run retrieval and job inspection, but no workflow dispatch or repository-wide run listing action was discovered. The generic Actions workflow listing endpoint was previously rejected. Remaining filenames require individual contract inspection and historical run discovery; do not label them active or obsolete without evidence.
