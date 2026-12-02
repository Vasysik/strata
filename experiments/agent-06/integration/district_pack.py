"""Pack actual lot profiles for A02/A10 streamed gameplay; no canonical changes."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from acoustics import MATERIALS, room_metadata
from c1_gallery import id_text

def need(ok,message):
    if not ok:
        raise ValueError(message)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def doc(path):
    need(path.stat().st_size<=64*1024**2,"JSON input too large")
    return json.loads(path.read_bytes())

def put(path,data):
    path.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")

def pack(genesis,history,native,out,plans,requested=None,reverse=False,exposure=850):
    h=doc(history/"history.json")
    idx=doc(history/"records.json")
    world=id_text(idx["world"])
    need(h["world"]==world and h["manifest"]==(genesis/"manifest.bin").read_bytes().hex(),"history manifest identity")
    need(hashlib.sha256(b"STRATA/world/C1\0"+(genesis/"manifest.bin").read_bytes()).hexdigest()==world,"world identity")
    final=h["epochs"][-1]
    all_lots={id_text(p["id"]):p for p in final["parcels"]}
    need(len(all_lots)==len(final["parcels"]),"duplicate final lot")
    selected=set(requested) if requested else set(all_lots)
    need(1<=len(selected)<=64 and selected<=set(all_lots),"choose bounded window of existing lots")
    need(not requested or len(requested)==len(selected),"duplicate selected lot")
    graphs={tuple(g["region"]):g for g in idx["graphs"]}
    need(len(graphs)==len(idx["graphs"]),"duplicate history region")
    events={id_text(e["id"]):e for e in h["events"]}
    need(len(events)==len(h["events"]),"duplicate history event")
    root=out.resolve()
    root.mkdir(parents=True,exist_ok=False)
    pages=root/"profiles"
    pages.mkdir()
    args=[genesis/x for x in ("manifest.bin","generator.txt","params.txt")]
    groups={}
    for id_ in sorted(selected,reverse=reverse):
        groups.setdefault(tuple(all_lots[id_]["region"]),[]).append(id_)
    for region,ids in groups.items():
        g=graphs[region]
        name=g["file"]
        need(Path(name).name==name,"unsafe graph path")
        subprocess.run([str(native),*map(str,args),str(history/name),str(exposure),str(pages),*ids],check=True)
    profiles=[]
    for id_ in sorted(selected):
        p=all_lots[id_]
        profile=doc(pages/id_/"profile.json")
        e=events[id_text(p["history"])]
        build=events[id_text(profile["build_event"])]
        graph=graphs[tuple(p["region"])]
        need(profile["world"]==world and profile["parcel"]==id_ and profile["history"]==p["history"]
             and profile["history_source"]==graph["hash"] and profile["final_epoch"]==final["epoch"],"C1 history/catalog mismatch")
        need(e["parcel"]==id_ and build["parcel"]==id_ and build["kind"]==6 and build["epoch"]==profile["birth_epoch"],"build event identity")
        need(profile["age_years"]==p["age_years"] and profile["maintenance"]==p["maintenance"] and profile["abandoned"]==p["abandoned"],"C1 final state differs from A04")
        center=[(p["footprint"][0][k]+p["footprint"][1][k])//2 for k in (0,2)]
        need(profile["center_cm"]==center,"A04 lot center differs from C1 anchor")
        for f,expected,n in (("albedo.rgba",profile["albedo_sha256"],332928),("roughness.r8",profile["roughness_sha256"],83232)):
            q=pages/id_/f
            need(q.stat().st_size==n and sha(q)==expected,"atlas bytes")
        query=(pages/id_/"terrain-query.c1").read_bytes()
        need(hashlib.sha256(b"STRATA/record/C1\0"+(1).to_bytes(2,"little")+query).hexdigest()==profile["terrain_source"],"A03 record hash")
        if id_==idx["selected_parcel"]:
            need(query==(history/"selected-terrain-query.bin").read_bytes() and profile["terrain_source"]==idx["terrain_query_hash"],"selected query differs")
        profiles.append(profile)
    bindings=[]
    for path in plans:
        plan=json.loads(subprocess.check_output([str(native),"bind",*map(str,args),str(path)],text=True))
        need(plan["world"]==world and plan["parcel"] in selected and plan["history"]==all_lots[plan["parcel"]]["history"],"A05 plan not in actual lot window")
        source=id_text(plan["source_hash"])
        need(not any(x["source_hash"]==source for x in bindings),"duplicate A05 plan")
        rooms=room_metadata(plan.pop("rooms"))
        acoustic=dict(schema="strata-a06-acoustics-v1",world=world,building=plan["building"],source_hash=source,
                      materials=MATERIALS,rooms=rooms,caveat="heuristic empty-room hints; actual A05 bounds; mixer/occlusion owned by A10")
        audio=pages/plan["parcel"]/("acoustics-"+source+".json")
        put(audio,acoustic)
        plan["acoustics"]={"path":audio.relative_to(root).as_posix(),"sha256":sha(audio)}
        bindings.append(plan)
    # Proposed render-only repeat scales. No remap of C1 IDs; A02 must
    # explicitly support these scales before a multi-lot visual pass.
    catalog=dict(schema="strata-a06-district-v1",world=world,profile_version=4,atlas_version=3,
                 scope="render-only material window; no generated geometry",
                 width=408,height=204,tile=64,gutter=2,final_row=2,visual_exposure=exposure,
                 proposed_repeat_cm={"1":300,"2":200,"3":600,"4":200,"5":200,"6":300},
                 repeat_scope="proposed successor A02 shader input; not applied by 004 renderer",
                 history_sha256=sha(history/"history.json"),records_sha256=sha(history/"records.json"),
                 profiles=profiles,bindings=sorted(bindings,key=lambda x:x["source_hash"]))
    put(root/"district-materials.json",catalog)
    shutil.copyfile(HERE/"district-materials.mjs",root/"district-materials.mjs")
    print("actual lots:",len(profiles),"actual plans:",len(bindings),"index:",sha(root/"district-materials.json"))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("genesis","history","native","out"):
        p.add_argument(name,type=Path)
    p.add_argument("--plans",nargs="*",type=Path,default=[])
    p.add_argument("--lots",nargs="+")
    p.add_argument("--reverse",action="store_true")
    p.add_argument("--exposure",type=int,required=True)
    a=p.parse_args()
    need(0<=a.exposure<=1000,"visual exposure")
    pack(a.genesis.resolve(),a.history.resolve(),a.native.resolve(),a.out,a.plans,a.lots,a.reverse,a.exposure)

if __name__=="__main__":
    main()
