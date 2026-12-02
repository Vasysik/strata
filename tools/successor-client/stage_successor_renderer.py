"""Apply a successor-only projection and audit hook to the exact A02 renderer stage."""
from hashlib import sha256
from pathlib import Path
import argparse

def one(text,old,new):
    if text.count(old)!=1:
        raise ValueError(f"Exact A02 hook anchor absent or ambiguous: {old[:90]}")
    return text.replace(old,new)

def patch_a02(site):
    site=Path(site)
    renderer=site/"render"/"renderer.js"
    records=site/"render"/"records.mjs"
    if sha256(renderer.read_bytes()).hexdigest() != "934aaf5449f928d6be1b915b22cce6686df84c1fd865a3cdcf19787a9775e3c7" or sha256(records.read_bytes()).hexdigest() != "b5234e6e416ac31fbbf7d75b8261cb32da616e4eb1d79d399aeb26acf85c571a":
        raise ValueError("Successor projection requires the exact pinned A02 build")
    rec=one(records.read_text(),"export async function projectScene(w, spec) {","""export async function projectScene(w, spec) {
    if(spec?.successorPrism){
        const {projectSuccessorPrism}=await import("./successor-prism-render.mjs");
        return projectSuccessorPrism(w,spec,projectScene);
    }""")
    ren=renderer.read_text()
    ren=one(ren, 'c.kind==="road"?{domain:c.domain,terrainHash:c.terrainHash,materialPage:0}:{}',
            'c.kind==="road"?{domain:c.domain,terrainHash:c.terrainHash,materialPage:0}:c.kind==="successor-exterior"?{domain:c.domain,parcel:c.parcel,materialPage:c.materialPage}:{}')
    ren=one(ren, 'return m.domain?{domain:m.domain,canonicalWorld:false,contextId:m.contextId,terrainWorldId:m.terrainWorldId,planHashes,tileHashes}:',
            'return m.domain?{domain:m.domain,canonicalWorld:false,contextId:m.contextId,terrainWorldId:m.terrainWorldId,planHashes,tileHashes,...(m.domain==="DEV-PRISM-v1"?{rawHashes:[...new Set(rows.filter(b=>b.kind==="successor-exterior").map(b=>b.sourceHash))].sort()}:{} )}:')
    ren=one(ren, 'projection.manifest.domain?{domain:"DEV-CITY-v1",canonicalWorld:false',
            'projection.manifest.domain?{domain:projection.manifest.domain,canonicalWorld:false')
    ren=one(ren, 'return plans(a)!==null&&plans(a)===plans(b)&&tiles(a)===tiles(b);',
            '''const raws=c=>!Object.hasOwn(c,"rawHashes")?null:
  (Array.isArray(c.rawHashes)&&c.rawHashes.every(h=>typeof h==="string"&&/^[a-f0-9]{64}$/.test(h))&&new Set(c.rawHashes).size===c.rawHashes.length?JSON.stringify([...c.rawHashes].sort()):false);
 return plans(a)!==null&&plans(a)===plans(b)&&tiles(a)===tiles(b)&&raws(a)!==false&&raws(a)===raws(b);''')
    ren=one(ren, 'updating=false, disposed=false;', 'updating=false, disposed=false;\nif(options.startPaused===true)stopped=true;')
    ren=one(ren, 'state.frames++;state.drawCalls=visible.length;', 'state.frames++;state.drawCalls=visible.length;\n  if(manifest?.domain==="DEV-PRISM-v1")state.visibleRawParcels=visible.filter(c=>c.kind==="successor-exterior").map(c=>c.parcel);')
    source=Path(__file__).with_name("successor-prism-render.mjs").read_bytes()
    records.write_text(rec)
    renderer.write_text(ren)
    (site/"render"/"successor-prism-render.mjs").write_bytes(source)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("site",type=Path)
    patch_a02(p.parse_args().site)
