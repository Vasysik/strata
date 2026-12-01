# C1 integration harness
Run against A01 snapshot 454139482bb88f7c4cc1cd3904351b191cbd9ea2:
```sh
bash integration/check.sh /path/to/a01-checkout/experiments/agent-01
```
This composes actual A01 Manifest, WorldId, ObjectKey and bounded sampler with A03 terrain, not a local replacement for C1 identity. The fixture encoder builds exact type-10 bytes and uses A01 commitment to hash domain+type+record; A01 owns final common codec. Lock template is derived from A01's lock (remove wasm package, add A03 and bridge), not yet Cargo-verified. A11 should verify the pinned SHA, run the script, check formatting of integration/lib.rs separately and compare native/WASM fixture hashes. The temporary workspace avoids introducing an unresolved cross-branch dependency into the standalone A03 CI. No integration result claimed. Full world-edge clipping and global macro reconciliation remain open.
