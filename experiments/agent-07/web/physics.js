// Browser glue only. A02 owns rendering; A10 owns final input/remapping.
export async function loadPhysics(url = "./strata_a07_controller.wasm") {
    const response = await fetch(url);
    if (!response.ok) throw Error("WASM HTTP " + response.status);
    const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), {});
    const w = instance.exports;
    if (!w.a07_reset()) throw Error("Fixture spawn failed");
    return {
        reset: () => Boolean(w.a07_reset()),
        recover: () => Boolean(w.a07_recover()),
        advance(ns, x, z, climb, flags) {
            return Boolean(w.a07_advance(Math.min(250000000, Math.max(0, ns)), x, z, climb, flags));
        },
        cameraSnapshot() {
            return {
                feet: [0, 1, 2].map(i => w.a07_read(i)),
                eye: [w.a07_read(0), w.a07_read(3), w.a07_read(2)],
                tick: w.a07_read(4), grounded: Boolean(w.a07_read(5)),
                crouched: Boolean(w.a07_read(6))
            };
        }
    };
}

const status = document.getElementById("status");
if (status) {
    try {
        const sim = await loadPhysics();
        const keyboard = new Set(), pointers = new Map();
        const down = key => keyboard.has(key) || [...pointers.values()].includes(key);
        let last = performance.now(), focused = document.hasFocus() && !document.hidden;
        const clear = () => {
            keyboard.clear(); pointers.clear(); focused = false; last = performance.now();
            sim.advance(0, 0, 0, 0, 0);
        };
        const enable = () => { focused = document.hasFocus() && !document.hidden; last = performance.now(); };
        addEventListener("blur", clear);
        addEventListener("focus", enable);
        document.addEventListener("visibilitychange", () => document.hidden ? clear() : enable());
        document.addEventListener("pointerlockchange", () => { if (!document.pointerLockElement) clear(); });
        const keys = new Set(["KeyW","KeyS","KeyA","KeyD","KeyC","KeyE","KeyQ","Space","ShiftLeft","ShiftRight"]);
        addEventListener("keydown", e => {
            if (keys.has(e.code) && focused) { e.preventDefault(); keyboard.add(e.code); }
        });
        addEventListener("keyup", e => keyboard.delete(e.code));
        for (const b of document.querySelectorAll("[data-key]")) {
            b.addEventListener("pointerdown", e => {
                enable(); b.setPointerCapture(e.pointerId); pointers.set(e.pointerId, b.dataset.key);
            });
            for (const event of ["pointerup", "pointercancel", "lostpointercapture"]) {
                b.addEventListener(event, e => pointers.delete(e.pointerId));
            }
        }
        document.getElementById("reset").onclick = () => sim.reset();
        document.getElementById("recover").onclick = () => sim.recover();
        status.textContent = "Rust/WASM active — fixture only";
        const axis = (p, n) => Number(down(p)) - Number(down(n));
        function frame(now) {
            const ns = Math.round((now - last) * 1e6); last = now;
            const flags = Number(down("ShiftLeft") || down("ShiftRight"))
                | (Number(down("KeyC")) << 1) | (Number(down("Space")) << 2) | (Number(focused) << 3);
            if (!sim.advance(ns, axis("KeyW","KeyS"), axis("KeyD","KeyA"), axis("KeyE","KeyQ"), flags)) {
                status.textContent = "Simulation error: recover or reset";
            }
            const s = sim.cameraSnapshot();
            document.getElementById("pose").textContent = JSON.stringify(s, null, 2);
            requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
    } catch (e) { status.textContent = "WASM unavailable: " + e.message; }
}
