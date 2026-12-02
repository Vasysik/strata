"""Audit original HEN3 geometry and reject unexplained multi-section resizing."""
import argparse
import hashlib
from pathlib import Path
from fractions import Fraction
from export_dev_historic_houses import build as historic, open_ensemble, canonical

EXPECTED='4e7ced8ea86b4adee658207819c8711cfcb6081602ab1eb224870ebf7bad2f79'
ROWS={
'08da':'319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32',
'b481':'6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402',
'736c':'9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89'}
# This is an explicit NEW generator brief, not an asserted Soviet block dimension.
# Two 4.5 m room banks; 1.4 m common route; 0.2 m internal divisions;
# two 0.18 m exterior walls. A tight plan with another topology may be legitimate,
# but must bring a measured alternative profile and cannot silently use this one.
SECTION_DEPTH_PARTS=(450,450,140,20,36)
MIN_DEPTH=sum(SECTION_DEPTH_PARTS)
MIN_SECTION_UNITS=3
MIN_SECTIONS=2

def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def assess_next_profile(measured,profile):
    if profile=='compact-single-core':
        return dict(status='RETAIN_EXISTING_GEOMETRY_NOT_A_FULL_BLOCK',
                    reasons=[],edit_scale=False)
    if profile!='two-bank-multisection-panel-block':
        raise ValueError('unknown requested housing topology')
    reasons=[]
    def reason(code,actual,required):
        reasons.append(dict(code=code,actual=actual,minimum_for_model=required))
    if measured['envelope_cm'][1]<MIN_DEPTH:
        reason('INSUFFICIENT_SOURCE_DEPTH',measured['envelope_cm'][1],MIN_DEPTH)
    if measured['max_modeled_units_per_floor']<MIN_SECTION_UNITS:
        reason('INSUFFICIENT_DWELLINGS_PER_SECTION_FLOOR',measured['max_modeled_units_per_floor'],MIN_SECTION_UNITS)
    if measured['modeled_core_count']<MIN_SECTIONS:
        reason('NO_SECOND_SOURCE_BOUND_SECTION',measured['modeled_core_count'],MIN_SECTIONS)
    return dict(status='REJECT_LAYOUT_WITHOUT_MUTATING_SOURCE' if reasons else 'DIMENSION_SCREEN_ONLY_NEEDS_NEW_GEOMETRY_PROOF',
                reasons=reasons,edit_scale=False)

def audit(h,base):
    draft=base['raw_development_collision_solids']
    if sha(h)!=ROWS[h['parcel_id'][:4]] or sha(base)!=h['base_raw_sha256']:
        raise ValueError('house or exterior differs from pinned geometries')
    w,d=h['source_width_depth_cm']
    base_slab=next(s for s in draft if s['role']=='base-slab')
    roof=next(s for s in draft if s['role']=='roof-slab')
    coords=base_slab['corners_xz_numerator_cm']
    import math
    raw_w=math.isqrt(sum((a-b)**2 for a,b in zip(coords[0],coords[1])))//base_slab['xz_denominator']
    raw_d=math.isqrt(sum((a-b)**2 for a,b in zip(coords[0],coords[3])))//base_slab['xz_denominator']
    if (w,d)!=(raw_w,raw_d):
        raise ValueError('envelope and source base slab disagree')
    src_y=base_slab['y_range_cm'][1]
    stacks={}
    for s in h['raw_development_collision_solids']:
        if s['role']=='bearing-deck-with-framed-core':
            lo,hi=s['y_range_cm']
            if hi in stacks and stacks[hi]!=lo:
                raise ValueError('inconsistent supported deck soffits')
            stacks[hi]=lo
    if len(stacks)!=h['floors']-1:
        raise ValueError('overlay stair deck is incomplete')
    datums=[src_y,*sorted(stacks)]
    clear=[stacks[n]-y for y,n in zip(datums,datums[1:])]+[roof['y_range_cm'][0]-datums[-1]]
    areas={}
    units=[]
    for i in range(h['floors']):
        rr=[r for r in h['room_program'] if r['floor']==i]
        areas[str(i)]={r['use']:r['area_cm2'] for r in rr}
        units.append(sum(r['use']=='apartment-entrance-hall' for r in rr))
    report=dict(parcel_id=h['parcel_id'],source_raw_sha256=sha(base),interior_raw_sha256=sha(h),
        source_epoch=h['source_epoch'],envelope_cm=[w,d],gross_floor_envelope_cm2=w*d,
        source_actual_footprint_xz_numerator_cm=coords,source_xz_denominator=base_slab['xz_denominator'],
        modeled_core_count=1,max_modeled_units_per_floor=max(units),floor_storeys=h['floors'],
        floor_to_floor_cm=[b-a for a,b in zip(datums,datums[1:])],clear_structural_soffit_cm=clear,
        top_of_roof_above_entry_cm=roof['y_range_cm'][1]-src_y,stair=h['stair_profile'],
        active_outer_leaf_clear_cm=h['doors'][0]['clear_opening_cm'],
        apt_hall_clear_width_cm=min(r['clear_width_cm'] for r in h['room_program'] if r['use']=='apartment-entrance-hall'),
        room_areas_by_floor_cm2=areas)
    # Dimension comparisons are edition-scoped; not applied to unknown project calendar/climate.
    f0=areas['0']
    report['early_62_comparison_only']={
        'living_vs_15m2_delta_cm2':f0['living']-150000,'kitchen_vs_6m2_delta_cm2':f0['kitchen']-60000,
        'hall_vs_130cm_turned_delta_cm':report['apt_hall_clear_width_cm']-130,
        'stair_vs_105cm_delta_cm':h['stair_profile']['min_width_cm']-105,
        'soffit_vs_250cm_target_delta_cm':[v-250 for v in clear],
        'no_finished_ceiling_claim':True}
    report['later_71_comparison_only']={
        'living_vs_15m2_delta_cm2':f0['living']-150000,'kitchen_vs_7m2_delta_cm2':f0['kitchen']-70000,
        'hall_vs_140cm_delta_cm':report['apt_hall_clear_width_cm']-140,
        'stair_vs_105cm_delta_cm':h['stair_profile']['min_width_cm']-105,
        'published_as_obligation':False}
    report['profile_gate']=assess_next_profile(report,'two-bank-multisection-panel-block')
    return report

def build(raw,assignments,index):
    obj=historic(raw,assignments,index)
    if sha(obj)!=EXPECTED:
        raise ValueError('HEN3 historical manifest does not match preserved input')
    _,_,_,load=open_ensemble(raw,assignments,index)
    rows=[audit(h,load(h['parcel_id'])[0]) for h in obj['houses']]
    return dict(schema='STRATA_A05_DEV_HOUSE_DIMENSION_AUDIT_V1',
        historical_manifest_sha256=EXPECTED,calendar_and_climate_assigned=False,
        larger_plan_design_brief={'minimum_depth_cm':MIN_DEPTH,'parts_cm':SECTION_DEPTH_PARTS,
                                  'minimum_section_cores':MIN_SECTIONS,'minimum_units_per_section_floor':MIN_SECTION_UNITS,
                                  'not_a_historical_norm':True},
        houses=rows,original_bytes_replaced=False,runtime_changes=False)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','cohort_index'):
        parser.add_argument(name,type=Path)
    p=parser.parse_args()
    print(canonical(build(p.archive.read_bytes(),p.assignments.read_bytes(),p.cohort_index.read_bytes())).decode())
