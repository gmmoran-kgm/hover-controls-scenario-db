
-- Microgrid Controls Pilot Validation Checks v1.0
SET search_path TO mcs, public;

-- 1. Duplicate business IDs (should return no rows)
SELECT scenario_code, count(*) FROM scenario GROUP BY scenario_code HAVING count(*) > 1;
SELECT configuration_code, count(*) FROM configuration GROUP BY configuration_code HAVING count(*) > 1;
SELECT signal_code, count(*) FROM signal GROUP BY signal_code HAVING count(*) > 1;
SELECT parameter_code, count(*) FROM parameter GROUP BY parameter_code HAVING count(*) > 1;
SELECT transition_code, count(*) FROM scenario_transition GROUP BY transition_code HAVING count(*) > 1;
SELECT alarm_code, count(*) FROM alarm_definition GROUP BY alarm_code HAVING count(*) > 1;

-- 2. Orphan checks are normally prevented by FK constraints.
-- These identify unexpected null relationship resolution after migration.
SELECT * FROM scenario_configuration WHERE scenario_id IS NULL OR configuration_id IS NULL;
SELECT * FROM scenario_signal WHERE scenario_id IS NULL OR signal_id IS NULL;
SELECT * FROM scenario_transition_parameter WHERE transition_id IS NULL OR parameter_id IS NULL;

-- 3. Transition integrity: from/to states must belong to same scenario as transition.
SELECT t.transition_code, s1.scenario_id AS from_scenario, s2.scenario_id AS to_scenario, t.scenario_id
FROM scenario_transition t
JOIN scenario_state s1 ON s1.scenario_state_id = t.from_scenario_state_id
JOIN scenario_state s2 ON s2.scenario_state_id = t.to_scenario_state_id
WHERE s1.scenario_id <> t.scenario_id OR s2.scenario_id <> t.scenario_id;

-- 4. BMS interaction sequence duplicates (should be blocked by UNIQUE constraint)
SELECT scenario_id, sequence_no, count(*)
FROM bms_interaction
GROUP BY scenario_id, sequence_no
HAVING count(*) > 1;

-- 5. Scenario with no configuration applicability
SELECT s.scenario_code, s.title
FROM scenario s
LEFT JOIN scenario_configuration sc ON sc.scenario_id = s.scenario_id
WHERE sc.scenario_id IS NULL;

-- 6. Scenario with no states
SELECT s.scenario_code, s.title
FROM scenario s
LEFT JOIN scenario_state ss ON ss.scenario_id = s.scenario_id
WHERE ss.scenario_id IS NULL;

-- 7. Scenario with no verification case
SELECT s.scenario_code, s.title
FROM scenario s
LEFT JOIN scenario_verification sv ON sv.scenario_id = s.scenario_id
WHERE sv.scenario_id IS NULL;

-- 8. Requirement with verification_required=true but no verification link
SELECT r.requirement_code, r.title
FROM requirement r
LEFT JOIN requirement_verification rv ON rv.requirement_id = r.requirement_id
WHERE r.verification_required = true
  AND rv.requirement_id IS NULL;

-- 9. Parameters not used anywhere in pilot
SELECT p.parameter_code, p.name
FROM parameter p
LEFT JOIN scenario_parameter sp ON sp.parameter_id = p.parameter_id
LEFT JOIN scenario_transition_parameter stp ON stp.parameter_id = p.parameter_id
LEFT JOIN bms_interaction bi ON bi.timeout_parameter_id = p.parameter_id
WHERE sp.parameter_id IS NULL
  AND stp.parameter_id IS NULL
  AND bi.timeout_parameter_id IS NULL;

-- 10. Signals not used anywhere in pilot
SELECT sig.signal_code, sig.name
FROM signal sig
LEFT JOIN scenario_signal ss ON ss.signal_id = sig.signal_id
LEFT JOIN scenario_state_signal sss ON sss.signal_id = sig.signal_id
LEFT JOIN bms_interaction_signal bis ON bis.signal_id = sig.signal_id
LEFT JOIN alarm_signal als ON als.signal_id = sig.signal_id
WHERE ss.signal_id IS NULL
  AND sss.signal_id IS NULL
  AND bis.signal_id IS NULL
  AND als.signal_id IS NULL;

-- 11. Basic reconciliation counts
SELECT 'scenario' object_type, count(*) object_count FROM scenario
UNION ALL SELECT 'configuration', count(*) FROM configuration
UNION ALL SELECT 'logic_pattern', count(*) FROM logic_pattern
UNION ALL SELECT 'state_definition', count(*) FROM state_definition
UNION ALL SELECT 'scenario_state', count(*) FROM scenario_state
UNION ALL SELECT 'scenario_transition', count(*) FROM scenario_transition
UNION ALL SELECT 'signal', count(*) FROM signal
UNION ALL SELECT 'scenario_signal', count(*) FROM scenario_signal
UNION ALL SELECT 'parameter', count(*) FROM parameter
UNION ALL SELECT 'verification_case', count(*) FROM verification_case
ORDER BY object_type;
