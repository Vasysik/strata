# STRATA

A decentralized, browser-first, shared procedural post-punk world. Nature precedes civilization, civilization changes nature, and the player explores its abandoned remains. Custom pixelated 3D rendering; target implementation in Rust/WASM.

**Status:** v0.1 experimental prototype. JS rendering/gameplay, partial Rust height generator, unverified Internet multiplayer. Not an MMO yet.

## Run
```sh
cd prototype
python3 -m http.server 8080
```
Open http://localhost:8080. WASD, mouse, Shift, F. The standalone HTML also works offline for solo play; external WebRTC connectivity is not guaranteed. Read [prototype notes](prototype/README.md).

## Development
- [Product roadmap and release gates](ROADMAP.md)
- [Technical architecture](docs/ARCHITECTURE.md)
- [Detailed backlog](docs/BACKLOG.md)
- [Agent development contract](AGENTS.md)

The target workspace is a plan, not implemented crates. The initial prototype is preserved; replacements must pass tests. License remains an owner decision.
