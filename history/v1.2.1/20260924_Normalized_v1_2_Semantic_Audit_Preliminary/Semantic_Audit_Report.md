# Preliminary Semantic Audit — v1.2 Full Normalized Outputs

## Scope
This audit reviews the uploaded `02_normalized.zip` from the full 597-scenario ETL run.

It is a **semantic/relational audit of the normalized outputs themselves**. It is not yet the final source-to-target coverage audit because the matching `01_source_truth` package was not included in this upload.

## Overall assessment
The current v1.2 normalized output is a strong **intermediate normalization layer**, but it is **not yet the final logical database model**.

The good news:
- current keys are clean and unique;
- current foreign-key references resolve;
- the 597-scenario core is structurally coherent;
- ScenarioConfiguration and Verification configuration coverage reconcile exactly;
- the S7 source gap is represented without fabricated state rows.

The remaining work is primarily semantic normalization, source-field coverage, and promotion of deferred first-class entities.

## Key quantitative observations

### Current tables
- Scenario: 597
- Configuration: 30
- Logic Pattern: 23
- Scenario Configuration: 11,672
- Scenario Logic Pattern: 1,734
- Scenario Parameter: 2,474
- Scenario State: 5,048
- Scenario Transition: 4,782
- Transition Parameter: 8,105
- Scenario Signal: 52,057
- Signal: 157
- Parameter: 56
- Verification Source: 11,672
- Standards Crosswalk Source: 26
- Assumptions/Open Items Source: 61
- Requirement: 0

### Referential integrity
All checked relationship references resolve to their current master tables. No orphan CFG/LRP/state/signal/parameter/transition references were found.

### S7 transition targets
- 4,391 transition targets resolve to a scenario-specific ScenarioState.
- 391 transition targets are `GLOBAL_STATE_ONLY`.
- All transition FROM states resolve.
This supports allowing a transition to target a global StateDefinition without manufacturing a ScenarioState record.

### ScenarioSignal duplication
Across all 52,057 ScenarioSignal rows:
- `source_system`: 100% identical to Signal master
- `destination_system`: 100% identical
- `hardware_software_type`: 100% identical
- `interface_type`: 100% identical
- `failure_behavior`: 100% identical
- `update_rate`: 100% different from Signal master (therefore scenario-specific)
- `required_resource_interface`: differs in 164 rows

This gives us a clean normalization rule: canonical interface metadata belongs on Signal; scenario-specific update rate and explicit resource-interface overrides remain on ScenarioSignal.

### Verification title inconsistencies
64 Verification rows have a title different from the Scenario master, concentrated in four scenarios:
- MG-SCN-163: `Wind turbine generator converter fault` vs `Generator converter fault`
- MG-SCN-164: `Wind turbine generator temperature high` vs `Generator temperature high`
- MG-SCN-165: `Wind turbine generator temperature trip` vs `Generator temperature trip`
- MG-SCN-596: capitalization difference in `Genset/genset`

This is an example of why titles should be canonical on Scenario and generated into verification views rather than independently maintained.

### Transition metadata / identifier families
The `state_machine_test_case_id` field is unique across all 4,782 rows, but uses three source naming families:
- 4,573 `TR-MMS-*`
- 145 `TC-STM-*`
- 64 `TR-MG-SCN-*`

The same 145 legacy-type transition rows are associated with a block of blank later-added transition metadata across 22 scenarios. This should be confirmed against source truth before any source backfill decision.

## Highest-priority model work before database loading
1. Complete source-to-target field coverage audit using `01_source_truth`.
2. Normalize state/transition/signal configuration applicability instead of retaining comma-separated raw lists.
3. Implement first-class Resource / ConfigurationResource / ScenarioResource / ResourceAction entities.
4. Implement BMSInteraction, Alarm, OperatorAction, and Placement entities.
5. Normalize VerificationCase and its typed traceability/context relationships.
6. Populate or formally defer Requirement.
7. Normalize Standard/StandardClause and governance entities.
8. Remove duplicated master attributes from ScenarioSignal while preserving explicit overrides.
9. Resolve controlled-vocabulary variants and define canonical lookup values.
10. Freeze Logical Model v1.0 only after the above review.

## Next input needed
Please provide the matching:

`output\full_register_v1_2\01_source_truth\`

folder as a ZIP.

With that package, the next audit can prove **every source field** is either:
- stored canonically,
- converted to a normalized relationship,
- represented by a controlled lookup,
- retained as lineage/raw source,
- intentionally deferred,
- or generated as a derived view.

That is the gate I recommend before producing the production PostgreSQL/Dataverse physical schema.
