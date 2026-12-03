// Pin bundle for the optional AGP1 map. Distinct city/source/natural namespaces.
import { A03_CONTEXT, REGION_CM } from "../region-ground.mjs";
import { groundAt } from "./atlas-data.mjs";
export const WEST=Object.freeze({
  stage:"dev-city-successor-agp1", canonicalWorld:false, E1:false,
  contextId:"93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0",
  sourceWorld:"c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f",
  terrain:"67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c",
  pond:"e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03",
  runtime:"e2a69ebcc08c462753fc2c440b3d36904b69ccb998795f17c35a5b89d177f80b",
  archive:"1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17",
  nature:"8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7",
  water:"08c8f8573d3cee36028b6fa09117b5237dc079fc35665c690adde27f4cd772a4",
  natureContext:A03_CONTEXT,coordinateUnit:"absolute cm XYZ",
});
export const HOST_FIELDS=["stage","canonicalWorld","E1","contextId","sourceWorld","runtime","natureContext","coordinateUnit"],
  MESSAGE="STRATA-AGP1-ATLAS/AW2";
export function matchingHost(h){return !!h&&HOST_FIELDS.every(k=>h[k]===WEST[k])}
const need=(v,msg)=>{if(!v)throw Error(msg)};
const same=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
const GRID=10000,STEP=1000,SIDE=11, size=121, dataOffset=87;
const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
const hash=async b=>hex(new Uint8Array(await crypto.subtle.digest("SHA-256",b)));
const parse=b=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(b));
const decode=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const pos=(x,z)=>[x*GRID,z*GRID];
export async function verifyWestAtlas({carrierBytes,pondBytes,page}){
  need(carrierBytes?.length===15044&&pondBytes?.length===22128,"Неверный размер источников карты");
  const [dh,ph]=await Promise.all([hash(carrierBytes),hash(pondBytes)]);
  need(dh===WEST.terrain&&ph===WEST.pond,"Нарушена привязка файлов карты к AGP1");
  need(page?.rx===-1&&page?.rz===0&&page.context===A03_CONTEXT&&page.natureSha256===WEST.nature&&page.waterSha256===WEST.water,
    "Регионный источник не совпал с AGP1");
  need(await hash(page.sourceBytes)===WEST.nature,"Неподтверждённые байты регионального рельефа");
  const c=parse(carrierBytes),p=parse(pondBytes);
  need(c.schema==="STRATA_A00_DEV_TERRAIN_C1_CARRIER_V1"&&!c.official_world&&
    c.coordinate_order==="x,y,z; signed integer centimeters"&&c.experimental_source_world_id===WEST.sourceWorld&&
    c.committed_parameters?.planning_context_id===WEST.contextId&&c.source_ZIP_sha256===WEST.archive&&
    same(c.rect_chunk,[-11,4,-8,5])&&c.chunks.length===8,"Не та система координат сухого C1");
  need(p.schema==="STRATA_DEV_WEST_POND_ACCESS_V1"&&p.planning_context_sha256===WEST.contextId&&
    p.archive_sha256===WEST.archive&&p.existing_dry_C1_carrier_sha256===WEST.terrain&&
    p.source_nature_sha256===WEST.nature&&p.source_water_sha256===WEST.water&&p.surface_spacing_cm===STEP&&
    !p.new_excavation&&!p.old_dry_world_modified&&p.mixed_chunks.length===8,"Пруд принадлежит другому источнику");
  const tiles=new Map(),samples={dryVertices:0,mixedVertices:0,mixedRecords32:0,dryPondSeamVertices:0};
  const key=(x,z)=>x+","+z;
  function sample(x,z) { return groundAt(page.sourceBytes,x+REGION_CM,z).heightCm }
  function testHeight(cx,cz,heights,isWet,raw){
    need(heights.length===size&&heights.every(Number.isSafeInteger),"Нет высот C1");
    const [x,z]=pos(cx,cz);
    for(let j=0;j<SIDE;j++)for(let i=0;i<SIDE;i++){
      need(heights[j*SIDE+i]===sample(x+i*STEP,z+j*STEP),"Высота C1 не совпала с исходным треугольником");
      samples[isWet?"mixedVertices":"dryVertices"]++;
    }
    const k=key(cx,cz);need(!tiles.has(k),"Двойное покрытие карты");tiles.set(k,{x,z,heights,isWet,raw});
  }
  for(const item of c.chunks){
    const [cx,cz]=item.chunk,rec=decode(item.record_b64);
    need(item.source_A03_tile_sha256===WEST.nature&&await hash(rec)===item.raw_sha256&&rec.length===1057,"Запись C1 не соответствует архиву");
    const d=new DataView(rec.buffer,rec.byteOffset,rec.byteLength),i64=o=>Number(d.getBigInt64(o,true)),i32=o=>d.getUint32(o,true);
    need(d.getUint16(0,true)===1&&hex(rec.subarray(2,34))===WEST.sourceWorld&&
      i64(34)===cx&&i64(42)===cz&&i64(55)===cx*GRID&&i64(63)===0&&i64(71)===cz*GRID&&
      i32(79)===STEP&&i32(83)===size&&cx>=-11&&cx<=-8&&cz>=4&&cz<=5,
      "Координаты/вертикальный датум C1 не совпали");
    testHeight(cx,cz,Array.from({length:size},(_,i)=>i64(dataOffset+i*8)),false,item.raw_sha256);
  }
  for(const chunk of p.mixed_chunks){
    const [x,z]=chunk.chunk_xz;
    need(Number.isInteger(x)&&Number.isInteger(z)&&x>=-10&&x<=-9&&z>=0&&z<=3,"Координаты смешанного C1");
    testHeight(x,z,chunk.surface_y_cm_row_major,true,null);
    for(const [j,[dx,dz]] of [[0,[0,0]],[1,[1,0]],[2,[0,1]],[3,[1,1]]]){
      const cell=(z+dz)*41+(x+dx+40),o=68+32*cell;
      need(hex(page.sourceBytes.subarray(o,o+32))===chunk.source_corner_records32_hex_NW_NE_SW_SE[j],"Неверный якорь берега");
      samples.mixedRecords32++;
    }
  }
  need(p.dry_seam_witnesses.length===2,"Нет сухого стыка");
  for(const a of p.dry_seam_witnesses){
    const dry=tiles.get(key(...a.dry_chunk_xz)),wet=tiles.get(key(...a.mixed_chunk_xz));
    need(dry?.raw===a.original_dry_C1_raw_sha256&&wet?.isWet&&dry.z===wet.z+GRID&&dry.x===wet.x,"Запись стыка не на тех координатах");
    need(same(dry.heights.slice(0,11),wet.heights.slice(-11))&&same(a.exact_shared_heights_cm,dry.heights.slice(0,11)),
      "Стык пруда не совпал");
    samples.dryPondSeamVertices+=11;
  }
  const lies=(point)=>tiles.has(key(Math.floor(point[0]/GRID),Math.floor(point[1]/GRID)));
  const legs=p.authored_route_from_tower_street.directed_street_legs;
  need(legs.length===13&&legs.every(([a,b,id],i)=>a.length===2&&b.length===2&&[...a,...b].every(Number.isSafeInteger)&&
    /^[0-9a-f]{64}$/.test(id)&&lies(a)&&lies(b)&&(!i||same(legs[i-1][1],a))),"Маршрут не совпал с покрытием");
  const skyline=[p.natural_approach.entry_xyz_cm,p.natural_approach.view_feet_xyz_cm].map(q=>[Number(q[0]),Number(q[2])]);
  need(p.natural_approach.zero_source_standing_nominal_channels_or_lot_overlap===true&&
    same(legs.at(-1)[1],skyline[0])&&skyline.every(lies),"Береговая тропа не совпала");
  function playerAt(h,feet){
    return matchingHost(h)&&Array.isArray(feet)&&feet.length===3&&
      feet.every(Number.isSafeInteger)&&lies([feet[0],feet[2]])?[feet[0],feet[1],feet[2]]:null;
  }
  return {samples,tiles:[...tiles.values()],route:[legs[0][0],...legs.map(l=>l[1])],skyline,playerAt};
}

