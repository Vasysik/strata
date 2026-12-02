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
        const {token,basement,visualMeshes}=spec.successorInterior;
        if(basement!==undefined)throw Error("No unsupported basement replacement");
        const {appendFixedInterior}=await import("../interior-projection.mjs");
        const {authoredInteriorPage}=await import("../interior-materials.mjs");
        const base=await projectScene(w,{successorEnsemble:spec.successorEnsemble});
        const layer=await appendFixedInterior({base,token,visualMeshes,materialPage:authoredInteriorPage});
        return layer.projection;
    }""")
    p.write_text(src)
    here=Path(__file__).parent
    for f in ("authored-interior-source.mjs","interior-admission.mjs","interior-projection.mjs","interior-materials.mjs"):
        shutil.copyfile(here/f,out/f)
