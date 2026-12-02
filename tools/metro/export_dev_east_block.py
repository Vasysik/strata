"""On-demand architecture from the real east #47 district, not a catalog.

Select a contiguous dry C1 block with housing, employment and service potential.
Generate only requested parcels from native assignment receipts. Neither the old
district nor the route across partially wet cells is admitted by this producer.
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from audit_lot_assignments import verify
from export_dev_adjacent_source import World
from export_dev_causal_block import ensure_inside_source, model_public
from export_dev_exteriors import BytesTable, check_world_solids, generate, positive_overlap
from export_dev_terrain_c1 import build as terrain, canonical, digest, producer_hash
from verify_seam_approaches import require
from verify_seam_profile import coords

REGION = (0, 0)
DISTRICT = 0
CHUNK_CM = 10000
SCHEMA = "STRATA_A00_DEV_EAST_BLOCK_V1"
ASSIGNMENT_SHA = "4a1ef459d24114a1ae978749cd6420fe80889df8ea2c9b84ecda934f02f399a2"


def rect_keys(rect):
    a,b,c,d=rect
    return [(x,z) for x in range(a,c+1) for z in range(b,d+1)]


def inside(site,rect):
    points=site["ordered_corners_xz_cm"]+[site["road_attachment_xz_cm"],site["entrance_xz_cm"]]
    return all(inside_rect(point,rect) for point in points)


def inside_rect(point,rect):
    x,z=point
    a,b,c,d=rect
    return a*CHUNK_CM<=x<(c+1)*CHUNK_CM and b*CHUNK_CM<=z<(d+1)*CHUNK_CM


def street_components(streets,rect):
    # Exact existing street junctions; did not manufacture extra edges or reassign lots.
    parents={}
    def root(p):
        while p in parents and parents[p]!=p:
            p=parents[p]
        return p
    nodes={}
    for name,row in sorted(streets.items()):
        if int(row[1])!=DISTRICT:
            continue
        a,b=map(coords,row[5].split(";"))
        if not (inside_rect(a,rect) and inside_rect(b,rect)):
            continue
        l,r=sorted((root(a),root(b)))
        parents[r]=l
        nodes[name]=a
    groups={}
    for name,p in nodes.items():
        groups.setdefault(root(p),set()).add(name)
    return sorted(groups.items())



class EastBlock:
    def __init__(self, raw, assignments, code_sha):
        self.world=World(raw)
        tile,context,plan_sha,streets,buckets,metrics,_=self.world.region(*REGION)
        require(hashlib.sha256(assignments).hexdigest()==ASSIGNMENT_SHA,
                "untrusted native east assignment stream")
        self.tile=tile
        table=self.world.archive.read("0_0/metro.tsv")
        assigned=verify(BytesTable(table),BytesTable(assignments))
        require(assigned==len({r[2] for rows in buckets.values() for r in rows}),
                "incomplete native east assignment stream")
        self.events={r[2]:r for line in assignments.decode().splitlines()[1:] if (r:=line.split("\t"))}
        candidates={}
        for key in sorted(buckets):
            for s in self.world.sites(*key)["sites"]:
                if s["district"]!=DISTRICT or s["support_blocker"]:
                    continue
                a,b=s["street_endpoints_xz_cm"]
                candidates[s["parcel_id"]]={**s,"street_heading_xz":(b[0]-a[0],b[1]-a[1])}
        require(candidates,"no actual eastern district sites")
        occupied={tuple(v//CHUNK_CM for v in s["entrance_xz_cm"]) for s in candidates.values()}
        lo_x=min(p[0] for p in occupied)
        lo_z=min(p[1] for p in occupied)
        hi_x=max(p[0] for p in occupied)
        hi_z=max(p[1] for p in occupied)
        ready={}
        for x in range(lo_x,hi_x+1):
            for z in range(lo_z,hi_z+1):
                try:
                    self.world.ground_chunk(x,z,code_sha)
                except ValueError as e:
                    ready[x,z]=str(e)
                else:
                    ready[x,z]=None
        # Source-driven local selection: require a defensible mixed block and prioritize
        # a wider mix before candidate count, then prefer compact contiguous coverage.
        rectangles=[]
        for x in range(lo_x,hi_x+1):
            for z in range(lo_z,hi_z+1):
                for nx in range(x,min(hi_x,x+2)+1):
                    for nz in range(z,min(hi_z,z+2)+1):
                        rect=(x,z,nx,nz)
                        keys=rect_keys(rect)
                        if any(ready[key] is not None for key in keys):
                            continue
                        fitting={p:s for p,s in candidates.items() if inside(s,rect)}
                        for node,roads in street_components(streets,rect):
                            admitted={p:s for p,s in fitting.items() if s["street_id"] in roads}
                            uses=Counter(s["organic_purpose"] for s in admitted.values())
                            if not uses["housing"] or not (uses["public"] or uses["workshop"]):
                                continue
                            score=(-len(uses),-len(admitted),len(keys),rect,node)
                            rectangles.append((score,rect,node,roads,admitted))
        require(rectangles,"no contiguous dry mixed-use block in genuine east district")
        _,rect,node,roads,self.sites=min(rectangles,key=lambda r:r[0])
        self.terrain=terrain(raw,list(rect),code_sha)
        self.meta={
            "schema":SCHEMA,"region_xz":REGION,"district":DISTRICT,"planning_context":context,
            "plan_sha256":plan_sha,"nature_sha256":tile.sha,"native_assignments_verified":assigned,
            "assignments_sha256":ASSIGNMENT_SHA,
            "district_source_fabric":metrics[DISTRICT],
            "terrain_rect_chunks":rect,"terrain_carrier_content_sha256":self.terrain["content_sha256"],
            "source_world_id":self.terrain["experimental_source_world_id"],
            "source_street_component_root_xz_cm":node,"source_street_component_ids":sorted(roads),
            "block_selection":"connected source street network, mixed uses, candidate count, compact all-dry C1 window up to 3x3",
            "indexed_parcels":sorted(self.sites),"a05_admitted":False,"a07_admitted":False,
            "cross_region_link_admitted":False,
        }

    def load(self,parcel):
        require(parcel in self.sites,"parcel not in independently selected dry east block")
        site=self.sites[parcel]
        receipt=self.events[parcel]
        draft=(model_public if site["organic_purpose"]=="public" else generate)(site,receipt,self.tile)
        solids=draft["raw_development_collision_solids"]
        ensure_inside_source(site["ordered_corners_xz_cm"],solids)
        check_world_solids(solids)
        return draft

    def cohort(self):
        drafts={}
        rejected={}
        for p in self.meta["indexed_parcels"]:
            try:
                drafts[p]=self.load(p)
            except ValueError as e:
                rejected[p]=str(e)
        polys=[self.sites[p]["ordered_corners_xz_cm"] for p in drafts]
        require(not any(positive_overlap(a,b) for i,a in enumerate(polys) for b in polys[:i]),
                "occupied source polygons intersect")
        uses=Counter(v["decision"]["purpose"] for v in drafts.values())
        require(uses["housing"]>0 and (uses["workshop"]>0 or uses["public"]>0),
                "selected block cannot generate mixed geometry from its authentic inputs")
        out={**self.meta,"built_count":len(drafts),"rejects":rejected,"drafts":drafts,
             "stats":{"purpose":dict(uses),"grammar":dict(Counter(v["decision"]["grammar"] for v in drafts.values())),
                      "levels":dict(Counter(v["decision"]["levels"] for v in drafts.values())),
                      "triangles":sum(len(v["triangles_with_material"]) for v in drafts.values()),
                      "raw_solids":sum(len(v["raw_development_collision_solids"]) for v in drafts.values())}}
        out["content_sha256"]=digest(b"STRATA/a00-dev-east-block/v1",out)
        return out


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive",type=Path)
    ap.add_argument("assignments",type=Path)
    ap.add_argument("mode",choices=("index","terrain","parcel","cohort"))
    ap.add_argument("--parcel")
    args=ap.parse_args()
    ea=EastBlock(args.archive.read_bytes(),args.assignments.read_bytes(),producer_hash(Path(__file__).parent))
    if (args.mode=="parcel") != bool(args.parcel):
        ap.error("--parcel required exactly in parcel mode")
    modes={"index":lambda:ea.meta,"terrain":lambda:ea.terrain,"parcel":lambda:ea.load(args.parcel),
           "cohort":ea.cohort}
    print(canonical(modes[args.mode]()).decode())
