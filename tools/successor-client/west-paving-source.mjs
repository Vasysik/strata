import {exactRead} from './successor-agc2-source.mjs';
const OLD='dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c';
const NORTH='f63791c830fad8a515213106ca675b0c1452844c6fc291a21da87f8e28ab6ddf';
const ARCHIVE='1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17';
const ORIGINAL='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
const CARRIER='67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c';
const ROUTE='5b99a51bc004fe5fd94f3b5efa53c172b3810c92349c9ba4c7254c83e627bb67';
const CUT='c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9';
const check=(v,m)=>{if(!v)throw Error(m)};
const scope=(positions,faces,keys,materials)=>({positions,faces,allowTiles:new Set(keys),materials});
export async function westPaving(url,fetchAsset){
 const get=(f,len,h)=>exactRead(new URL('./successor-input/'+f,url),len,h,{fetchAsset});
 const [old,north]=await Promise.all([get('street-rational.json',17928,OLD),get('agw1-north-paving.json',13045,NORTH)]);
 return [
  {bytes:old,sha:OLD,domain:'DEV-PRISM-ENSEMBLE-STREET-v1',validate(p){
   check(p.schema==='STRATA_A00_DEV_RATIONAL_STREET_V1'&&p.source_ZIP_sha256===ARCHIVE&&p.source_tile_sha256===ORIGINAL&&
    p.content_sha256==='edc3e3009c515ecaadde19e0e9a6b660434d4582bfa2e5d7d12dd2013b22c0e8'&&
    p.positions_xyz_rational_cm.length===105&&p.triangles_with_material.length===177&&p.natural_terrain_unchanged===true&&p.has_new_collision===false,
    'AGW1 former actual street does not match original geometry or domain');
   return scope(p.positions_xyz_rational_cm,p.triangles_with_material,p.required_closed_terrain_chunks.map(k=>k.join(',')),
    {'patched-asphalt-connector-v1':3,'worn-asphalt-frontage-junction-v1':4,'flush-aged-concrete-walkway-v1':6});
  }},
  {bytes:north,sha:NORTH,domain:'DEV-AGW1-EXACT-NORTH-PAVING-v1',validate(p){
   check(p.schema==='STRATA_A00_DEV_AGW1_NORTH_PAVING_V1'&&p.render_only===true&&[0,false].includes(p.physical_colliders_added)&&
    [0,false].includes(p.terrain_records_changed)&&p.source_archive_sha256===ARCHIVE&&p.source_carrier_raw_sha256===CARRIER&&
    p.source_AGW1_spatial_preflight_raw_sha256===ROUTE&&p.preserved_existing_pavement_sha256===OLD&&p.preserved_cut_sha256===CUT&&
    p.source_nature_original_sha256===ORIGINAL&&p.original_source_streets.length===12&&p.active_route_world_xz_cm.length===13&&
    p.content_sha256==='7d5d09cfc650bec51a0e377ac0bd1f0c06246ff47a0e538105d27112d7e172f7'&&
    p.positions_xyz_rational_cm.length===72&&p.triangles_with_material.length===105,
    'AGW1 only original sourced north paving without collision or ground replacement');
   return scope(p.positions_xyz_rational_cm,p.triangles_with_material,['-11,5','-10,5','-9,5'],
    {'weathered-asphalt-authored-north-v1':3,'worn-asphalt-authored-junction-v1':4});
  }}
 ];
}
