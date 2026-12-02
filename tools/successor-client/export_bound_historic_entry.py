"""Selected authentic 08da closure invocation; no cached visual payloads on disk."""
import argparse,io,json,zipfile
from pathlib import Path
from export_dev_historic_houses import SOURCE,ASSIGN,ROSTER,canonical,model,sha,require,open_ensemble,open_cluster,Tile

def build(raw,assignments,cohort):
    require(sha(raw)==SOURCE and sha(assignments)==ASSIGN,'wrong original native metro planning source')
    parcel='08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3'
    require(parcel in ROSTER,'Unapproved historic parcel')
    _,_,_,load=open_ensemble(raw,assignments,cohort)
    base,kind=load(parcel)
    require(kind=='longitudinal-panel-with-open-rear','original historic shell required')
    _,_,sites=open_cluster(raw,assignments)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        t=Tile(z.read('-1_0/nature.bin'),z.read('-1_0/metro.tsv').decode().splitlines()[0].split('\t'))
    house=model(sites[parcel],base,t)
    return base,house
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('archive','assignments','cohort'):p.add_argument(n,type=Path)
    a=p.parse_args()
    print(canonical(build(a.archive.read_bytes(),a.assignments.read_bytes(),a.cohort.read_bytes())).decode())
