# ETL v1.3 Design Notes

## Purpose
v1.3 converts the validated v1.2 intermediate normalization layer into a substantially more relational engineering model while preserving complete source lineage and avoiding silent engineering inference.

## Core rule
The source workbook remains authoritative for v12.7. Semantic records are created only from explicit source fields, explicit IDs/ranges, source-named columns, or deterministic typed links.

## Source vs semantic provenance
- `SOURCE`: directly copied source field values.
- `SOURCE_FLAG`: relationship produced from an explicit Yes/No source field.
- `SOURCE_CONTEXT`: source test/context values moved into a typed relation.
- `SOURCE_RELATION`: one-to-one semantic representation of a source relationship row.
- `SOURCE_AGGREGATE`: one semantic object assembled from explicitly named fields on one source row.
- `DERIVED_EXPLICIT_ID`: relationship from explicit CFG/LRP/SIG/TS identifiers present in source text.
- `DERIVED_TYPED_LINK`: deterministic typed relationship between two source-derived objects.
- `MODEL_SEED_FROM_SOURCE_COLUMNS`: controlled entity seeded directly from named source columns, not from inferred equipment.
- `SOURCE_SUMMARY_FOR_ROUNDTRIP`: source summary retained for parity even though the final UI should derive it.

## Important non-inferences
v1.3 does not:
- invent missing S7 ScenarioState records;
- turn prose into formal Requirements;
- fabricate VerificationExecution records;
- infer decisions from closed Open Items;
- silently standardize transition business identifiers;
- silently backfill missing transition metadata;
- parse free-form resource prose into resource relationships unless the relationship is represented by an explicit source flag/ID.

## Transition model
`State Machine Test Case ID` remains the source field name/meaning. `transition_uid` is the separate technical key. v1.3 adds `source_identifier_family` only as a deterministic classification of the literal prefix.

## S7 model
A transition may target the global StateDefinition S7 without a scenario-specific ScenarioState. `target_resolution=GLOBAL_STATE_ONLY` remains the correct representation for the 391 audited source cases.

## Requirements
The Requirement table remains empty. Creating formal requirements from narrative Design Basis, standards notes, scenario logic, or assumptions requires engineering review and deliberate requirement authoring.
