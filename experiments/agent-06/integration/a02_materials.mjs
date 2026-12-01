// A06 material upload/sampling only. A02 owns mesh, camera, shaders, draw loop.
export const WIDTH = 408, HEIGHT = 204, TILE = 64, GUTTER = 2, STRIDE = 68;
const id = value => typeof value === "string" && /^[0-9a-f]{64}$/.test(value) && !/^0+$/.test(value);
const require = (condition, message) => { if (!condition) throw Error(message); };
const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
const digest = async bytes => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));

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

async function boundedFetch(url, limit, fetcher) {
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

// The A02 fragment shader calls this helper with its interpolated local
// position (meters), flat C1 MaterialId and geometric normal. Return linear
// albedo and roughness; A02 handles lighting, depth, fog and output transfer.
export const GLSL_MATERIAL = `
uniform sampler2D uA06Albedo;
uniform sampler2D uA06Roughness;
uniform bool uA06Enabled;
uniform int uA06Row;
uniform vec3 uA06OriginM;
vec4 a06Surface(int materialId, vec3 localP, vec3 normal, vec3 flatLinear) {
  if (!uA06Enabled || materialId < 1 || materialId > 6) return vec4(flatLinear,0.8);
  vec3 p = localP + uA06OriginM;
  vec3 n = abs(normal);
  vec2 uv = n.y >= max(n.x,n.z) ? p.xz : (n.x >= n.z ? vec2(p.z,-p.y) : vec2(p.x,-p.y));
  vec2 texel = vec2(float(materialId-1)*68.0+2.0,float(uA06Row)*68.0+2.0)
       + floor(fract(uv)*64.0) + vec2(0.5);
  vec2 at = texel / vec2(408.0,204.0);
  return vec4(texture(uA06Albedo,at).rgb,texture(uA06Roughness,at).r);
}
`;

export function createMaterialAtlasGL(gl, atlas) {
  const textures = [];
  const previous = gl.getParameter(gl.ACTIVE_TEXTURE);
  const alignment = gl.getParameter(gl.UNPACK_ALIGNMENT);
  try {
    gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);
    for (const [internal,format,bytes] of [
        [gl.SRGB8_ALPHA8,gl.RGBA,atlas.albedo],[gl.R8,gl.RED,atlas.roughness]]) {
      const tex=gl.createTexture();
      require(tex,"A06 texture allocation failed");
      textures.push(tex);
      gl.bindTexture(gl.TEXTURE_2D,tex);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
      gl.texImage2D(gl.TEXTURE_2D,0,internal,WIDTH,HEIGHT,0,format,gl.UNSIGNED_BYTE,bytes);
    }
    require(gl.getError()===gl.NO_ERROR,"A06 texture upload failed");
  } catch(e) { textures.forEach(t=>gl.deleteTexture(t)); throw e; }
  finally { gl.pixelStorei(gl.UNPACK_ALIGNMENT,alignment); gl.activeTexture(previous); }
  let disposed=false;
  return {
    bind(program,{enabled=true,row=2,originCm=[0,0,0],firstUnit=4}={}) {
      require(!disposed && [0,1,2].includes(row) && Number.isInteger(firstUnit) && firstUnit>=0 &&
          firstUnit+1<gl.getParameter(gl.MAX_COMBINED_TEXTURE_IMAGE_UNITS), "invalid A06 bind");
      const prev=gl.getParameter(gl.ACTIVE_TEXTURE);
      const u=name=>gl.getUniformLocation(program,name);
      for (let i=0;i<2;i++) { gl.activeTexture(gl.TEXTURE0+firstUnit+i); gl.bindTexture(gl.TEXTURE_2D,textures[i]); }
      gl.uniform1i(u("uA06Albedo"),firstUnit);
      gl.uniform1i(u("uA06Roughness"),firstUnit+1);
      gl.uniform1i(u("uA06Enabled"),enabled?1:0);
      gl.uniform1i(u("uA06Row"),row);
      gl.uniform3fv(u("uA06OriginM"),uvOriginMeters(originCm));
      gl.activeTexture(prev);
    },
    dispose(){ if(!disposed){textures.forEach(t=>gl.deleteTexture(t));disposed=true;} }
  };
}

// A02 owns the WGSL bind group layout; this helper does not create a pipeline.
export function createMaterialAtlasGPU(device, atlas) {
  const entries = [[atlas.albedo,"rgba8unorm-srgb",4],[atlas.roughness,"r8unorm",1]];
  const textures=[];
  try {
    for (const [bytes,format,channels] of entries) {
      const texture=device.createTexture({size:[WIDTH,HEIGHT],format,
        usage:GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.COPY_DST});
      textures.push(texture);
      device.queue.writeTexture({texture},bytes,{bytesPerRow:WIDTH*channels,rowsPerImage:HEIGHT},
        [WIDTH,HEIGHT,1]);
    }
    return {albedo:textures[0].createView(),roughness:textures[1].createView(),
      sampler:device.createSampler({minFilter:"nearest",magFilter:"nearest",addressModeU:"clamp-to-edge",addressModeV:"clamp-to-edge"}),
      dispose(){textures.forEach(t=>t.destroy());}};
  } catch(e) {textures.forEach(t=>t.destroy());throw e;}
}
