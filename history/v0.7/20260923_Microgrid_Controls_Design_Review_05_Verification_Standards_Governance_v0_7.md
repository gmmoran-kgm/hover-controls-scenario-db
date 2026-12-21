# Microgrid Controls Data Model — Design Review 05
## Verification + Standards + Design Basis + Assumptions/Open Items + Revision/Baseline Governance
### v0.7 — 2026-09-23

## Purpose
This review completes the remaining major logical-model domains from the v12.7 Microgrid Controls Scenario Register:
- verification and test traceability,
- standards and clause applicability,
- design basis and governing assumptions,
- open items and decisions,
- revision, release, and baseline governance.

The objective is to complete a platform-neutral logical model suitable for PostgreSQL, Dataverse, or another relational implementation.

---

## 1. Verification model

The current verification content is large enough that it should be treated as a first-class engineering domain, not as a set of attributes on Scenario.

### Proposed core entities

**VerificationCase**
- verification_case_id (PK)
- title
- objective
- verification_method_id (FK)
- procedure_reference
- preconditions
- expected_result
- pass_fail_criteria
- evidence_requirements
- owner_id (FK, optional)
- status_id (FK)
- lifecycle_stage_id (FK, optional)
- notes

**VerificationMethod**
Controlled vocabulary such as:
- Analysis
- Inspection
- Simulation
- SIL
- HIL
- FAT
- SAT
- Commissioning Test
- Field Demonstration
- Operational Monitoring

Fields:
- verification_method_id (PK)
- code
- name
- description

### Traceability junctions

Do not force every test to belong only to Scenario.

Use explicit junctions:
- ScenarioVerification
- ScenarioStateVerification
- ScenarioTransitionVerification
- SignalVerification
- ParameterVerification
- BMSInteractionVerification
- AlarmVerification
- RequirementVerification (future-ready)

Each relationship can carry:
- required / optional
- coverage_role
- configuration_id (optional)
- placement_type_id (optional)
- test_level
- notes

This allows one verification case to cover multiple engineering objects and one engineering object to require multiple verification cases.

### Recommended principle
Verification is a relationship to design objects, not a property of those objects.

---

## 2. Verification execution versus verification definition

A critical distinction should be introduced now:

**VerificationCase** = reusable test/analysis definition.

**VerificationExecution** = one actual execution of that case against a specific baseline/configuration/build.

Proposed:

**VerificationExecution**
- verification_execution_id (PK)
- verification_case_id (FK)
- baseline_id (FK)
- configuration_id (FK, optional)
- placement_type_id (FK, optional)
- execution_date
- executor
- result_status_id (FK)
- evidence_reference
- issue_reference
- notes

This prevents overwriting historical evidence when a test is rerun.

Example:
- VC-042 = "Verify island transition under loss of utility."
- VE-042-001 = execution against Baseline 12.7 / CFG-03.
- VE-042-002 = execution after logic revision / CFG-03.
- VE-042-003 = execution against CFG-07.

The same case definition persists while execution history accumulates.

---

## 3. Standards model

The current Standards Crosswalk should be normalized into three levels.

### Standard
Examples:
- IEEE 1547
- UL 1741
- NFPA 70
- IEC 61400 family

Fields:
- standard_id (PK)
- organization
- designation
- title
- edition
- publication_year
- status
- notes

### StandardClause
- standard_clause_id (PK)
- standard_id (FK)
- clause_reference
- clause_title
- requirement_summary
- applicability_notes
- source_reference

The system should avoid reproducing copyrighted standards text; the database stores references and concise engineering summaries.

### StandardApplicability
Use object-specific relationships:
- ScenarioStandard
- SignalStandard
- ParameterStandard
- VerificationStandard
- DesignBasisStandard
- RequirementStandard (future)

Each may include:
- applicability_type
- rationale
- compliance_status
- owner
- notes

This supports queries such as:
- which scenarios are affected by IEEE 1547 Clause X;
- which parameters implement a specific grid-code requirement;
- which verification cases provide evidence for a standard clause.

---

## 4. Design Basis model

The Design Basis tab contains governing engineering context that should be preserved separately from operational scenarios.

### Proposed entity: DesignBasisItem
- design_basis_id (PK)
- category_id (FK)
- title
- statement
- basis_type_id (FK)
- applicability_scope
- source_type
- source_reference
- rationale
- status_id (FK)
- owner_id (FK, optional)
- effective_date
- superseded_date
- notes

### Controlled DesignBasisType
Recommended types:
- Assumption
- Constraint
- Design Principle
- Architecture Rule
- Operating Philosophy
- Regulatory Basis
- Interface Basis
- Default Behavior
- Calculation Basis

### Relationships
- ScenarioDesignBasis
- ConfigurationDesignBasis
- ResourceDesignBasis
- ParameterDesignBasis
- StandardDesignBasis
- RequirementDesignBasis (future)

This is particularly useful for statements such as:
- BESS is the default grid-forming resource;
- resilience reserve takes priority over economics;
- MMS remains the intermediary between tertiary AI and DER/BMS controls;
- export is permitted unless constrained;
- BMS retains authority over building-side execution.

These are not merely scenario notes; they are governing design-basis rules used by many scenarios.

---

## 5. Assumptions and Open Items

The current `Assumptions & Open Items` tab should be split conceptually.

### Assumption
An accepted premise used by the current design.

Fields:
- assumption_id (PK)
- title
- statement
- category
- rationale
- owner
- status_id
- date_accepted
- review_due_date
- source_reference
- notes

Relations:
- ScenarioAssumption
- ConfigurationAssumption
- DesignBasisAssumption
- ParameterAssumption
- VerificationAssumption

### OpenItem
An unresolved engineering question, action, TBD, risk, or decision.

Fields:
- open_item_id (PK)
- item_type_id (FK)
- title
- description
- priority_id (FK)
- status_id (FK)
- owner_id (FK)
- date_opened
- target_date
- resolution
- resolution_date
- decision_id (FK, optional)
- notes

Recommended `OpenItemType` values:
- TBD
- Design Question
- Interface Question
- Verification Gap
- Standards Question
- Data Needed
- Vendor Input
- Decision Required
- Risk / Concern
- Action Item

### Context links
Use typed junctions:
- ScenarioOpenItem
- ConfigurationOpenItem
- SignalOpenItem
- ParameterOpenItem
- TransitionOpenItem
- VerificationOpenItem
- StandardOpenItem
- DesignBasisOpenItem

This makes open-item impact analysis possible without relying on text searches.

---

## 6. Decisions

I recommend adding a formal Decision entity even though the workbook does not currently require a dedicated Decision tab.

**Decision**
- decision_id (PK)
- title
- decision_statement
- rationale
- alternatives_considered
- decision_owner
- decision_date
- status
- supersedes_decision_id (FK, optional)
- source_reference
- notes

Relationships:
- OpenItemDecision
- DesignBasisDecision
- ScenarioDecision
- ParameterDecision

This is useful because many open items eventually become resolved engineering decisions. The database should preserve both the original question and the resulting decision.

---

## 7. Likelihood methodology

The Likelihood Methodology should remain reference data, not duplicated text on scenarios.

### LikelihoodMethodology
- likelihood_methodology_id (PK)
- name
- version
- description
- effective_date
- status

### LikelihoodLevel
- likelihood_level_id (PK)
- likelihood_methodology_id (FK)
- ordinal_value
- code
- label
- definition
- frequency_guidance
- notes

Scenario references `likelihood_level_id`.

If the methodology changes, historical baselines should continue pointing to the methodology/version used at the time rather than silently reinterpreting old scenario ratings.

---

## 8. Revision and baseline governance

Workbook version numbers such as v12.7 currently act as a coarse-grained baseline. The future database should support both:
1. object-level revisions; and
2. system-level released baselines.

### Baseline
- baseline_id (PK)
- baseline_name
- baseline_version
- description
- status
- created_at
- released_at
- released_by
- source_artifact_reference
- notes

Example:
- BL-0127 / Microgrid Controls Register v12.7

### BaselineItem
- baseline_id (PK/FK)
- object_type
- object_id
- object_revision_id

This creates a frozen manifest of exactly which revision of every object belongs to a release.

For a final implementation, `object_type/object_id` may be implemented through object-specific baseline junctions if strict relational FK integrity is required. The logical concept remains the same.

### ObjectRevision
A generic logical concept:
- object_revision_id (PK)
- object_type
- object_id
- revision_number
- change_summary
- changed_by
- changed_at
- change_reason
- approval_status
- supersedes_revision_id

Physical implementation options:
1. temporal/history tables per major entity;
2. audit/history framework supplied by Dataverse;
3. application-level revision tables;
4. event/change-log architecture.

The final physical approach should depend on the selected platform.

---

## 9. Status, ownership, and controlled references

Many current text fields should converge onto shared reference entities where appropriate.

Recommended common references:
- RecordStatus
- ResponsibleParty / Owner
- LifecycleStage
- PriorityLevel
- SeverityLevel
- LikelihoodLevel
- VerificationResultStatus
- ApprovalStatus

Avoid creating a separate status vocabulary for every table unless the lifecycle genuinely differs.

---

## 10. Requirement entity — now recommended

Earlier reviews kept Requirement as future-ready. After completing the standards and verification analysis, I now recommend including `Requirement` in the logical model before physical implementation.

### Requirement
- requirement_id (PK)
- requirement_type_id (FK)
- title
- requirement_statement
- rationale
- source_type
- source_reference
- parent_requirement_id (FK, optional)
- status_id (FK)
- owner_id (FK)
- verification_required
- notes

Relationships:
- ScenarioRequirement
- DesignBasisRequirement
- StandardRequirement
- RequirementVerification
- RequirementParameter
- RequirementSignal
- RequirementConfiguration

Reason:
A scenario states the operational situation. A requirement states what the system **shall** do. Verification should ultimately demonstrate requirements, even when requirements are derived from scenarios, design basis, or standards.

This gives the model a clean V-model traceability chain:

Design Basis / Standard
        ↓
    Requirement
        ↓
Scenario / Logic / State / Transition / Signal / Parameter
        ↓
 Verification Case
        ↓
Verification Execution / Evidence

---

## 11. Derived views and dashboards

The following should be database views or application queries:
- verification coverage by scenario/configuration;
- open verification gaps;
- standards coverage;
- open items by owner/status;
- scenarios with unresolved standards questions;
- design-basis items with no linked requirement/scenario;
- parameters affected by open standards issues;
- baseline change reports;
- scenario maturity/readiness indicators.

The existing Excel Dashboard becomes one or more views built from authoritative records.

---

## 12. Migration rules

1. Preserve v12.7 raw verification, standards, design-basis, likelihood, and open-item data in staging.
2. Create stable IDs where current rows do not already have explicit IDs.
3. Do not infer a requirement merely because text contains `shall`; requirement extraction must be reviewed.
4. Separate reusable VerificationCase definitions from future VerificationExecution records.
5. Normalize standard designation and clause references without copying protected full standard text.
6. Split accepted assumptions from unresolved open items.
7. Preserve workbook version v12.7 as the source baseline.
8. Create an initial Baseline manifest after migration validation.
9. Do not deprecate flattened source fields until generated views reproduce them accurately.

---

## 13. Decisions made in v0.7

- Verification definitions and test executions are separate entities.
- Verification can trace to scenarios, states, transitions, signals, parameters, BMS interactions, alarms, and requirements.
- Standards are normalized into Standard + StandardClause + applicability relationships.
- Design Basis becomes first-class governed engineering data.
- Assumptions are separated from unresolved Open Items.
- A formal Decision entity is added for resolution history.
- Likelihood Methodology is versioned reference data.
- Released database states are represented as Baselines.
- Object-level revisions and system-level baselines are both required.
- Requirement is promoted from future-ready to recommended core entity.
- Dashboard and coverage metrics are derived, not manually authored.

---

## 14. Items intentionally deferred

- Exact requirement ID convention.
- Exact baseline/revision physical implementation until Dataverse vs PostgreSQL is chosen.
- Final verification-method taxonomy.
- Exact approval workflow and electronic-signature needs.
- Whether verification evidence is stored in the database, SharePoint, file storage, or only referenced.
- Final standards content/reference strategy.
- Formal configuration-management procedure around baseline release.

---

## Recommendation

Adopt v0.7 as the working governance/V&V model. With this review complete, all major v12.7 information domains have now been modeled.

The next step should be **Integrated Logical Model v0.8**, combining:
- backbone (Scenario / Configuration / Resource),
- logic/state/transition,
- signal/interface/parameter,
- BMS/alarm/operator/placement,
- verification/standards/design basis/governance.

The integrated pass should reconcile duplicate concepts, finalize entity names, finalize key relationships, identify implementation-minimum versus future-phase entities, and produce one master ERD plus a platform-neutral schema specification.
