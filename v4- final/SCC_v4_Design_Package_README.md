# SCC v4 Design Package — Read Me First

This package advances SCC from the v3.1 draft to a more complete customer-neutral global automotive logical design. It is intended for architecture and schema review only.

## Files
1. `SCC_Canonical_Data_Schema_v4.md` — canonical domain/entity catalogue, modelling rules, relationship catalogue, temporal/currency/security requirements and scenario mapping.
2. `SCC_Canonical_Data_Schema_v4_Explorer.html` — searchable interactive entity and relationship explorer with scenario coverage.
3. `SCC_Global_Automotive_Reference_Architecture_v4.md` — logical architecture, data ownership, runtime flow, deployment topology, security and sign-off gates.
4. `SCC_v4_Scenario_Coverage_and_Decision_Register.md` — scenario validation matrix, cross-cutting tests, decisions and sign-off checklist.

## Important caveats
- This is a logical schema, not executable PostgreSQL DDL.
- Table attributes are key logical attributes, not a complete physical column specification.
- Relationship catalogue is principal logical links, not a complete FK graph.
- Composite tenant-safe FKs, RLS, grants, append-only controls, partitioning, indexes and constraints must be designed and tested in physical modelling.
- No code development, database migration, live integration or live ingestion is authorized.
- ApexERP/ApexDMS/ApexQMS/ApexMail are fictional reference source providers; customer systems remain configurable.

## Suggested review order
1. Architecture v4
2. Canonical Data Schema v4 Markdown
3. Interactive Schema Explorer
4. Scenario Coverage and Decision Register

The next step after review is a structured design workshop to close open decisions and approve the logical model. Only then should the physical PostgreSQL schema and migration plan be produced.
