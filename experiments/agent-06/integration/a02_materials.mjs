// A06 material upload/sampling only. A02 owns mesh, camera, shaders, draw loop.
export const WIDTH = 408, HEIGHT = 204, TILE = 64, GUTTER = 2, STRIDE = 68;
const id = value => typeof value === "string" && /^[0-9a-f]{64}$/.test(value) && !/^0+$/.test(value);
const require = (condition, message) => { if (!condition) throw Error(message); };
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
export const digest = async bytes => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));

export function validateMetadata(meta, expected) {
  require(meta?.schema === "strata-a06-atlas-v1", "unknown A06 atlas schema");
  for (const key of ["world", "building", "parcel", "source_hash"]) {
    require(id(expected?.[key]) && meta[key] === expected[key], "A06 identity mismatch: " + key);
  }
  for (const key of ["history", "history_source", "parcel_source", "terrain_source"]) {
    require(id(meta[key]), "invalid A06 provenance: " + key);
  }
  require(meta.width === WIDTH && meta.height === HEIGHT && meta.tile === TILE &&
          meta.gutter === GUTTER && meta.stride === STRIDE && meta.final_row === 2,
          "unsupported atlas dimensions");
  require(meta.repeat_cm === 100, "unsupported review UV scale");
  require(Number.isInteger(meta.visual_version) && meta.visual_version > 0 &&
          meta.visual_slot === 0 && typeof meta.seed === "string" &&
          /^(0|[1-9][0-9]{0,19})$/.test(meta.seed) && BigInt(meta.seed) < 2n**64n,
          "invalid visual seed");
  require(meta.terrain_quality === 0 || meta.terrain_quality === 1, "invalid terrain quality");
  require(Array.isArray(meta.tiles) && meta.tiles.length === 6, "invalid material registry");
  meta.tiles.forEach((rect, i) => require(rect.id === i+1 && rect.x === i*STRIDE+GUTTER &&
     rect.y === 2*STRIDE+GUTTER && rect.width === TILE && rect.height === TILE, "invalid tile rectangle"));
  for (const [key,path,format] of [
      ["albedo","albedo.rgba","rgba8-srgb"],["roughness","roughness.r8","r8-linear"]]) {
    const field = meta[key];
    require(field?.path === path && field.format === format && id(field.sha256), "invalid "+key+" descriptor");
  }
  return meta;
}

export async function boundedFetch(url, limit, fetcher = fetch) {
  const response = await fetcher(url, {redirect:"error", credentials:"same-origin"});
  require(response.ok && response.body, "A06 fetch failed: "+response.status);
  const reader = response.body.getReader();
  const data = new Uint8Array(limit);
  let length = 0;
  try {
    for (;;) {
      const {done,value} = await reader.read();
      if (done) break;
      require(length + value.length <= limit, "A06 response exceeds limit");
      data.set(value,length);
      length += value.length;
    }
  } catch (e) {
    await reader.cancel();
    throw e;
  } finally { reader.releaseLock(); }
  return data.slice(0,length);
}

// URL points to material-atlas.json in the A02 Pages package. Assets are fixed
// relative names. Caller provides identity from its validated mesh/plan, not
// from this manifest. No source-hash match => no texture application.
export async function loadMaterialAtlas(url, expected, fetcher = fetch) {
  const manifestUrl = new URL(url, globalThis.location?.href);
  require(["http:","https:"].includes(manifestUrl.protocol), "A06 requires HTTP(S)");
  const meta = validateMetadata(JSON.parse(new TextDecoder("utf-8",{fatal:true})
    .decode(await boundedFetch(manifestUrl, 256*1024, fetcher))), expected);
  const albedo = await boundedFetch(new URL("albedo.rgba",manifestUrl), WIDTH*HEIGHT*4, fetcher);
  const roughness = await boundedFetch(new URL("roughness.r8",manifestUrl), WIDTH*HEIGHT, fetcher);
  require(albedo.length === WIDTH*HEIGHT*4 && roughness.length === WIDTH*HEIGHT, "truncated atlas");
  require(await digest(albedo) === meta.albedo.sha256 && await digest(roughness) === meta.roughness.sha256,
          "A06 atlas digest mismatch");
  for (let i=3;i<albedo.length;i+=4) require(albedo[i]===255, "nonopaque A06 texel");
  return {meta,albedo,roughness};
}

export function uvOriginMeters(originCm, repeatCm=100) {
  require(Array.isArray(originCm) && originCm.length===3 &&
          originCm.every(Number.isSafeInteger) && Number.isSafeInteger(repeatCm) && repeatCm>0,
          "invalid C1 origin or repeat");
  return originCm.map(v=>((v%repeatCm+repeatCm)%repeatCm)/100);
}

// A controlled no-texture-detail baseline. Each material/state uses the
// mean of the same tile interior (including roughness); all geometry,
// identity and light/camera are unchanged. No replacement renderer.
export async function neutralAtlas(atlas) {
  const albedo = atlas.albedo.slice(), roughness = atlas.roughness.slice();
  for(let row=0;row<3;row++)for(let col=0;col<6;col++){
    const total=[0,0,0,0];
    for(let y=GUTTER;y<GUTTER+TILE;y++)for(let x=GUTTER;x<GUTTER+TILE;x++){
      const i=(row*STRIDE+y)*WIDTH+col*STRIDE+x;
      for(let k=0;k<3;k++)total[k]+=albedo[i*4+k];
      total[3]+=roughness[i];
    }
    const avg=total.map(v=>Math.round(v/(TILE*TILE)));
    for(let y=0;y<STRIDE;y++)for(let x=0;x<STRIDE;x++){
      const i=(row*STRIDE+y)*WIDTH+col*STRIDE+x;
      albedo.set([avg[0],avg[1],avg[2],255],i*4);
      roughness[i]=avg[3];
    }
  }
  return {worldId:atlas.meta.world,sourceHash:atlas.meta.source_hash,
    albedo,roughness,row:2,albedoSha256:await digest(albedo),
    roughnessSha256:await digest(roughness)};
}

export function texturedAtlas(atlas) {
  return {worldId:atlas.meta.world,sourceHash:atlas.meta.source_hash,
    albedo:atlas.albedo,roughness:atlas.roughness,row:atlas.meta.final_row,
    albedoSha256:atlas.meta.albedo.sha256,roughnessSha256:atlas.meta.roughness.sha256};
}
