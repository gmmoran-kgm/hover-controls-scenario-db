-- =====================================================================================
-- VIEWS: every value that used to be hand-copied is recomputed here, so it cannot drift.
-- =====================================================================================

-- Scenario applicable configurations = configs that have EVERY required resource installed
-- (and, for BMS scenarios, BMS integration present). If required_any_of is set, at least one
-- of the listed resources must also be installed.
CREATE VIEW v_scenario_configs AS
SELECT s.scenario_id, c.config_id
FROM scenarios s
JOIN scenario_resources r ON r.scenario_id = s.scenario_id
CROSS JOIN configurations c
WHERE (r.wind_required   <> 'Yes' OR c.wind_installed   = 'Yes')
  AND (r.pv_required     <> 'Yes' OR c.pv_installed     = 'Yes')
  AND (r.bess_required   <> 'Yes' OR c.bess_installed   = 'Yes')
  AND (r.genset_required <> 'Yes' OR c.genset_installed = 'Yes')
  AND (COALESCE(r.required_any_of,'') = ''
       OR (instr(r.required_any_of,'Wind')   > 0 AND c.wind_installed   = 'Yes')
       OR (instr(r.required_any_of,'PV')     > 0 AND c.pv_installed     = 'Yes')
       OR (instr(r.required_any_of,'BESS')   > 0 AND c.bess_installed   = 'Yes')
       OR (instr(r.required_any_of,'Genset') > 0 AND c.genset_installed = 'Yes'))
  AND (s.bms_applicable  =  'No'   OR c.bms_integration_present = 'Yes');

-- Likelihood tier is a pure function of the score (non-overlapping ranges, confirmed
-- against the Likelihood Methodology tab's own thresholds).
CREATE VIEW v_scenarios AS
SELECT s.*,
       CASE WHEN likelihood_score >= 90 THEN 'Very High'
            WHEN likelihood_score >= 70 THEN 'High'
            WHEN likelihood_score >= 40 THEN 'Medium'
            WHEN likelihood_score >= 15 THEN 'Low'
            WHEN likelihood_score >= 3  THEN 'Very Low'
            ELSE 'Extremely Low' END AS likelihood_tier
FROM scenarios s;

-- Main state path (S0-S9), its length and the fallback flag, computed from the state rows
-- actually used, in their real load-time order (path_position). The 20 BMS scenarios have
-- no S0-S9 path (their machine is the S10-S18 overlay, described as branching text); those
-- keep an explicit override. has_escalation_state counts S7 (safety) or S18 (BMS life safety).
CREATE VIEW v_scenario_state_path AS
SELECT s.scenario_id,
       COALESCE(i.state_path_override, m.path)                               AS active_state_path,
       COALESCE(i.state_path_length_override, CAST(m.n AS TEXT))             AS state_path_length,
       COALESCE(i.uses_fallback_override,
                CASE WHEN EXISTS (SELECT 1 FROM scenario_states x WHERE x.scenario_id=s.scenario_id AND x.state_id='S6')
                     THEN 'Yes' ELSE 'No' END)                               AS uses_fallback_state,
       CASE WHEN EXISTS (SELECT 1 FROM scenario_states x WHERE x.scenario_id=s.scenario_id AND x.state_id IN ('S7','S18'))
            THEN 1 ELSE 0 END                                                AS has_escalation_state
FROM scenarios s
JOIN scenario_state_info i ON i.scenario_id = s.scenario_id
LEFT JOIN (SELECT scenario_id, group_concat(state_id, ' → ') AS path, count(*) AS n
           FROM (SELECT scenario_id, state_id FROM scenario_states
                 WHERE CAST(substr(state_id,2) AS INTEGER) <= 9
                 ORDER BY scenario_id, path_position)
           GROUP BY scenario_id) m ON m.scenario_id = s.scenario_id;

-- Applicable configurations PER SIGNAL.
-- DER-class signals (install_flag set): scenario configs narrowed to configs having that
-- resource installed. Confirmed 100% reliable against v13.0.
-- Site-wide-class signals (install_flag NULL -- building, PCC, HMI, weather, scheduling,
-- safety): NOT simply "all scenario configs". This is a genuine scenario-level fact, stored
-- on scenarios.sitewide_signal_configs / scenario_sitewide_configs (see build_db.py),
-- joined back in here so the same view still serves both classes.
CREATE VIEW v_signal_configs AS
SELECT ss.scenario_id, ss.signal_id, vc.config_id
FROM scenario_signals ss
JOIN signals g            ON g.signal_id = ss.signal_id
JOIN resource_classes rc  ON rc.resource_class = g.resource_class
JOIN v_scenario_configs vc ON vc.scenario_id = ss.scenario_id
JOIN configurations c     ON c.config_id = vc.config_id
WHERE (rc.install_flag = 'wind'   AND c.wind_installed   = 'Yes')
   OR (rc.install_flag = 'pv'     AND c.pv_installed     = 'Yes')
   OR (rc.install_flag = 'bess'   AND c.bess_installed   = 'Yes')
   OR (rc.install_flag = 'genset' AND c.genset_installed = 'Yes')
UNION
SELECT ss.scenario_id, ss.signal_id, swc.config_id
FROM scenario_signals ss
JOIN signals g  ON g.signal_id = ss.signal_id
JOIN resource_classes rc ON rc.resource_class = g.resource_class
JOIN scenario_sitewide_configs swc ON swc.scenario_id = ss.scenario_id
WHERE rc.install_flag IS NULL;

-- Verification rows: one per (scenario x applicable config), generated from the spec row.
-- Verification/Test Case IDs normally follow VER-MG-<n>-CFG-<nn> / TC-MG-<n>-CFG-<nn>. Rows listed in
-- verification_id_overrides keep a stored ID instead. That table is currently empty: the 500 rows that
-- once used the form VER-MG-SCN-<n>-CFG-<nn> (MG-SCN-501 to 528 and 539 to 558) were standardized in
-- release v14.2. The mechanism is kept for any future exception. BMS Test Case IDs were never "-MMS-",
-- so were unaffected by the MMS->MG rename.
CREATE VIEW v_verification_rows AS
SELECT COALESCE(o.verification_id, 'VER-MG-' || substr(s.scenario_id,8) || '-CFG-' || substr(c.config_id,5)) AS verification_id,
       COALESCE(o.test_case_id,    'TC-MG-'  || substr(s.scenario_id,8) || '-CFG-' || substr(c.config_id,5)) AS test_case_id,
       s.scenario_id, s.scenario_title, c.config_name,
       replace(vs.precondition_template,'{CFG}',c.config_id)         AS preconditions,
       CASE WHEN s.bms_applicable <> 'No'
            THEN 'TC-BMS-' || substr(s.scenario_id,8) || '-CFG-' || substr(c.config_id,5)
            ELSE d.bms_test_case_id END                              AS bms_test_case_id,
       COALESCE(replace(vs.bms_precondition_template,'{CFG}',c.config_id), d.bms_precondition) AS bms_precondition,
       vs.*
FROM v_scenario_configs vc
JOIN scenarios s              ON s.scenario_id = vc.scenario_id
JOIN configurations c         ON c.config_id   = vc.config_id
JOIN verification_specs vs    ON vs.scenario_id = vc.scenario_id
LEFT JOIN verification_id_overrides o ON o.scenario_id = vc.scenario_id AND o.config_id = vc.config_id
CROSS JOIN verification_defaults d;

-- Signal summary that used to be typed by hand into the Signal Register.
CREATE VIEW v_signal_summary AS
SELECT g.signal_id,
       count(ss.scenario_id) AS required_scenario_count,
       group_concat(ss.scenario_id, ', ') AS applicable_scenario_ids
FROM signals g LEFT JOIN scenario_signals ss ON ss.signal_id = g.signal_id
GROUP BY g.signal_id;

-- Consistency check for a column that is a DECISION, not something fully derivable: it
-- must not silently disagree with whether the scenario's state path has an escalation state.
CREATE VIEW v_check_escalation_flag AS
SELECT s.scenario_id, i.uses_safety_protection_escalation AS stored_flag, p.has_escalation_state
FROM scenarios s
JOIN scenario_state_info i ON i.scenario_id = s.scenario_id
JOIN v_scenario_state_path p ON p.scenario_id = s.scenario_id
WHERE (i.uses_safety_protection_escalation LIKE 'Yes%') <> (p.has_escalation_state = 1);
