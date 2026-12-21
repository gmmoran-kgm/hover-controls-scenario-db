# Microgrid Controls — v0.8 Implementation Phasing

## MVP objective
Create a production-capable relational replacement for Excel v12.7 that can reproduce the major current views while enforcing referential integrity.

## MVP domains
- Scenario/configuration/resource backbone
- Logic patterns and state machine
- Signals/interfaces
- Timers/setpoints
- Placement
- BMS profile/interactions
- Alarm definitions
- Scenario-level operator actions
- Requirements
- Verification definitions and key traceability
- Standards/clauses
- Design basis
- Assumptions/open items
- Likelihood/severity/status vocabularies
- Source baseline metadata

## Phase 2
- detailed fallback/substitution chains
- configuration signal exceptions
- physical signal implementation/tag mapping
- parameter subcomponents
- state-specific parameter usage
- placement-specific transition overrides
- detailed BMS state-overlay links
- advanced alarm management
- operator-action links at state/transition/alarm/BMS levels
- verification executions/evidence
- detailed signal/parameter/BMS/alarm verification
- formal decision history
- explicit object-revision manifests where not supplied natively by platform

## Acceptance criteria before platform build
1. Every authoritative v12.7 field has a defined destination or an explicit derived-view rule.
2. Every current business ID has a preservation rule.
3. Junction-table relationships are defined for all list-like ID fields.
4. Source counts can be reconciled after migration.
5. MVP can regenerate the principal Excel views.
6. No source data is discarded before parity validation.
