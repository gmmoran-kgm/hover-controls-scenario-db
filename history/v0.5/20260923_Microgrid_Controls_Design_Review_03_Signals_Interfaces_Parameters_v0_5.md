# Microgrid Controls Data Model — Design Review 03
## Signals, Interfaces, Timers & Setpoints — v0.5
**Source baseline:** 20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx (v12.7, read-only)  
**Date:** 2026-09-23

## 1. Scope
This review refines the logical model for the Signal & Interface Register, Scenario Signal Matrix, and Timers & Setpoints tabs. It also closes dependencies identified during Design Review 02 for state- and transition-level signals and parameters.

## 2. Source observations
- Signal & Interface Register: **167 populated Signal IDs; all 167 are unique**.
- Scenario Signal Matrix: **52,057 populated Scenario–Signal pairs; all 52,057 pairs are unique**.
- Timers & Setpoints: **82 populated Parameter IDs; all 82 are unique**.
- The Signal master currently repeats scenario/configuration applicability as long text lists and counts. Those values are derivable from relationships and should not remain independently authoritative.
- The Scenario Signal Matrix repeats master signal properties (name, endpoints, interface type, update rate, hardware/software type, failure behavior). Those values should normally be joined from the Signal master; only scenario-specific overrides belong on the junction record.
- Several fields already show vocabulary drift, e.g. `Project-specific / controller interface` vs `Project-specific controller interface`, and multiple textual forms of software/physical requirements. Controlled reference data will reduce this drift.

## 3. Core design decisions

### 3.1 `Signal` is the canonical functional point definition
A signal exists once, independent of the scenarios that consume it. The Signal entity owns identity and default engineering characteristics such as name, data/value type, engineering units, nominal/default update requirement, default failure behavior, source endpoint, destination endpoint, signal family, data-quality requirement, and cybersecurity/access classification.

### 3.2 Endpoints are modeled separately from signals
`Source System` and `Destination System` should not remain free-text fields in the final model. Introduce `InterfaceEndpoint` to represent MMS, BMS, turbine controller, BESS controller/BMS, PV inverter, PCC relay/meter, met station, historian/HMI, external market/weather service, etc.

A signal references a source and destination endpoint. This gives one controlled inventory of interfaces and lets Hover query all points crossing a given boundary.

### 3.3 Interface implementation is a controlled definition
Introduce `InterfaceDefinition` for protocol/channel implementation (hardwired DI/DO/AI/AO, serial/protocol, controller API/register, project-specific controller interface, safety-rated hardwired path, etc.).

The current seven textual Interface Type values collapse to a smaller controlled vocabulary. Project-specific details can be stored as an implementation note rather than creating near-duplicate interface types.

### 3.4 Signal family, direction, and implementation type become controlled vocabularies
Use controlled reference tables for:
- `SignalFamily`
- `SignalDirection`
- `SignalImplementationType`
- `SignalRole`
- `SignalRequirementLevel`

This preserves engineering intent while eliminating spelling/punctuation variants.

### 3.5 Scenario applicability belongs on `ScenarioSignal`
The 52,057-row Scenario Signal Matrix is already a proper many-to-many junction table in substance. It becomes authoritative for **which scenarios use which signals** and how they use them.

`ScenarioSignal` should own:
- scenario_id
- signal_id
- signal_role_id
- requirement_level_id
- scenario-specific failure response override (nullable)
- scenario-specific update requirement override (nullable)
- scenario-specific alarm/HMI requirement override (nullable)
- rationale/basis

It should *not* independently store scenario title, scenario group/category, signal name, source/destination, interface type, or hardware/software type; those are joined/derived.

### 3.6 Configuration applicability uses inheritance with exceptions
The current `Applicable Configurations` field on each ScenarioSignal row should not automatically be exploded into millions of permanent rows.

Default rule:
1. Signal applicability inherits from the scenario's applicable configurations (`ScenarioConfiguration`).
2. Resource/interface availability is checked against the configuration model (`ConfigurationResource` / interface capability).
3. Create `ScenarioSignalConfigurationOverride` only when a specific signal has an inclusion/exclusion that differs from the inherited result.

This preserves configuration specificity without creating unnecessary row growth.

### 3.7 Signal master applicability fields become derived views
The following Signal & Interface Register fields should be generated from normalized relationships rather than maintained manually:
- Applicable Scenario IDs
- Applicable Configuration IDs
- Required Scenario Count
- Primary Scenario Families

The application can still display/export these exactly as users are accustomed to seeing them.

### 3.8 Signal hardware/software requirement needs two concepts
The workbook currently blends logical point type and implementation consequences. Separate:
- `SignalImplementationType`: physical sensor/meter, controller point, software data stream, calculated value, command output, configured parameter, safety circuit, etc.
- `InterfaceRequirement`: whether physical hardware, software telemetry, command acknowledgement, or safety-rated path is required.

This avoids phrases such as “No — software/data stream” being used as pseudo-Booleans.

### 3.9 Data-quality and cybersecurity remain first-class attributes
`Data Quality Requirement` and `Cybersecurity / Access` are not notes; they affect controls robustness and security. Keep them as authoritative attributes initially. They may later be decomposed into reusable policies if the vocabulary grows.

### 3.10 `Parameter` is the canonical timer/setpoint definition
Each `TS-###` remains a stable business identifier. The master Parameter entity owns name, definition, default value, adjustable range, unit, setting authority, confirmation stage, and notes.

### 3.11 Parameters link to where they are used
Do not rely on `Applies To` or `Applicable Scenario Family` alone. Add explicit relationships:
- `ScenarioParameter`
- `ScenarioStateParameter`
- `ScenarioTransitionParameter` (already proposed in v0.4)
- optional `ResourceParameter` / `FunctionParameter` when a parameter is fundamentally associated with a resource or protection/control function

The narrative `Applies To` field may remain during migration for traceability, but normalized relationships become authoritative over time.

### 3.12 Composite parameters are supported without forcing premature decomposition
Some TS records contain compound settings, e.g. voltage magnitude **and** clearing time. Keep a human-readable/default expression on `Parameter`, and add optional `ParameterComponent` rows when machine-readable components are valuable:
- component name (magnitude, clearing time, delay, threshold, etc.)
- numeric/text default
- lower/upper limits
- unit

This allows IEEE/utility trip settings to become structured later without requiring all 82 records to be decomposed immediately.

### 3.13 Standards basis should link to the standards model
`Basis / Standard Clause` should retain its source text during migration but ultimately link through `ParameterStandardRequirement` to `StandardRequirement`. This provides traceability from a parameter to the clause/rationale that constrains it.

### 3.14 Setting authority and confirmation stage become controlled references
Values such as Utility/AHJ, MMS vendor, Turbine vendor, Owner/operations, Commissioning, FAT, Design review, and Interconnection review should be controlled as `ResponsibleParty` and `LifecycleStage` reference data.

## 4. Proposed entities introduced/refined in v0.5

### Signal
Canonical logical/data point definition.

### InterfaceEndpoint
Controlled source/destination system or boundary.

### InterfaceDefinition
Controlled transport/interface implementation and safety classification.

### SignalFamily / SignalDirection / SignalImplementationType
Controlled taxonomies.

### ScenarioSignal
Authoritative Scenario ↔ Signal junction and scenario-specific usage.

### ScenarioSignalConfigurationOverride
Sparse exception table for configuration-level differences.

### ScenarioStateSignal
State-specific signal use, extending the v0.4 state model.

### Parameter
Canonical TS-### definition.

### ParameterComponent
Optional structured components for composite settings.

### ScenarioParameter / ScenarioStateParameter / ScenarioTransitionParameter
Explicit usage relationships.

### ParameterStandardRequirement
Traceability from a parameter to a standard/clause.

### ResponsibleParty / LifecycleStage / UnitDefinition
Controlled reference data shared by signals and parameters where appropriate.

## 5. Authoritative vs derived disposition

| Current workbook field | Future disposition |
|---|---|
| Signal ID | Authoritative `Signal.signal_id` |
| Signal Name | Authoritative Signal attribute |
| Source System | FK to `InterfaceEndpoint` |
| Destination System | FK to `InterfaceEndpoint` |
| Signal Category / Family | Controlled reference |
| Direction | Controlled reference |
| Interface Type | FK to `InterfaceDefinition` |
| Data Type | Signal attribute; consider controlled value taxonomy later |
| Units / Values | Signal attribute / `UnitDefinition` where applicable |
| Update Rate / Target Update Rate | Consolidated default requirement; scenario/state overrides allowed |
| Failure Behavior | Default Signal behavior; scenario/state override allowed |
| Applicable Scenario IDs | **Derived** from `ScenarioSignal` |
| Applicable Configuration IDs | **Derived** from inherited config applicability + overrides |
| Required Scenario Count | **Derived** count |
| Primary Scenario Families | **Derived** |
| Scenario Signal Matrix title/group/category/name columns | **Derived joins**, not stored on junction |
| Scenario Signal Role | Authoritative `ScenarioSignal` relationship attribute |
| Scenario Signal Required? | Controlled requirement level on relationship |
| Parameter ID | Authoritative `Parameter.parameter_id` |
| Default Value / Range | Authoritative Parameter attributes / optional components |
| Basis / Standard Clause | Source text retained + normalized standard relationship |
| Set By | FK to `ResponsibleParty` |
| Confirm At | FK to `LifecycleStage` |

## 6. Data-quality items identified for migration
1. Normalize near-duplicate Interface Type terms (`Project-specific / controller interface` vs `Project-specific controller interface`).
2. Normalize punctuation variants in physical/software requirement fields (hyphen vs em dash forms).
3. Do not infer Boolean values from verbose implementation text without retaining original source text in staging.
4. Validate every ScenarioSignal reference against the 597 Scenario IDs and 167 Signal IDs during ETL.
5. Parse configuration ranges/lists only into staging relationships; compare regenerated display strings against v12.7 before accepting migration.
6. Keep special high-rate requirements such as the 1-Hz continuous met-station stream explicit; do not collapse them into a generic polling interval.

## 7. Design result
The signal/parameter model now supports a clean chain of traceability:

**Scenario → State/Transition → Signal/Parameter → Interface/Endpoint → Verification/Standard**

This is significantly stronger than duplicating signal definitions and TS identifiers in scenario prose, and it allows impact queries such as:
- Which scenarios/states/transitions use SIG-003?
- Which configuration exceptions affect a given signal?
- Which controls behaviors are affected by changing TS-012?
- Which parameters are utility/AHJ-controlled and still awaiting interconnection confirmation?
- Which signals cross the BMS boundary and require command acknowledgement?

## 8. No user decision required at this checkpoint
The proposed structure is compatible with the current v12.7 information and does not require deleting source content. Any ambiguous source values remain preserved in staging during migration.

## 9. Next review
Proceed to **Design Review 04: BMS Interaction + Alarm/HMI + Operator Action + Placement**, then Review 05 for Verification + Standards + Design Basis + Open Items + revision/baseline governance.
