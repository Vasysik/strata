// A00 review oracle only: no canonical codec, geometry or generation.
// Source witness: node city_access_review.mjs --source A04/urban.rs A05/district.rs A04/pack.py
// Real export: node city_access_review.mjs --city city.json (exit 1 for incompatibility)
// Self test: node city_access_review.mjs --self-test
import {readFileSync} from "node:fs";
function sourceReview(urban,district,pack){
  const block=Number(urban.match(/const BLOCK: i64 = ([\d_]+);/)?.[1].replaceAll("_",""));
  const offsets=urban.match(/for dx in \[([\d, ]+)\]/)?.[1].split(",").map(Number);
  const step=Number(urban.match(/line\(a, b, (\d+), sample\)/)?.[1]);
  if(!block||!step||!offsets?.length||!district.includes("road.points.contains(&lot.approach[0])"))throw Error("source contract changed: re-review exact revisions");
  const count=Math.ceil(block/step),samples=Array.from({length:count+1},(_,i)=>Math.trunc(block*i/count));
  const results=offsets.map(offset=>({offset_cm:offset,explicit_road_sample:samples.includes(offset),on_road_segment:offset>=0&&offset<=block}));
  return {mode:"pinned-source arithmetic witness (not executed Rust or city artifact)",block_cm:block,road_sample_step_cm:step,samples_cm:samples,results,missing_direct_bindings:results.filter(x=>!x.explicit_road_sample).length,legacy_fixed_capacity:urban.includes("Self::Panel => 108"),legacy_fixed_floors:district.includes("Self::PanelNine => 9"),legacy_fixed_footprint:pack.includes("x1-x0==z1-z0==2400"),building_birth_key_uses_lot_epoch:district.includes("birth_epoch:l.birth_epoch,slot"),source_has_separate_building_epoch:pack.includes('"building_epoch":int(p[10])')};
}
function auditCity(data){
  if(data.schema!=="strata-urban-development-v1"||data.canonical_world!==false||!Array.isArray(data.frames))throw Error("unsupported or mislabeled city source");
  let checked=0,missing=0,bad=0,replacements=0;const witnesses=[],replaced=new Set(),last=new Map();
  const equal=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===3&&b.length===3&&a.every((v,i)=>v===b[i]);
  for(const frame of data.frames){for(const town of frame.towns){const roads=new Map(town.streets.map(r=>[r.id,r]));
    for(const lot of town.lots){checked++;const road=roads.get(lot.street),first=lot.approach_cm?.[0],end=lot.approach_cm?.at(-1);if(!road||!first||!equal(end,lot.entrance_cm)){bad++;continue;}
      if(!road.path_cm.some(p=>equal(p,first))){missing++;if(witnesses.length<12)witnesses.push({epoch:frame.epoch,town:town.town,lot:lot.id,road:lot.street,approach_start_cm:first});}
      const prior=last.get(lot.id);if(prior&&prior!==lot.building&&!replaced.has(lot.building)){replacements++;replaced.add(lot.building);}last.set(lot.id,lot.building);
    }
  }}
  return {mode:"actual export audit (input provenance must be independently verified)",lot_snapshots:checked,missing_explicit_road_sample:missing,malformed_access:bad,replacement_buildings:replacements,witnesses,compatible_with_initial_a05_access:checked>0&&missing===0&&bad===0};
}
function selfTest(){
 const point=[2500,0,0],end=[2500,0,1300],base={schema:"strata-urban-development-v1",canonical_world:false,frames:[{epoch:1,towns:[{town:0,streets:[{id:"r",path_cm:[[0,0,0],[1000,0,0],[2000,0,0],[3000,0,0]]}],lots:[{id:"p",building:"b",street:"r",approach_cm:[point,end],entrance_cm:end}]}]}]};
 const fail=auditCity(base);if(fail.compatible_with_initial_a05_access||fail.missing_explicit_road_sample!==1)throw Error("negative access test failed");
 base.frames[0].towns[0].streets[0].path_cm.splice(3,0,point);if(!auditCity(base).compatible_with_initial_a05_access)throw Error("positive access test failed");
 base.frames[0].towns[0].lots[0].entrance_cm=[2500,1,1300];if(auditCity(base).malformed_access!==1)throw Error("bad entrance test failed");
 base.canonical_world=true;let rejected=false;try{auditCity(base)}catch{rejected=true}if(!rejected)throw Error("identity negative test failed");
 return {self_tests:4,passed:4};
}
const [mode,...args]=process.argv.slice(2);
let report;
if(mode==="--self-test")report=selfTest();
else if(mode==="--source"&&args.length===3){report=sourceReview(...args.map(p=>readFileSync(p,"utf8")));if(report.missing_direct_bindings)process.exitCode=1;}
else if(mode==="--city"&&args.length===1){report=auditCity(JSON.parse(readFileSync(args[0],"utf8")));if(!report.compatible_with_initial_a05_access)process.exitCode=1;}
else throw Error("usage: --self-test | --source urban.rs district.rs pack.py | --city city.json");
console.log(JSON.stringify(report,null,2));
