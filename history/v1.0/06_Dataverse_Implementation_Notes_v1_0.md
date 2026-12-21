# Dataverse Physical Pilot Implementation Notes v1.0

## 1. Key pattern
Use Dataverse GUIDs as technical primary keys.

Preserve Hover engineering identifiers as required alternate keys:
- Scenario Code (`MG-SCN-*`)
- Configuration Code (`CFG-*`)
- Logic Pattern Code (`LRP-*`)
- State Code (`S0`–`S18`)
- Transition Code (`TR-MMS-*`)
- Signal Code (`SIG-*`)
- Parameter Code (`TS-*`)
- Alarm Code (`ALM-MMS-*`)
- Requirement Code (new controlled convention)
- Verification Case Code (new controlled convention)

Do not use the Dataverse record GUID as the visible engineering identifier.

## 2. When to use Choice vs custom table
Use a **Choice** for small, stable vocabularies that do not need lifecycle metadata:
- Record Status
- Resource Requirement Level
- Placement Type
- Alarm Priority
- Operator Action Type
- Requirement Type
- Verification Method
- Lifecycle Stage

Use a **custom table** when the vocabulary is versioned, relational, or needs metadata:
- Likelihood Methodology / Likelihood Level
- Responsible Party
- Unit Definition if engineering governance requires it
- System Area
- Resource
- Electrical Boundary

## 3. Junction table rule
If a relationship carries any attribute beyond the two lookups, implement it as a custom junction table.

Examples:
- ScenarioConfiguration — applicability type/notes
- ScenarioResource — role/requirement level
- ScenarioSignal — usage/required/criticality/failure response
- ScenarioPlacement — BTM/FTM modifiers
- ScenarioVerification — configuration/placement coverage

Do not rely on implicit N:N relationships where relationship attributes are required.

## 4. Recommended model-driven app areas
### Controls
- Scenarios
- Logic Patterns
- State Definitions
- Transitions

### Interfaces
- Signals
- Endpoints
- Parameters

### Architecture
- Configurations
- Resources
- Placement / Boundaries

### BMS / HMI
- BMS Interactions
- Alarms
- Operator Actions

### Requirements / Verification
- Requirements
- Verification Cases
- Standards / Clauses

### Governance
- Design Basis
- Assumptions
- Open Items
- Baselines

## 5. Scenario form
Recommended tabs:
1. Overview
2. Configurations & Resources
3. Logic Patterns
4. States & Transitions
5. Signals & Parameters
6. Placement
7. BMS
8. Alarms / Operator
9. Requirements
10. Verification
11. Standards / Design Basis
12. Open Items / Governance

Use related-record subgrids rather than repeating list text on Scenario.

## 6. Auditing
Enable Dataverse auditing on:
- Scenario
- Configuration
- ScenarioState
- ScenarioTransition
- Signal
- Parameter
- BMSInteraction
- AlarmDefinition
- Requirement
- VerificationCase
- DesignBasisItem
- OpenItem
- Baseline

Native auditing does not replace the engineering Baseline entity.

## 7. Import strategy
For the pilot, prefer scripted/API or dataflow loading over repeated manual Excel import because relationship resolution is extensive.

Load masters first, then resolve GUIDs by alternate key when loading junction records.

## 8. Evidence/files
Do not store large verification evidence files directly in relational fields.
Preferred pattern:
- Dataverse stores metadata and evidence reference;
- SharePoint/document storage contains the actual file;
- VerificationCase/Execution records link to the evidence location.

## 9. Security
Initial pilot roles:
- Controls Data Admin
- Controls Engineer / Editor
- Reviewer / Approver
- Read Only

Start simple; add row-level complexity only if there is a real organizational need.
