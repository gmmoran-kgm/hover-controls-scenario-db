# Physical Pilot Load Order v1.0

## A. Staging
1. Create `import_batch`.
2. Load every extracted CSV row into `mcs_stg.source_row` with:
   - source sheet/file,
   - row number,
   - business ID where available,
   - raw JSON payload,
   - source workbook version.
3. Run row-level hash and duplicate checks.
4. Create migration issues rather than silently dropping or coercing unresolved values.

## B. Controlled/reference data
Load first:
1. RecordStatus
2. ResponsibleParty
3. SeverityLevel
4. LifecycleStage
5. UnitDefinition
6. ResourceClass
7. ResourceRole
8. ResourceRequirementLevel
9. PlacementType
10. AlarmPriority
11. OperatorActionType
12. RequirementType
13. VerificationMethod
14. DesignBasisType
15. OpenItemType
16. LikelihoodMethodology
17. LikelihoodLevel

## C. Master engineering objects
18. SystemArea
19. Resource
20. Configuration
21. LogicPattern
22. StateDefinition
23. InterfaceEndpoint
24. InterfaceDefinition
25. Signal
26. Parameter
27. ElectricalBoundary
28. Standard
29. StandardClause
30. DesignBasisItem
31. Assumption
32. OpenItem
33. Baseline
34. Scenario
35. Requirement
36. VerificationCase
37. AlarmDefinition
38. OperatorAction

## D. Junctions / child behavior
39. ConfigurationResource
40. ScenarioConfiguration
41. ScenarioResource
42. ScenarioLogicPattern
43. ScenarioState
44. ScenarioTransition
45. ScenarioSignal
46. ScenarioStateSignal
47. ScenarioParameter
48. ScenarioTransitionParameter
49. ScenarioPlacement
50. ScenarioBMSProfile
51. BMSInteraction
52. BMSInteractionSignal
53. ScenarioAlarm
54. AlarmSignal
55. ScenarioOperatorAction
56. ScenarioRequirement
57. RequirementVerification
58. ScenarioVerification
59. ScenarioTransitionVerification
60. RequirementStandard
61. ScenarioDesignBasis
62. RequirementDesignBasis
63. ScenarioOpenItem

## E. Reconciliation / baseline
64. Run all integrity checks.
65. Generate flattened views and compare with pilot CSVs.
66. Resolve or explicitly waive migration issues.
67. Freeze the pilot baseline.
