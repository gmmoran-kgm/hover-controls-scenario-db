# Microgrid Controls — Platform Pilot Plan
## v0.9

## Goal
Validate the v0.8 normalized data model and compare user workflow/administrative burden before committing to full migration.

## Representative pilot scope
- 20–30 scenarios
- 4–6 configurations
- relevant resources
- 5–8 logic patterns
- all 19 global state definitions
- ~150–250 scenario-state records
- ~150–250 transitions
- 30–50 signals
- all referenced parameters
- BMS-heavy scenarios
- islanding / black-start scenarios
- BTM/FTM differentiated scenarios
- associated requirements, verification, standards, alarms, and open items

## Required demonstrations
1. Scenario detail page with all major relationships.
2. Add/edit ScenarioConfiguration and ScenarioResource.
3. Add signal to scenario and state.
4. Parameter impact query.
5. State-transition navigation.
6. Scenario → Requirement → Verification trace.
7. Standard Clause → Requirement → Scenario trace.
8. BMS interaction + signal + alarm/operator trace.
9. Orphan/invalid-reference rejection.
10. Excel Scenario Register export.
11. Dashboard/coverage view.
12. Audit/change-history demonstration.
13. User access control.
14. Migration reconciliation against source Excel.

## Acceptance criteria
- No substantive source data lost.
- Relationship counts reconcile.
- Business IDs preserved.
- Common user tasks take fewer steps than in Excel.
- Derived Excel view is recognizable and reviewable.
- At least one engineer other than the builder can use the pilot without database-specific training.
- Administration effort is documented.

## Suggested order
A. Finalize pilot scenario selection.
B. Build staging extraction from v12.7.
C. Build platform schema.
D. Load controlled/reference entities.
E. Load masters.
F. Load junctions.
G. Build Scenario Detail UI.
H. Build Excel-compatible flattened views.
I. Execute pilot acceptance tests.
J. Decide platform before full migration.
