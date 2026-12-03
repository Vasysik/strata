import assert from 'node:assert/strict';import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';import {createHash} from 'node:crypto';
const [root,fixtures]=process.argv.slice(2),player=path.join(root,'unified/player'),{livedLoader,localSight,attachLived,audited}=await import(pathToFileURL(path.resolve(player,'lived.mjs')));
const hash=v=>createHash('sha256').update(v).digest('hex');
const game=new URL('http://127.0.0.1/'),src=async url=>new Response(await fs.readFile(path.join(player,url.pathname)));
for(const [key,west,count] of [['b481',-12,457],['736c',-10,480]]){
 const [raw,overlay]=await Promise.all(['-base.json','-route-input.json'].map(n=>fs.readFile(path.join(fixtures,key+n))));
 const record=JSON.parse(overlay),model=JSON.parse(raw),parcel=record.parcel_id,sourceHash=hash(raw);
 const inGame={west,buildings:[{parcel,sourceHash,model,rawBytes:raw}],fixed:[{pin:{sha:hash(overlay),parcel,west,count,front:record.doors[0].door_id},record,bytes:overlay}]};
 const k=await livedLoader(game,src)(inGame);assert.equal(k.boxes.length,count);
 const [x,y,z]=k.stance,[X,Y,Z]=k.anchor;
 const p={accepted:true,grounded:true,crouch:false,recoveries:0,prisms:count,west,feet:[x,y,z],yaw:Math.atan2(X-x,-(Z-z)),pitch:Math.atan2(Y-y-163,Math.hypot(X-x,Z-z))};
 assert.equal(localSight(k,p)?.id,k.t.inspection_id,key);
 for(const d of [{accepted:false},{grounded:false},{crouch:true},{recoveries:1},{west:west+1},{prisms:count-1},{yaw:p.yaw+Math.PI},{feet:[x,y-280,z]},{feet:[x+60,y,z]},{feet:[x,y,z+80]}])assert.equal(localSight(k,{...p,...d}),null,key+JSON.stringify(d));
 assert.equal(localSight({...k,boxes:[...k.boxes,[x-9999,y+90,z-9999,x+9999,y+200,z+9999]]},p),null,'through-wall rays must fail');
 const base={chunks:[],verts:new Float32Array(),atlas:{pages:[]}};const v=await attachLived(base,k);assert.deepEqual(base.chunks,[]);assert.ok(v.verts.every(Number.isFinite));
 assert.deepEqual(v.chunks.map(c=>c.kind),key==='b481'?['agl1-household-mark','agl1-frontage']:['agl1-household-mark']);
 const leaf={doorId:k.a.room_door_id,sourceOverlaySha256:k.t.source.overlay_sha256,interiorRevision:8,doorState:'open'};
 const fixture={kind:'successor-interior-static',sourceOverlaySha256:k.t.source.overlay_sha256,interiorRevision:8};
 const gpu={sourceCatalog:{rawHashes:[sourceHash]},batches:[...v.chunks,leaf,fixture]};
 assert.equal(audited(k,gpu,8),true);
 for(const change of [{doorState:'closed'},{doorId:'missing'},{interiorRevision:9},{sourceOverlaySha256:'unpaired'}])assert.throws(()=>audited(k,{...gpu,batches:[...v.chunks,{...leaf,...change},fixture]},8));
 assert.throws(()=>audited(k,{...gpu,batches:[leaf,fixture]},8),'actual GPU must include trace geometry');
 const stale={...inGame,buildings:[{...inGame.buildings[0],sourceHash:'bad'}]};await assert.rejects(livedLoader(game,src)(stale),/pairing/);
 const tampered=async url=>new Response(Buffer.concat([Buffer.from(await (await src(url)).arrayBuffer()),Buffer.from(' ')]));
 await assert.rejects(livedLoader(game,tampered)(inGame),/SHA mismatch/);
 console.log('PASS',key,count,'source prisms, real ray/stance, 11 pose/ray negatives, 5 GPU negatives and source tamper. Groups:',v.chunks.map(c=>[c.kind,c.count]));
}
