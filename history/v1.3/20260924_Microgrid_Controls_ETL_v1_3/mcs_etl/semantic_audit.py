from __future__ import annotations
from pathlib import Path
from collections import Counter
import csv
from .util import read_csv, write_csv, expand_ids
from .issues import Issues


def _count_csv(path: Path) -> int:
    with path.open(encoding='utf-8-sig', newline='') as f:
        return max(0, sum(1 for _ in csv.reader(f)) - 1)


def audit_semantic(output_dir: Path, cfg: dict, issues: Issues) -> list[dict]:
    truth=output_dir/'01_source_truth'
    norm=output_dir/'02_normalized'
    audit_dir=output_dir/'03_audit'
    checks=[]

    expected=cfg.get('expected_semantic_counts',{})
    for metric,exp in expected.items():
        path=norm/f'{metric}.csv'
        if not path.exists():
            checks.append({'check':f'semantic_count:{metric}','expected':exp,'actual':'MISSING','status':'FAIL'})
            issues.add('ERROR','SEMANTIC_TABLE_MISSING',f'Missing semantic table {path.name}.')
            continue
        actual=_count_csv(path)
        status='PASS' if actual==exp else 'FAIL'
        checks.append({'check':f'semantic_count:{metric}','expected':exp,'actual':actual,'status':status})
        if status=='FAIL':
            issues.add('ERROR','SEMANTIC_COUNT_MISMATCH',f'{metric}: expected {exp}, actual {actual}.',path.name)

    # ------------------------------------------------------------------
    # Zero-loss field corrections identified by v1.2 coverage audit.
    # ------------------------------------------------------------------
    src_state={r['__source_row']:r for r in read_csv(truth/'06_state_definitions.csv')}
    norm_state={r['__source_row']:r for r in read_csv(norm/'state_definition.csv')}
    state_fields={
        'Required Inputs':'required_inputs_raw',
        'Allowed Commands / Interfaces':'allowed_commands_interfaces_raw',
        'Related Transition Classes':'related_transition_classes_raw',
        'Implementation Notes':'implementation_notes',
        'Placement-Specific Required Inputs':'placement_specific_required_inputs_raw',
        'Placement-Specific Exit Criteria':'placement_specific_exit_criteria_raw',
    }
    mism=[]
    for sr,s in src_state.items():
        n=norm_state.get(sr,{})
        for sf,nf in state_fields.items():
            if s.get(sf,'') != n.get(nf,''):
                mism.append((sr,sf,s.get(sf,''),n.get(nf,'')))
    status='PASS' if not mism else 'FAIL'
    checks.append({'check':'zero_loss:state_definition_extended_fields','expected':0,'actual':len(mism),'status':status})
    if mism:
        issues.add('ERROR','STATE_DEFINITION_ZERO_LOSS_MISMATCH',f'{len(mism)} state-definition extended field mismatches.')

    src_sig={r['__source_row']:r for r in read_csv(truth/'08_signal_interface_register.csv')}
    norm_sig={r['__source_row']:r for r in read_csv(norm/'signal.csv')}
    signal_fields={
        'Source Tab / Basis':'source_tab_basis',
        'Required for Autonomous Operation?':'required_for_autonomous_operation',
        'Required for Optimization?':'required_for_optimization',
        'Required for BMS Integration?':'required_for_bms_integration',
        'HMI / Alarm Required?':'hmi_alarm_required',
        'Physical Component Required?':'physical_component_required',
        'Software Data Stream Required?':'software_data_stream_required',
        'Target Update Rate':'target_update_rate',
        'Applicable Scenario IDs':'applicable_scenario_ids_raw',
        'Applicable Configuration IDs':'applicable_configuration_ids_raw',
        'Required Scenario Count':'required_scenario_count_raw',
        'Primary Scenario Families':'primary_scenario_families_raw',
    }
    mism=[]
    for sr,s in src_sig.items():
        n=norm_sig.get(sr,{})
        for sf,nf in signal_fields.items():
            if s.get(sf,'') != n.get(nf,''):
                mism.append((sr,sf,s.get(sf,''),n.get(nf,'')))
    status='PASS' if not mism else 'FAIL'
    checks.append({'check':'zero_loss:signal_extended_fields','expected':0,'actual':len(mism),'status':status})
    if mism:
        issues.add('ERROR','SIGNAL_ZERO_LOSS_MISMATCH',f'{len(mism)} signal extended field mismatches.')

    # ------------------------------------------------------------------
    # Applicability junction set equality.
    # ------------------------------------------------------------------
    state_src=read_csv(truth/'04_state_machine_detail.csv')
    state_norm={r['__source_row']:r['scenario_state_uid'] for r in read_csv(norm/'scenario_state.csv')}
    exp_state=set()
    for r in state_src:
        uid=state_norm[r['__source_row']]
        for cid in expand_ids(r['Applicable Configurations'],'CFG-',2):
            exp_state.add((uid,cid,'APPLICABLE'))
        for cid in expand_ids(r['Suppressed Configurations'],'CFG-',2):
            exp_state.add((uid,cid,'SUPPRESSED'))
    act_state={(r['scenario_state_uid'],r['configuration_code'],r['applicability_status']) for r in read_csv(norm/'scenario_state_configuration.csv')}
    diff=len(exp_state-act_state)+len(act_state-exp_state)
    checks.append({'check':'semantic_relation:scenario_state_configuration','expected':0,'actual':diff,'status':'PASS' if diff==0 else 'FAIL'})
    if diff: issues.add('ERROR','STATE_CONFIGURATION_RELATION_MISMATCH',f'{diff} state/config relation set differences.')

    tr_src=read_csv(truth/'05_state_transition_matrix.csv')
    tr_norm={r['__source_row']:r['transition_uid'] for r in read_csv(norm/'scenario_transition.csv')}
    exp_tr=set()
    for r in tr_src:
        uid=tr_norm[r['__source_row']]
        for cid in expand_ids(r['Applicable Configurations'],'CFG-',2): exp_tr.add((uid,cid))
    act_tr={(r['transition_uid'],r['configuration_code']) for r in read_csv(norm/'scenario_transition_configuration.csv')}
    diff=len(exp_tr-act_tr)+len(act_tr-exp_tr)
    checks.append({'check':'semantic_relation:scenario_transition_configuration','expected':0,'actual':diff,'status':'PASS' if diff==0 else 'FAIL'})
    if diff: issues.add('ERROR','TRANSITION_CONFIGURATION_RELATION_MISMATCH',f'{diff} transition/config relation set differences.')

    ss_src=read_csv(truth/'07_scenario_signal_matrix.csv')
    exp_ss=set()
    for r in ss_src:
        for cid in expand_ids(r['Applicable Configurations'],'CFG-',2): exp_ss.add((r['Scenario ID'],r['Signal ID'],cid))
    act_ss={(r['scenario_code'],r['signal_code'],r['configuration_code']) for r in read_csv(norm/'scenario_signal_configuration.csv')}
    diff=len(exp_ss-act_ss)+len(act_ss-exp_ss)
    checks.append({'check':'semantic_relation:scenario_signal_configuration','expected':0,'actual':diff,'status':'PASS' if diff==0 else 'FAIL'})
    if diff: issues.add('ERROR','SIGNAL_CONFIGURATION_RELATION_MISMATCH',f'{diff} scenario-signal/config relation set differences.')

    # Slim scenario-signal relation remains one-to-one with source rows.
    rel=read_csv(norm/'scenario_signal_relation.csv')
    src_pairs={(r['Scenario ID'],r['Signal ID']) for r in ss_src}
    rel_pairs={(r['scenario_code'],r['signal_code']) for r in rel}
    diff=len(src_pairs-rel_pairs)+len(rel_pairs-src_pairs)
    checks.append({'check':'semantic_relation:scenario_signal_relation_identity','expected':0,'actual':diff,'status':'PASS' if diff==0 else 'FAIL'})
    override_count=sum(1 for r in rel if r['required_resource_interface_override'])
    exp_override=cfg.get('expected_semantic_observations',{}).get('scenario_signal_resource_interface_overrides')
    if exp_override is not None:
        st='PASS' if override_count==exp_override else 'FAIL'
        checks.append({'check':'semantic_observation:scenario_signal_resource_interface_overrides','expected':exp_override,'actual':override_count,'status':st})
        if st=='FAIL': issues.add('ERROR','SIGNAL_OVERRIDE_COUNT_CHANGED',f'Expected {exp_override} scenario signal interface overrides, found {override_count}.')

    # ------------------------------------------------------------------
    # Resource and verification integrity.
    # ------------------------------------------------------------------
    resource_codes={r['resource_code'] for r in read_csv(norm/'resource.csv')}
    bad_refs=[]
    for filename,field in [
        ('configuration_resource.csv','resource_code'),('scenario_resource.csv','resource_code'),
        ('scenario_state_resource_action.csv','resource_code')]:
        for r in read_csv(norm/filename):
            if r[field] not in resource_codes: bad_refs.append((filename,r[field]))
    checks.append({'check':'semantic_fk:resource_references','expected':0,'actual':len(bad_refs),'status':'PASS' if not bad_refs else 'FAIL'})
    if bad_refs: issues.add('ERROR','RESOURCE_REFERENCE_UNRESOLVED',f'{len(bad_refs)} unresolved resource references.')

    cfg_codes={r['configuration_code'] for r in read_csv(norm/'configuration.csv')}
    ver=read_csv(norm/'scenario_verification.csv')
    bad_cfg=[r for r in ver if r['configuration_code'] not in cfg_codes]
    checks.append({'check':'semantic_fk:verification_configuration','expected':0,'actual':len(bad_cfg),'status':'PASS' if not bad_cfg else 'FAIL'})
    if bad_cfg: issues.add('ERROR','VERIFICATION_CONFIGURATION_UNRESOLVED',f'{len(bad_cfg)} verification configuration references unresolved.')

    vc=read_csv(norm/'verification_case.csv')
    vcodes=[r['verification_code'] for r in vc]
    dup=len(vcodes)-len(set(vcodes))
    checks.append({'check':'semantic_key:verification_code_unique','expected':0,'actual':dup,'status':'PASS' if dup==0 else 'FAIL'})
    if dup: issues.add('ERROR','VERIFICATION_CODE_DUPLICATE',f'{dup} duplicate verification codes.')

    # ------------------------------------------------------------------
    # Transition identifier families and source metadata gaps.
    # ------------------------------------------------------------------
    trans=read_csv(norm/'scenario_transition.csv')
    fam=Counter(r.get('source_identifier_family','') for r in trans)
    expected_fams=cfg.get('expected_semantic_observations',{}).get('transition_identifier_families',{})
    if expected_fams:
        ok=dict(fam)==expected_fams
        checks.append({'check':'semantic_observation:transition_identifier_families','expected':str(expected_fams),'actual':str(dict(fam)),'status':'PASS' if ok else 'FAIL'})
        if not ok: issues.add('ERROR','TRANSITION_IDENTIFIER_FAMILY_CHANGED',f'Identifier family counts changed: {dict(fam)}')

    metadata_gaps=[]
    src_by_row={r['__source_row']:r for r in tr_src}
    for r in trans:
        s=src_by_row[r['__source_row']]
        if not s['Transition Class'] and not s['Priority Basis']:
            metadata_gaps.append({
                'scenario_code':r['scenario_code'],'transition_source_row':r['__source_row'],
                'state_machine_test_case_id':r['state_machine_test_case_id'],
                'identifier_family':r.get('source_identifier_family',''),
                'finding':'Source transition lacks Transition Class and Priority Basis'
            })
    write_csv(audit_dir/'semantic_transition_metadata_gaps.csv',metadata_gaps)
    exp_gap=cfg.get('expected_semantic_observations',{}).get('transition_metadata_gap_rows')
    if exp_gap is not None:
        st='PASS' if len(metadata_gaps)==exp_gap else 'FAIL'
        checks.append({'check':'semantic_observation:transition_metadata_gap_rows','expected':exp_gap,'actual':len(metadata_gaps),'status':st})
        if st=='FAIL': issues.add('ERROR','TRANSITION_METADATA_GAP_COUNT_CHANGED',f'Expected {exp_gap} metadata-gap transition rows, found {len(metadata_gaps)}.')

    # ------------------------------------------------------------------
    # Standards and governance integrity.
    # ------------------------------------------------------------------
    clause_ids={r['standard_clause_uid'] for r in read_csv(norm/'standard_clause.csv')}
    bad=[r for r in read_csv(norm/'scenario_standard_clause.csv') if r['standard_clause_uid'] not in clause_ids]
    checks.append({'check':'semantic_fk:standard_clause','expected':0,'actual':len(bad),'status':'PASS' if not bad else 'FAIL'})
    if bad: issues.add('ERROR','STANDARD_CLAUSE_REFERENCE_UNRESOLVED',f'{len(bad)} standard-clause references unresolved.')

    gov_total=_count_csv(norm/'assumption.csv')+_count_csv(norm/'open_item.csv')
    source_total=_count_csv(truth/'12_assumptions_open_items.csv')
    st='PASS' if gov_total==source_total else 'FAIL'
    checks.append({'check':'semantic_relation:governance_split_parity','expected':source_total,'actual':gov_total,'status':st})
    if st=='FAIL': issues.add('ERROR','GOVERNANCE_SPLIT_MISMATCH',f'Governance split total {gov_total} != source {source_total}.')

    # Intentional empty tables are explicit, not omissions.
    req_count=_count_csv(norm/'requirement.csv')
    exec_count=_count_csv(norm/'verification_execution.csv')
    checks.append({'check':'intentional_deferment:formal_requirement','expected':'0 until engineering review','actual':req_count,'status':'PASS' if req_count==0 else 'INFO'})
    checks.append({'check':'intentional_deferment:verification_execution','expected':'0 until actual executions exist','actual':exec_count,'status':'PASS' if exec_count==0 else 'INFO'})

    return checks
