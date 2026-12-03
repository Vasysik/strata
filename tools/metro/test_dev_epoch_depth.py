"""Reproduce the exact real east district and independently replay all ED1 deltas."""
from pathlib import Path
import sys
from export_dev_epoch_depth import (bind, produce, canonical, digest, sha256, HOST, HOUSE, PLANS)

EXPECTED = {
    "continue":(25,"a8750b745a5cd5bc46757c9189bc4d09b40d0ce3feca5fc466960f330479cf27"),
    "freeze-annex":(22,"a153e3105eb8425fcc4dc71b945dfa064d0857a3ef897ce12c8e9bb2b488f340"),
    "retire":(28,"acc25f3675822c343fc69787beaeb6dcd11da9b8ed389303053507fb49096895"),
    "reuse-host":(34,"0d611ca5fe0ee16e47f0bb416d1a4de79df46a612444709e9cc8f11c738a0dbd"),
    "clear-lot":(35,"38e0dc5f4cc3c8018e34bf73c9a4288c649ed0f7219dc0b0f4c76cf63d9e0fb0")}

def fails(fn,part):
    try:
        fn()
    except ValueError as ex:
        assert part in str(ex),(part,str(ex))
    else:
        raise AssertionError("did not reject: "+part)

def verify(raw,tsv):
    source=bind(raw,tsv)
    pre=[sha256(i).hexdigest() for i in (raw,tsv)]
    def solid_ids(rows):
        return {digest(b"STRATA/ED1/solid",row) for row in rows}
    initial,expanded=[solid_ids(st["geometry"]["raw_development_collision_solids"]) for st in source["v"]["stages"]]
    all_housing=solid_ids(source["h"]["prototype"]["raw_development_collision_solids"])
    shared_h=None
    for p in PLANS:
        result=produce(source,p)
        count,wanted=EXPECTED[p]
        assert len(result["events"])==count and sha256(canonical(result)).hexdigest()==wanted,p
        assert result["calendar_mapping"] is None and len(result["components"])==618
        assert all(k==digest(b"STRATA/ED1/solid",v) for k,v in result["components"].items())
        use,sets,prev={},{HOST:set(),HOUSE:set()},{}
        previous_clock={k:[] for k in sets}
        house_events=[]
        for ev in result["events"]:
            lot,kind=ev["parcel"],ev["kind"]
            assert ev["previous"]==prev.get(lot) and previous_clock[lot]<ev["clock"]
            previous_clock[lot]=ev["clock"];prev[lot]=ev["id"]
            was=sets[lot];add=set(ev["add"]);remove=set(ev["remove"])
            assert remove<=was and not add&was and not add&remove
            sets[lot]=(was-remove)|add
            assert sets[lot]<=result["components"].keys()
            assert len(sets[lot])==ev["solids"] and digest(b"STRATA/ED1/set",sorted(sets[lot]))==ev["solid_set_sha256"]
            assert not ev["produced_route"] and ev["source_capacity_delta"]==0 and ev["source_use"]==source["lots"][lot][5]
            if ev["closed_fence_xz_cm"] is not None:
                assert ev["closed_fence_xz_cm"]==result["original_lot_boundaries_xz_cm"][lot]
                assert ev["gate_policy"]=="closed-perimeter"
            if lot==HOUSE:
                house_events.append(ev)
                if kind.startswith("housing-storey-"):
                    assert add and not remove and ev["gate_policy"]=="worksite-only"
            else:
                use[kind]=(sets[lot].copy(),ev)
        if shared_h is None: shared_h=house_events
        assert house_events==shared_h and sets[HOUSE]==all_housing and len(all_housing)==576
        assert len(result["source"])==2 and len(result["district_frames"])==7
        assert use["host-released"][0]==initial
        if p=="freeze-annex":
            remains=use["annex-stopped-at-slab"][0]
            assert initial<remains and remains!=expanded and "internal-opening-formed" not in use
            assert not any(result["components"][k]["role"]=="stage-two-roof" for k in remains)
        else:
            assert initial<use["annex-weather-tight-host-still-sealed"][0]
            assert use["annex-connected"][0]==expanded
            assert (initial-expanded).isdisjoint(use["internal-opening-formed"][0])
            assert (initial-expanded)<=use["annex-weather-tight-host-still-sealed"][0]
        if p=="continue": assert sets[HOST]==expanded and "site-fenced" not in use
        if p=="retire": assert sets[HOST]==expanded and use["site-fenced"][1]["modeled_use"] is None
        if p in ("reuse-host","clear-lot"):
            assert use["original-host-retained"][0]==initial and use["wing-stripped-to-slab"][0]>initial
        if p=="reuse-host":
            assert sets[HOST]==initial and use["host-reused-for-storage"][1]["source_use"]=="workshop"
        if p=="clear-lot":
            assert not sets[HOST] and use["lot-cleared-boundary-retained"][1]["closed_fence_xz_cm"]
        assert prev==result["terminal_by_parcel"]
        print(p, count, wanted)
    assert [sha256(i).hexdigest() for i in (raw,tsv)]==pre
    fails(lambda:produce(source,None),"explicit")
    # Negative evidence must not silently authorize closure. This is a gate test,
    # not release evidence: the successful outputs above used the unaltered bytes.
    new_e={k:list(r) for k,r in source["e"].items()}; new_e[6][8]="1"
    fails(lambda:produce({**source,"e":new_e},"retire"),"no depletion")
    fails(lambda:bind(raw,tsv+b"\n"),"untrusted native")
    # Reordering lookup maps must not alter local/district time or event ids.
    reordered={**source,**{k:dict(reversed(list(source[k].items()))) for k in ("e","f","lots")}}
    assert canonical(produce(reordered,"reuse-host"))==canonical(produce(source,"reuse-host"))
    print("PASS native east district; replay, shared-prefix/cross-site isolation, geometry, access gates, negative evidence and opt-in.")

if __name__=="__main__":
    verify(*(Path(p).read_bytes() for p in sys.argv[1:3]))
