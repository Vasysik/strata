"""Install only the gated A02 gpu path; this script cannot start an interior session."""
from pathlib import Path
import shutil
from stage_successor_entry import one

def patch_fixed_interior_renderer(out):
    out=Path(out)
    r=out/"render/renderer.js"
    src=one(r.read_text(),'c.kind==="successor-exterior"?2:c.kind==="road"?3:0',
            '(c.kind==="successor-exterior"||c.kind==="successor-interior-static"||c.kind==="successor-interior-leaf")?2:c.kind==="road"?3:0')
    src=one(src,'c.kind==="successor-exterior"?{domain:c.domain,parcel:c.parcel,materialPage:c.materialPage}:{}',
            '''c.kind==="successor-exterior"?{domain:c.domain,parcel:c.parcel,materialPage:c.materialPage}:
     c.kind==="successor-interior-static"||c.kind==="successor-interior-leaf"?{
      doorId:c.doorId,doorState:c.doorState,interiorRevision:c.interiorRevision,stageId:c.stageId,
      sourceOverlaySha256:c.sourceOverlaySha256,materialPage:c.materialPage
     }:{}''')
    r.write_text(src)
    p=out/"render/records.mjs"
    src=one(p.read_text(),"export async function projectScene(w, spec) {","""export async function projectScene(w, spec) {
    if(spec?.successorInterior){
        const setup=spec.successorInterior;
        if(setup.basement!==undefined)throw Error("No unsupported basement replacement");
        const {projectInterior}=await import("../agc4-interior-layer.mjs");
        const base=await projectScene(w,{successorEnsemble:spec.successorEnsemble});
        return projectInterior(base,setup);
    }""")
    p.write_text(src)
    here=Path(__file__).parent
    for f in ("authored-interior-source.mjs","interior-admission.mjs","interior-projection.mjs","interior-materials.mjs","agc4-interior-layer.mjs"):
        shutil.copyfile(here/f,out/f)
