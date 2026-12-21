# Microgrid Controls Logical Model v1.0 — Physical Implementation Notes

## Platform-neutral requirements

- Enforce business identifier uniqueness.
- Use foreign keys for all active relationships.
- Retain provenance and source-row lineage.
- Enforce typed controlled vocabularies through lookup tables/Choices/check constraints as appropriate.
- Preserve the distinction between current working data, audit history, and released baselines.
- Do not make generated summaries authoritative.

## PostgreSQL guidance

- Use UUID primary keys for objects requiring technical identity; retain engineering codes under UNIQUE constraints.
- Use composite UNIQUE constraints for junction business keys.
- Use surrogate UUID PKs rather than nullable composite primary keys.
- Implement closed vocabularies with reference tables or constrained enums/checks; prefer reference tables for values expected to evolve.
- Use views/materialized views for workbook-style matrices and dashboard aggregates.
- Use JSONB only for genuinely semi-structured extension data, not as a substitute for modeled relationships.
- Implement baseline manifests as explicit `baseline` and `baseline_item` tables in the physical design.
- Audit can use append-only history/event tables or temporal patterns, but engineering release baselines remain separate.

## Dataverse guidance

- Use Dataverse GUIDs as primary keys and engineering identifiers as alternate keys.
- Use Choices only for stable, low-cardinality controlled vocabularies; use tables for evolving engineering vocabularies.
- Use N:N relationships or explicit junction tables where relationship attributes exist.
- Retain source lineage fields as columns.
- Use model-driven views/forms for engineering data entry and review.
- Native auditing supports change history but does not replace Baseline/BaselineItem engineering release semantics.

## Migration/load order

1. Controlled vocabularies / reference definitions
2. Resource, Configuration, Signal, Parameter, StateDefinition, LogicPattern, Standard
3. Scenario
4. Configuration/resource/capability/BMS profiles
5. Scenario control/resource/configuration/placement/BMS/alarm data
6. ScenarioState and ScenarioTransition
7. State/transition configuration, resource actions, overlays, BMS context, parameters
8. ScenarioSignalRelation and signal configuration
9. VerificationCase and verification contexts
10. Standards crosswalk
11. Governance / design basis / likelihood / arbitration / recovery
12. Requirements/Decisions only when reviewed/approved
13. Baseline manifest after load validation

## Load gate

No production load should be considered released until:
- source hash/baseline is identified;
- ETL acceptance is PASS;
- relational FK/uniqueness validation passes;
- generated parity views pass engineering review;
- a baseline/release record is created.
