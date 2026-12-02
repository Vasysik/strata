"""Real #47 archive regression; no synthetic successful site or route."""
import hashlib
import math
from pathlib import Path
import random
import sys

from export_dev_adjacent_source import World, alternate
from export_dev_local_alignment import Source
from export_dev_terrain_c1 import build, canonical, producer_hash


def expect_error(fn, text):
    try:
        fn()
    except ValueError as e:
        assert text in str(e)
    else:
        raise AssertionError(f"missing refusal: {text}")


def run(raw, code):
    cold = World(raw)
    regions = ((-1,0),(0,0),(1,0),(15,-1))
    # Independent discovery from original rows; no curated lists or offsets.
    import io
    import zipfile
    groups = {}
    original = set()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for rx,rz in regions:
            lines = z.read(f"{rx}_{rz}/metro.tsv").decode().splitlines()
            for line in lines:
                row = line.split("\t")
                if row[0] != "L":
                    continue
                x,z0=map(int,row[8].split(";")[1].split(","))
                groups.setdefault((x//10000,z0//10000),[]).append(row[2])
                assert row[2] not in original
                original.add(row[2])
    keys=sorted(set(groups)|{(-1,4),(0,4),(0,5),(-1,5)})
    expected={key:canonical(cold.sites(*key)) for key in keys}
    randomized=keys[:]
    random.Random(4719).shuffle(randomized)
    warm=World(raw)
    found=set()
    for key in randomized:
        chunk=warm.sites(*key)
        assert canonical(chunk)==expected[key]
        ids={s["parcel_id"] for s in chunk["sites"]}
        assert ids==set(groups.get(key,())) and not found & ids
        found.update(ids)
    assert len(found)==1244 and found==original
    east=cold.sites(9,5)["districts"][0]
    west=cold.sites(-10,5)["districts"][1]
    assert east["purpose_count"]=={"housing":131,"workshop":20,"public":8}
    assert west["purpose_count"]=={"housing":166,"workshop":26,"public":15}
    assert east["street_heading_count"]=={"axis":169,"diagonal_45":87}
    assert west["street_heading_count"]=={"axis":180,"diagonal_45":76}
    expect_error(lambda: cold.sites(80,0),"absent")
    expect_error(lambda: World(raw[:-1]+bytes([raw[-1]^1])),"untrusted")
    frozen=build(raw,[-11,4,-8,5],code)
    assert frozen["content_sha256"]=="b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896"
    for chunk in frozen["chunks"]:
        assert canonical(cold.ground_chunk(*chunk["chunk"],code)["chunks"][0])==canonical(chunk)

    source=Source(raw,(-1,0),(0,0))
    a=alternate(warm,(-1,0),(0,0))
    line=a["centimeter_centerline_xz"]
    assert a["historic_gate_xz_cm"]==(0,80000) and not a["source_gate_modified"]
    assert a["crossing_xz_cm"]==(0,55000) and line.count((0,55000))==1
    assert line[0]==(-100000,50000) and line[-1]==(90000,60000)
    assert a["content_sha256"]=="7a6f984424bf0f8e80f44a308c4b02339bd9f15b8bb15803b8789dd051899bb1"
    assert not any(source.deny(x,y) for x,y in zip(line,line[1:]))
    assert source.deny((-500,65000),(500,65000))=="wet/high-risk source triangle"
    assert source.deny(line[0],line[-1]) is not None
    refused=[]
    for key in a["swept_candidate_chunks_xz"]:
        try:
            warm.ground_chunk(*key,code)
        except ValueError as e:
            assert "water or unresolved" in str(e)
            refused.append(key)
    assert refused==[(-4,4),(-3,4),(-2,5),(-1,5),(3,5),(4,4),(4,5),(5,4),(6,4),(7,4),(9,6)]
    assert not a["physical_transport_accepted"]
    length=sum(math.dist(x,y) for x,y in zip(line,line[1:]))/100
    print(f"1244 authentic sites across four source regions, order parity; alternate {length:.2f}m; "
          f"{len(refused)}/{len(a['swept_candidate_chunks_xz'])} full C1 windows correctly refused")


if __name__ == "__main__":
    run(Path(sys.argv[1]).read_bytes(),producer_hash(Path(__file__).parent))
