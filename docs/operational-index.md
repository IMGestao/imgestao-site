# Operational knowledge and agent entry point

Snapshot: 2026-12-18. This index is not proof of deployment or authorization. Refresh live refs, PRs and runs before execution. Public repository: keep private data, credentials and storage identifiers out of documentation.

## Governance layers

Layer 1: ChatGPT project instructions define agent behavior, execution priority and communication in Brazilian Portuguese.
Layer 2: this repository defines technical state. Start with [AGENTS.md](../AGENTS.md) and [publication policy](fluxo-publicacao.md). These remain binding; this index does not authorize merge, production deployment or paid processing.

## Session startup

1. Read the current main AGENTS.md, publication policy and this index; inspect the target branch's corresponding instructions.
2. Fetch current branch SHAs, related PRs/issues and recent runs. Select the authorized base, not necessarily main. Check for overlapping work.
3. Locate existing scripts, contracts and workflow YAML at the exact target ref. Inspect triggers, inputs, branch guards, permissions, costs, destinations and side effects.
4. Prefer existing automation. Run only authorized operations; inspect actual jobs, logs and outputs. If dispatch is unavailable, do not bypass safeguards by changing triggers.
5. Record branch, SHA, PR, run, tests, data coverage, limitations and next action in the relevant PR/issue and update this index when baselines or operational contracts change.

## Current development map (observed refs, not deployment claims)

| Role | Ref / PR | Observed SHA |
| --- | --- | --- |
| Production source | main | b3300d86e5bb237899633c59e8777ee17686c773 |
| Unified integration base | feature/observatorio-baseline-unificada | ee20d3da388b25a9700f4e2cf95c81cee8ef05fa |
| Data quality | [PR 75](https://github.com/IMGestao/imgestao-site/pull/75), feature/observatorio-qualidade-dados | a12621584e0964d10b5d45fd21944cafc279dad7 |
| Academic historical baseline | [PR 21](https://github.com/IMGestao/imgestao-site/pull/21) | 0afce144541128f9e5007f9f249961a1b4cec0fb |
| Market engine historical branch | [PR 70](https://github.com/IMGestao/imgestao-site/pull/70) | 1d826d2b286d8e39e1981892505b2f49ebbc1f44 |

PR 75 targets the unified integration branch, not main. Its description reports 102,649 observed AFP URLs and 499 strategic matches across 24 monthly groups; individual URL provenance remains unverified. These are reported audit figures, not independently reprocessed here. Do not assume historical PRs should be merged: see [infrastructure consolidation](consolidacao-infraestrutura.md).

## Existing technical documentation

The following directories were observed on the PR 75 branch and unified base, not on main. Use the live authorized ref; the links below pin the inspected PR 75 snapshot for reproducibility.

- [Architecture and storage](https://github.com/IMGestao/imgestao-site/tree/a12621584e0964d10b5d45fd21944cafc279dad7/docs/architecture): target architecture, Cloudflare inventory, R2 cutover, storage abstraction.
- [Data model and contracts](https://github.com/IMGestao/imgestao-site/tree/a12621584e0964d10b5d45fd21944cafc279dad7/docs/data-model): publication schema, SQL, market corpus, catalog and BigQuery methodology. Historical corpus contracts may be superseded; verify against current implementation.
- [ETL](https://github.com/IMGestao/imgestao-site/tree/a12621584e0964d10b5d45fd21944cafc279dad7/docs/etl): OpenAlex collection, Silver and annual processing.
- [Integrations](https://github.com/IMGestao/imgestao-site/tree/a12621584e0964d10b5d45fd21944cafc279dad7/docs/integrations) and [taxonomy](https://github.com/IMGestao/imgestao-site/tree/a12621584e0964d10b5d45fd21944cafc279dad7/docs/taxonomy).

## Knowledge governance and data quality

See [Governança do Conhecimento e Qualidade de Dados do Observatório IM](governanca-conhecimento-qualidade.md). This cross-cutting mandate connects taxonomy, quality metrics, operational controls and existing PR 75 implementation; targets and technical acceptance remain pending. Consult it for all Observatório data changes.

## Automation routing

See [automation catalog](automation-catalog.md). Workflow presence is not proof of dispatchability, successful execution or active credentials.

## Business and data invariants

Observatório IM monitors observed academic and journalistic trends, not exhaustive editorial coverage. Preserve three strategic axes, 19 topics, Temas Estratégicos and Inteligência do Conhecimento, academic/market views and consistent indicators. General topic discovery must cover non-strategic content; strategic relevance is a separate classification. Preserve individual reference URLs, source identity and dates; deduplicate technical records, not legitimate publications across outlets. Keep raw/private datasets outside public GitHub; use existing BigQuery, R2 and academic storage with bounded, incremental processing. Validate counts, periods, coverage, classification and cross-page reconciliation.

## Next work and maintenance

- PR 75: verify individual AFP references against authorized private storage, reconcile counts and validate Market Topic Discovery. Inspect current code and CI first; this index does not authorize collection.
- Review historical branches for superseded workflows before consolidation; preserve evidence.
- Maintain a single entry point rather than duplicating technical contracts. Update this index and catalog in the PR that changes a baseline, workflow or contract. Record actual run evidence in the relevant PR/issue.
- Production remains subject to explicit approval and the publication policy.

## Integrated Development Roadmap

Consult [roadmap and PR consolidation audit](integrated-development-roadmap.md) before opening or integrating development PRs. Refresh comparisons and evidence; historical ancestry alone does not authorize closure.
