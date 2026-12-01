# S1 dev genesis assembly

The only S1 namespace proposed by A00 is `STRATA-S1-DEV001` (16 ASCII bytes), seed 00..1f, L=10^12 cm, V=10^7 cm, epoch=6, revision=1. It is not the 100-epoch golden fixture. A00 owns the parameter document at docs/coordination/S1-PARAMS-v1.txt and the final allocation of producer crates. No duplicate copy of the parameter file is committed by A01.

After A00 reviews and assembles the actual sources, supply an LF-terminated, strictly lexicographically sorted, unique list of repo-relative source paths. Include all semantic source/configuration inputs and the required root lock/toolchain and C1/parameter documents. The CLI currently requires the four semantic role paths crates/strata-{terrain,history,architecture,decay}/src/ (provisional until A00 confirms exact names). Include their actual Cargo manifests and every generator source, not a representative subset. Exclude visual-only data and transient artifacts. A00/producer review is necessary for completeness; a hash cannot prove semantic coverage.

```sh
cargo run --locked -p strata-world --bin s1_manifest -- build . reviewed-sources.txt /tmp/strata-s1
cargo run --locked -p strata-world --bin s1_manifest -- verify . reviewed-sources.txt /tmp/strata-s1
```

Build hashes actual local source bytes (no precomputed digest), checks each against the exact Git HEAD object, writes generator.txt, params.txt, manifest.bin, world-id.txt, build.json and SHA256SUMS. The generator document content follows S1-GENERATOR-v1 (filename generator.txt for package). Verify recomputes all inputs and compares the documents, manifest, and raw commitments; rejects traversal, symlinks, missing roles, duplicate paths, noncanonical parameters and altered data. No existing output directory is overwritten. A00 must approve exact file list/params and new WorldId before composition. The current isolated A01 branch lacks integrated A03/A04/A05/A06 crates and A00 parameter file; it must refuse to emit a full S1 genesis, not invent one. Golden fixture strings are not used in this tool.

The selected input list is itself subject to A00/producer review; the tool cannot prove that omitted files/defaults are irrelevant. Metadata is bound to the exact integrated Git HEAD, so verification is intentionally performed on the same checkout.
