"""Emit one exact admission-bound opaque finish source bundle (not collision input)."""
from pathlib import Path
import sys
from export_dev_historic_houses import build as houses,open_ensemble,canonical,sha,require
from export_dev_08da_interior_contours import build as inside08
from export_dev_west_interior_contours import pick as insidewest
from export_dev_west_block_coverage import palette

def build_inputs(raw,tsv,index):
    hs=houses(raw,tsv,index)['houses'];_,_,_,load=open_ensemble(raw,tsv,index)
    return hs,load

def bundle(key,raw,tsv,index,hs,load):
    selected=[h for h in hs if h['parcel_id'].startswith(key)]
    require(len(selected)==1,'missing native shell')
    h=selected[0];parcel=h['parcel_id'];original,_=load(parcel)
    interior=inside08(raw,tsv,index) if key=='08da' else insidewest(h,original)
    facade=palette(original,h)
    old={'08da':'48c3df1672971ab26e6b450452985ed78a689c4782f3a793e38f5af3b2fdd906','b481':'c89a1b68afad24eed6e7e56a9417f754aa12aef7d874cdfd3143aa3bdf3d58ed','736c':'d4fa17b5b74cc5749f605e5f5d5631130446db4b357229a10bb269b8a029dbc6'}
    require(sha(canonical(interior))==old[key] and interior['parcel']==facade['parcel_id']==parcel,'admission mismatch')
    packet=dict(schema='STRATA_AGW2_RENDER_ONLY_FINISH_V1',parcel=parcel,interior=interior,facade=facade,
       interior_raw_sha256=old[key],facade_raw_sha256=sha(canonical(facade)),collision_added=False)
    return packet

def emit(key):
    raw,tsv,index=(Path(p).read_bytes() for p in sys.argv[1:])
    print(canonical(bundle(key,raw,tsv,index,*build_inputs(raw,tsv,index))).decode())

if __name__=='__main__':
    raw,tsv,index=(Path(p).read_bytes() for p in sys.argv[1:])
    hs,load=build_inputs(raw,tsv,index)
    keys=('08da','b481','736c');out={'agw2-finish-'+k+'.json':bundle(k,raw,tsv,index,hs,load) for k in keys}
    for k in keys:
        h=next(h for h in hs if h['parcel_id'].startswith(k))
        out['historic-08da.json' if k=='08da' else 'agw2-house-'+k+'.json']=h
    print(canonical(out).decode())
