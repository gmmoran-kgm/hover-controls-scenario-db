# Microgrid Controls Logical Model v1.0 — Derived View Specification

The relational model is authoritative. Excel-style engineering tables are generated views/export products.

| View / Export | Primary authoritative entities | Key derivations |
|---|---|---|
| Scenario Register | Scenario, ScenarioControlLogic, ScenarioConfiguration, ScenarioResource, ScenarioResourcePolicy, ScenarioPlacement, ScenarioBMSProfile, ScenarioAlarm, OperatorAction, ScenarioState/Transition | Join canonical masters; aggregate applicable configurations, resource lists, state-path/fallback summaries, BMS/alarm/operator summaries |
| Configuration Master | Configuration, ConfigurationCapability, ConfigurationResource, ConfigurationBMSProfile, Resource | Pivot installed resources/capabilities for human-readable engineering view |
| Logic Pattern Library | LogicPattern | Direct canonical view |
| State Machine Detail | ScenarioState, StateDefinition, ScenarioStateConfiguration, ScenarioStateResourceAction, ScenarioStateOverlay, ScenarioStateBMSContext | Derive names from StateDefinition; aggregate configuration/resource/action context |
| State Transition Matrix | ScenarioTransition, StateDefinition, ScenarioState, ScenarioTransitionConfiguration, ScenarioTransitionParameter, ScenarioTransitionBMSContext | Show source identifier plus technical transition identity; render S7 global-state-only resolution explicitly |
| State Definitions | StateDefinition | Direct canonical view |
| Scenario Signal Matrix | ScenarioSignalRelation, Signal, ScenarioSignalConfiguration | Join canonical Signal metadata; aggregate applicable configurations; apply explicit relationship overrides |
| Signal & Interface Register | Signal, ScenarioSignalRelation, ScenarioSignalConfiguration | Derive scenario/configuration counts and families from relationships |
| Verification Matrix | VerificationCase, ScenarioVerification, VerificationBMSContext, Scenario, Configuration | Derive scenario/configuration names; no execution result unless joined to VerificationExecution |
| Timers & Setpoints | Parameter, ScenarioParameter, ScenarioTransitionParameter | Canonical parameter view plus usage counts/traceability |
| Standards Crosswalk | Standard, StandardClause, ScenarioStandardClause, Scenario | Generate readable standard/clause/scenario view |
| Assumptions & Open Items | Assumption, OpenItem, Decision | Union governed objects with explicit type; decision links when present |
| Arbitration Rules | ArbitrationRule | Direct canonical view |
| Recovery Criteria | RecoveryRule | Direct canonical view |
| Design Basis | DesignBasisItem | Structured design-basis export |
| Likelihood Methodology | LikelihoodLevel, LikelihoodMethodologyAssumption, LikelihoodReference, LikelihoodScenarioFamily, LikelihoodScoringFactor | Reconstruct methodology sections from typed entities |
| Dashboard | All canonical entities + derived aggregate views | Counts, open items, verification coverage, source gaps, status, applicability, traceability metrics |
| Scenario Detail | Scenario-centric joins across all domains | Human-readable single-scenario engineering dossier |

## Round-trip rule

A generated view does not have to reproduce workbook formatting, but it must preserve the engineering meaning of the source. For source fields designated as derived, the generated view should reproduce the source value or an explicitly documented canonical equivalent.

## Editable vs generated

Production editing should occur against canonical entities and typed relationships. Generated exports/matrices are read-only or controlled-import surfaces unless an explicit import mapping is defined.
