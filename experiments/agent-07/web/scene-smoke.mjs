// Synthetic ABI tests with the actual Rust WASM, not S1 evidence.
import { readFile } from "node:fs/promises";
import { runSceneSmoke } from "./scene-smoke-browser.mjs";
const result = await runSceneSmoke(await readFile(process.argv[2]));
console.log(JSON.stringify(result));
