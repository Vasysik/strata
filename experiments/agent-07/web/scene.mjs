// A07 local bridge. No world generation, canonical encoding or rendering.
// Input objects must originate from A01-verified producer records.
const MAX_BYTES = 32 * 1024 * 1024;
const HEX = /^[0-9a-f]{64}$/;
class Packet {
    constructor() { this.data = new Uint8Array(4096); this.length = 0; }
    reserve(n) {
        const end = this.length + n;
        if (end > MAX_BYTES) throw Error("A07 packet limit");
        if (end > this.data.length) {
            const next = new Uint8Array(Math.min(MAX_BYTES, Math.max(end, this.data.length * 2)));
            next.set(this.data); this.data = next;
        }
        const offset = this.length; this.length = end;
        return new DataView(this.data.buffer, offset, n);
    }
    u8(v) { this.uint(v, 255); this.reserve(1).setUint8(0, v); }
    u16(v) { this.uint(v, 65535); this.reserve(2).setUint16(0, v, true); }
    u32(v) { this.uint(v, 4294967295); this.reserve(4).setUint32(0, v, true); }
    uint(v, max) { if (!Number.isInteger(v) || v < 0 || v > max) throw Error("A07 unsigned range"); }
    i64(v) {
        if (typeof v === "number" && !Number.isSafeInteger(v)) throw Error("unsafe cm");
        if (typeof v === "string" && !/^-?(0|[1-9][0-9]*)$/.test(v)) throw Error("invalid cm");
        if (!["number","bigint","string"].includes(typeof v)) throw Error("invalid cm type");
        const n = BigInt(v);
        if (n < -(1n << 63n) || n >= (1n << 63n)) throw Error("i64 range");
        this.reserve(8).setBigInt64(0, n, true);
    }
    id(v) {
        if (typeof v !== "string" || !HEX.test(v)) throw Error("invalid source ID");
        const view = this.reserve(32);
        for (let i = 0; i < 32; i++) view.setUint8(i, parseInt(v.slice(i * 2, i * 2 + 2), 16));
    }
    point(v) {
        if (!Array.isArray(v) || v.length !== 3) throw Error("invalid point");
        v.forEach(x => this.i64(x));
    }
    list(v, max, fn) {
        if (!Array.isArray(v) || v.length > max) throw Error("invalid list");
        this.u32(v.length); v.forEach(fn);
    }
    finish() { return this.data.slice(0, this.length); }
}

function writePlan(p,plan,colliders,renderHash) {
    p.id(plan.worldId); p.id(plan.sourceHash); p.id(renderHash); p.point(plan.origin);
    p.list(plan.components, 65536, c => {
        p.id(c.id); p.u16(c.material); p.point(c.min); p.point(c.max);
    });
    p.list(colliders, 65536, c => {
        if (c.shape !== 0 || !Array.isArray(c.vertices) || c.vertices.length) throw Error("unsupported shape");
        p.id(c.id); p.id(c.component); p.id(c.sourceHash); p.point(c.origin);
        p.u8(c.shape); p.point(c.min); p.point(c.max);
    });
    p.list(plan.portals, 8192, q => {
        if (typeof q.blocked !== "boolean") throw Error("invalid blocked flag");
        p.id(q.id); p.id(q.from); p.id(q.to); p.point(q.min); p.point(q.max);
        p.u8(q.kind); p.u8(Number(q.blocked));
        p.list(q.waypoints, 128, v => p.point(v));
    });
}

function writeTiles(p,tiles,renderer) {
    p.list(tiles, 64, t => {
        if (!Array.isArray(t.chunk) || t.chunk.length !== 2 ||
            !Array.isArray(t.heights) || t.heights.length !== 121) throw Error("invalid tile");
        const key = t.chunk.map(x => BigInt(x).toString()).join(",");
        p.id(t.worldId); p.id(renderer.tileHashes[key]); p.id(t.sourceHash);
        t.chunk.forEach(x => p.i64(x)); p.point(t.origin);
        p.u32(t.epoch); p.u8(t.layer); p.u32(t.stepCm); p.u16(t.material);
        t.heights.forEach(x => p.i64(x));
    });
}

export function packScene(s, renderer) {
    // Renderer declares actual uploaded source hashes, not a second copy of
    // producer hashes filled by this adapter. Both sides must be verified upstream.
    const p = new Packet();
    for (const n of [65, 83, 48, 55]) p.u8(n);
    p.u16(1); p.id(s.worldId); p.id(renderer.worldId);
    p.point(s.origin); p.i64(s.horizontalLimit); p.i64(s.verticalLimit); p.point(s.spawn); p.u32(s.finalEpoch);
    writePlan(p,s.plan,s.colliders,renderer.planHash);
    writeTiles(p,s.tiles,renderer);
    return p.finish();
}

// The renderer must provide a complete actual audit catalog for the window.
export function packDistrict(s, renderer) {
    const auditedPlans = renderer.planHashes ?? (typeof renderer.planHash==="string"?[renderer.planHash]:null);
    if (s.worldId !== renderer.worldId || !Array.isArray(s.plans) || s.plans.length>64 ||
        !Array.isArray(s.tiles) || s.tiles.length>64 || !Array.isArray(auditedPlans) ||
        auditedPlans.length>64 || !renderer.tileHashes || Object.keys(renderer.tileHashes).length>64)
        throw Error("A07 district sources");
    const planHashes = s.plans.map(x => x.plan.sourceHash);
    const tileKeys = s.tiles.map(t => t.chunk.map(x => BigInt(x).toString()).join(","));
    const exact = (a,b) => new Set(a).size === a.length && new Set(b).size === b.length &&
        a.length === b.length && [...a].sort().every((v,i) => v === [...b].sort()[i]);
    if (!exact(planHashes,auditedPlans) || !exact(tileKeys,Object.keys(renderer.tileHashes)))
        throw Error("A07 district source set mismatch");
    if (s.plans.reduce((n,x)=>n+x.plan.components.length,0)>65536 ||
        s.plans.reduce((n,x)=>n+x.plan.portals.length,0)>8192) throw Error("A07 district aggregate limit");
    const p = new Packet();
    for (const n of [65,83,48,55]) p.u8(n);
    p.u16(2); p.id(s.worldId); p.id(renderer.worldId);
    p.point(s.origin); p.i64(s.horizontalLimit); p.i64(s.verticalLimit);
    p.point(s.spawn); p.u32(s.finalEpoch); p.u32(s.revision);
    p.list(s.plans,64,x=>writePlan(p,x.plan,x.colliders,x.plan.sourceHash));
    writeTiles(p,s.tiles,renderer);
    return p.finish();
}

export async function createScenePhysics(source = new URL("./strata_a07_controller.wasm", import.meta.url)) {
    const bytes = source instanceof ArrayBuffer || ArrayBuffer.isView(source)
        ? source : await (async () => {
            const r = await fetch(source);
            if (!r.ok) throw Error("A07 WASM HTTP " + r.status);
            return r.arrayBuffer();
        })();
    const { instance } = await WebAssembly.instantiate(bytes, {});
    const w = instance.exports;
    const check = (status, action) => { if (status !== 0) throw Error(action + ": A07 error " + status); };
    const number = i => w.a07_scene_read(i);
    const integer = i => w.a07_scene_i64(i);
    function snapshot() {
        const feet = [0,1,2].map(number);
        if (!feet.every(Number.isFinite)) throw Error("A07 scene not loaded");
        return {
            feet, eye: [feet[0], number(3), feet[2]], grounded: Boolean(number(4)),
            material: number(6), tick: integer(0), recoveries: integer(1),
            droppedEvents: integer(2),
            pose: number(5) ? {
                tick: integer(0), feet: [3,4,5].map(integer), yaw: Number(integer(6)),
                pitch: Number(integer(7)), velocity: [8,9,10].map(i => Number(integer(i))),
                stance: Number(integer(11)), flags: 0
            } : null
        };
    }
    function upload(packet) {
        const ptr = w.a07_scene_buffer(packet.length) >>> 0;
        if (!ptr || ptr + packet.length > w.memory.buffer.byteLength) throw Error("A07 buffer bounds");
        new Uint8Array(w.memory.buffer, ptr, packet.length).set(packet);
    }
    function district(s,renderer,replace) {
        if (!w.a07_district_commit) throw Error("A07 district ABI unavailable");
        upload(packDistrict(s,renderer));
        check(w.a07_district_commit(Number(replace)),replace?"replace district":"load district");
        return snapshot();
    }
    return {
        // Internal local DTO handoff; callers use openDevelopmentPhysics.
        // Never accept a raw producer packet directly at this boundary.
        loadDevelopmentProjection(packet) {
            upload(packet);
            check(w.a07_development_stage(0),"load development");
            return snapshot();
        },
        prepareDevelopmentProjection(packet) {
            upload(packet);
            check(w.a07_development_stage(1),"prepare development");
            return {revision:w.a07_district_prepared_revision()};
        },
        loadDistrict(s,renderer) { return district(s,renderer,false); },
        replaceDistrict(s,renderer) { return district(s,renderer,true); },
        prepareDistrict(s,renderer) {
            if (!w.a07_district_prepare) throw Error("A07 staged district ABI unavailable");
            upload(packDistrict(s,renderer));
            check(w.a07_district_prepare(),"prepare district");
            return {revision:w.a07_district_prepared_revision()};
        },
        validateDistrict(revision) {
            if (!Number.isInteger(revision)||revision<1||revision>4294967295) throw Error("A07 invalid revision");
            check(w.a07_district_validate_prepared(revision),"validate district");
        },
        commitDistrict(revision) {
            if (!Number.isInteger(revision)||revision<1||revision>4294967295) throw Error("A07 invalid revision");
            check(w.a07_district_commit_prepared(revision),"commit district");
            return snapshot();
        },
        abortDistrict(revision) {
            if (!Number.isInteger(revision)||revision<1||revision>4294967295) throw Error("A07 invalid revision");
            check(w.a07_district_abort(revision),"abort district");
        },
        streamStatus() {
            return {revision:w.a07_district_revision?.()??0,blocked:Boolean(w.a07_district_blocked?.()),
                preparedRevision:w.a07_district_prepared_revision?.()??0};
        },
        load(s, renderer) {
            const packet = packScene(s, renderer);
            upload(packet);
            check(w.a07_scene_commit(), "load");
            return snapshot();
        },
        advance(ns, input = {}) {
            if (!Number.isFinite(ns) || ns < 0) throw Error("A07 invalid elapsed time");
            const flags = Number(Boolean(input.sprint)) | Number(Boolean(input.crouch)) << 1 |
                Number(Boolean(input.jump)) << 2 | Number(Boolean(input.focused)) << 3 |
                Number(Boolean(input.interact)) << 4;
            const yaw = input.yaw ?? 0, pitch = input.pitch ?? 0;
            if (!Number.isInteger(yaw) || yaw < -18000 || yaw >= 18000 ||
                !Number.isInteger(pitch) || pitch < -9000 || pitch > 9000) throw Error("invalid angles");
            check(w.a07_scene_advance(Math.min(250000000, Math.round(ns)),
                input.x ?? 0, input.z ?? 0, input.climb ?? 0, flags, yaw, pitch), "advance");
            return snapshot();
        },
        snapshot,
        recover() { check(w.a07_scene_recover(), "recover"); return snapshot(); },
        events() {
            const result = [];
            for (let i = 0; i < 512; i++) {
                const kind = w.a07_scene_event_next();
                if (!kind) break;
                const view = new DataView(new ArrayBuffer(32));
                for (let j = 0; j < 8; j++) view.setUint32(j * 4, w.a07_scene_event_id_word(j), true);
                const portal = [...new Uint8Array(view.buffer)].map(b => b.toString(16).padStart(2,"0")).join("");
                result.push({ kind, portal, tick: w.a07_scene_event_tick() });
            }
            return result;
        }
    };
}

// Continuous waypoint acceptance driver for actual A05 route, no pose writes.
// Caller provides global cm checkpoints from producer; no generated substitute.
export function walkRoute(sim, origin, checkpoints) {
    // Match A05 native walk(): exactly one 60 Hz tick, same steering,
    // loose intermediate waypoint and strict phase endpoint tolerances.
    const phases = ["street", "entry", "stairs", "apartment", "return"];
    const ordered = [];
    for (const cp of checkpoints) {
        if (typeof cp.strict !== "boolean" || !Array.isArray(cp.feet) || cp.feet.length !== 3 ||
            !phases.includes(cp.phase)) throw Error("invalid producer checkpoint");
        if (ordered.at(-1) !== cp.phase) ordered.push(cp.phase);
    }
    if (ordered.join(",") !== phases.join(",") ||
        checkpoints.some((cp,i) => cp.strict !== (checkpoints[i+1]?.phase !== cp.phase))) {
        throw Error("missing ordered primary route or strict phase endpoint");
    }
    const csv = ["phase,waypoint,tick,x_m,y_m,z_m,target_x,target_y,target_z,material,recoveries,eye_x,eye_y,eye_z,grounded"];
    const start = sim.snapshot();
    if (start.tick !== 0n || start.recoveries !== 0n) throw Error("route requires fresh road spawn");
    let reached = 0, reason = null, localIndex = 0;
    function valid(s) {
        if (!s.pose || s.pose.stance !== 0 || s.recoveries !== start.recoveries ||
            s.droppedEvents !== start.droppedEvents || s.pose.tick !== s.tick) return false;
        if (![...s.feet, ...s.eye].every(Number.isFinite) ||
            Math.abs(s.eye[0] - s.feet[0]) > 1e-8 ||
            Math.abs(s.eye[2] - s.feet[2]) > 1e-8 ||
            Math.abs(s.eye[1] - s.feet[1] - 1.63) > 1e-8) return false;
        return s.pose.feet.every((v,k) =>
            Math.abs(Number(v - BigInt(origin[k])) / 100 - s.feet[k]) <= 0.005001);
    }
    outer: for (const [i, cp] of checkpoints.entries()) {
        localIndex = i === 0 || checkpoints[i-1].phase !== cp.phase ? 0 : localIndex + 1;
        const goal = cp.feet.map((v, j) => Number(BigInt(v) - BigInt(origin[j])) / 100);
        for (let j = 0; j < 1800; j++) {
            const before = sim.snapshot();
            csv.push([cp.phase, localIndex, before.tick, ...before.feet, ...goal,
                before.material, before.recoveries, ...before.eye, before.grounded].join(","));
            if (!valid(before)) { reason = "invalid pose, eye or recovery at " + i; break outer; }
            const dx = goal[0] - before.feet[0], dz = goal[2] - before.feet[2];
            const dist = Math.hypot(dx, dz), dy = Math.abs(before.feet[1] - goal[1]);
            if (dist < 0.08 && dy < 0.34 && before.grounded) {
                if (cp.strict && (dy >= 0.05 || dist >= 0.10)) {
                    reason = "strict endpoint height/position at " + i; break outer;
                }
                reached++; continue outer;
            }
            const scale = Math.max(dist, 0.06);
            const after = sim.advance(16666667, { focused:true, x:dx/scale, z:dz/scale });
            const events = sim.events();
            const horizontal = Math.hypot(after.feet[0]-before.feet[0], after.feet[2]-before.feet[2]);
            const vertical = Math.abs(after.feet[1]-before.feet[1]);
            if (after.tick !== before.tick + 1n || horizontal > 0.20 || vertical > 0.40 ||
                !valid(after) || events.some(e => e.kind === 4)) {
                reason = "discontinuity, recovery or camera/pose mismatch at " + i; break outer;
            }
        }
        reason = "blocked or wrong floor at waypoint " + i; break;
    }
    return { ok: reached === checkpoints.length && checkpoints.length > 0, reached, reason,
        csv: csv.join("\n") + "\n", last: sim.snapshot() };
}
