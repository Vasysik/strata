// STRATA development-only visual adapter. Wet physics/river meshes are not admitted.
const chunkCM = 10000;
const schema = "STRATA_A03_STANDING_WATER_LAYER_DEV1";

function check(ok, why) { if (!ok) throw new Error(why); }

/** Use an authenticated receipt from the packager. This does not verify its hash. */
export function projectStandingWater(receipt) {
  check(receipt.schema === schema && receipt.collision_admitted === false &&
    receipt.channel_surface_generated === false, "unsupported standing-water receipt");
  const [cx, cz] = receipt.chunk_xz;
  check([cx, cz].every(n => Number.isSafeInteger(n) && Math.abs(n) <= 1e6), "invalid water chunk");
  const x = cx * chunkCM, z = cz * chunkCM;
  const vertices = receipt.standing_water_vertices_rational_cm;
  const faces = receipt.standing_water_triangles;
  check(Array.isArray(vertices) && Array.isArray(faces) &&
    vertices.length < 65536 && faces.length < 65536, "invalid standing-water arrays");
  const positions = new Float32Array(vertices.length * 3);
  const local = (n, d, offset) => {
    check(typeof n === "string" && /^-?(?:0|[1-9]\d{0,31})$/.test(n), "invalid water numerator");
    const rel = BigInt(n) - BigInt(offset) * BigInt(d);
    check(rel >= 0n && rel <= BigInt(chunkCM) * BigInt(d), "water vertex outside chunk");
    return (Number(rel) / d) / 100;
  };
  vertices.forEach(([a, b, d, y], i) => {
    check(Number.isSafeInteger(d) && d > 0 && d <= 2e8 &&
      Number.isSafeInteger(y) && Math.abs(y) <= 1e6, "invalid water vertex");
    positions.set([local(a, d, x), y / 100, local(b, d, z)], i * 3);
  });
  const indices = {1: [], 4: []}, seen = new Set();
  for (const [a, b, c, kind] of faces) {
    check((kind === 1 || kind === 4) &&
      [a, b, c].every(i => Number.isInteger(i) && i >= 0 && i < vertices.length), "invalid water face");
    const key = [a, b, c].sort((a,b) => a-b).join(",");
    check(!seen.has(key), "duplicate water face");
    seen.add(key);
    const [ax, ay, az] = positions.subarray(3*a, 3*a+3);
    const [bx, by, bz] = positions.subarray(3*b, 3*b+3);
    const [sx, sy, sz] = positions.subarray(3*c, 3*c+3);
    // Failing closed is preferable to admitting a collapsed/inverted GPU shoreline sliver.
    check(ay === by && ay === sy && (bz-az)*(sx-ax)-(bx-ax)*(sz-az) > 0,
      "nonhorizontal, inverted or collapsed water face");
    indices[kind].push(a, b, c);
  }
  return {
    originXZMetres: [x / 100, z / 100],
    positionsXYZMetres: positions,
    indicesByKind: new Map(Object.entries(indices)
      .filter(([, values]) => values.length)
      .map(([kind, values]) => [Number(kind), Uint16Array.from(values)])),
  };
}
