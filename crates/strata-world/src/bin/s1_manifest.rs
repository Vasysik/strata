//! S1 dev genesis assembly from reviewed source and parameter bytes.
//! This CLI is deliberately native: browsers consume the resulting manifest.
use std::collections::BTreeSet;
use std::fmt::Write as _;
use std::fs;
use std::path::{Component, Path, PathBuf};
use std::process::Command;
use strata_core::{commitment, hex, Genesis, Manifest, LIMIT, VERTICAL_LIMIT};

type Result<T> = std::result::Result<T, String>;
const NAMESPACE: [u8; 16] = *b"STRATA-S1-DEV001";
const PARAMS: &str = "docs/coordination/S1-PARAMS-v1.txt";
const MAX_DOCUMENT: usize = 1024 * 1024;

fn fail<T>(message: impl Into<String>) -> Result<T> {
    Err(message.into())
}
fn text(bytes: &[u8]) -> Result<&str> {
    if bytes.is_empty()
        || bytes.len() > MAX_DOCUMENT
        || !bytes.ends_with(b"\n")
        || bytes
            .iter()
            .any(|&b| b != b'\n' && !(32..=126).contains(&b))
    {
        return fail("expected bounded printable ASCII LF document");
    }
    std::str::from_utf8(bytes).map_err(|e| e.to_string())
}
fn path_ok(value: &str) -> bool {
    !value.is_empty()
        && value
            .split('/')
            .all(|c| !c.is_empty() && c != "." && c != "..")
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"/._-".contains(&b))
        && Path::new(value)
            .components()
            .all(|c| matches!(c, Component::Normal(_)))
        && !value.starts_with("target/")
        && !value.starts_with(".git/")
        && !value.ends_with("S1-GENERATOR-v1.txt")
        && !value.ends_with("manifest.bin")
        && !value.ends_with("generator.txt")
        && !value.ends_with("world-id.txt")
        && !value.ends_with("SHA256SUMS")
        && !value.ends_with("build.json")
}
fn read_source(root: &Path, path: &str) -> Result<Vec<u8>> {
    if !path_ok(path) {
        return fail(format!("invalid source path: {path}"));
    }
    let mut current = root.to_path_buf();
    for part in path.split('/') {
        current.push(part);
        if fs::symlink_metadata(&current)
            .map_err(|e| format!("{}: {e}", current.display()))?
            .file_type()
            .is_symlink()
        {
            return fail(format!("symlink prohibited: {}", current.display()));
        }
    }
    if !current.is_file() {
        return fail(format!("not a regular file: {path}"));
    }
    fs::read(&current).map_err(|e| format!("{path}: {e}"))
}
fn params(bytes: &[u8]) -> Result<()> {
    let mut previous = "";
    let mut keys = BTreeSet::new();
    for line in text(bytes)?.lines() {
        let (key, value) = line.split_once('=').ok_or("missing parameter separator")?;
        if key <= previous
            || key.is_empty()
            || !key
                .bytes()
                .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b"._-".contains(&b))
            || value.is_empty()
            || value.trim() != value
            || value.contains('=')
        {
            return fail(format!("noncanonical parameter: {line}"));
        }
        previous = key;
        keys.insert(key);
        if key.ends_with(".label") {
            if !value
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b" -_".contains(&b))
            {
                return fail("invalid era label");
            }
        } else if key == "grade.overlap" {
            if value != "reject" {
                return fail("unsupported grade overlap rule");
            }
        } else if key == "grade.selection" {
            if value != "latest-per-parcel" {
                return fail("unsupported grade selection rule");
            }
        } else {
            let number: i64 = value
                .parse()
                .map_err(|_| format!("invalid integer: {line}"))?;
            if number.to_string() != value {
                return fail(format!("noncanonical integer: {line}"));
            }
        }
    }
    for required in [
        "architecture.typology",
        "chunk.cm",
        "fixture.version",
        "grade.overlap",
        "grade.selection",
        "macro.cm",
        "region.a.rx",
        "region.a.rz",
        "region.b.rx",
        "region.b.rz",
        "region.cm",
        "terrain.natural_step.cm",
        "terrain.tile_step.cm",
    ] {
        if !keys.contains(required) {
            return fail(format!("missing required parameter: {required}"));
        }
    }
    for epoch in 0..=6 {
        for suffix in ["label", "year"] {
            if !keys.contains(format!("epoch.{epoch}.{suffix}").as_str()) {
                return fail("missing era mapping");
            }
        }
    }
    let document = text(bytes)?;
    for line in [
        "architecture.typology=1",
        "chunk.cm=10000",
        "fixture.version=1",
        "macro.cm=6400000",
        "region.a.rx=-1",
        "region.a.rz=0",
        "region.b.rx=0",
        "region.b.rz=0",
        "region.cm=400000",
        "terrain.natural_step.cm=25000",
        "terrain.tile_step.cm=1000",
    ] {
        if !document.lines().any(|v| v == line) {
            return fail(format!("S1 parameter mismatch: {line}"));
        }
    }
    Ok(())
}
fn source_paths(bytes: &[u8]) -> Result<Vec<&str>> {
    let mut previous = "";
    let mut paths = Vec::new();
    for line in text(bytes)?.lines() {
        if !path_ok(line) || line <= previous {
            return fail(format!("unsorted, duplicate or invalid path: {line}"));
        }
        previous = line;
        paths.push(line);
    }
    for path in [
        "Cargo.lock",
        "Cargo.toml",
        "crates/strata-core/Cargo.toml",
        "crates/strata-core/src/lib.rs",
        "crates/strata-math/Cargo.toml",
        "crates/strata-math/src/lib.rs",
        "crates/strata-world/Cargo.toml",
        "crates/strata-world/src/lib.rs",
        "crates/strata-world/src/records.rs",
        "docs/coordination/C1.md",
        PARAMS,
        "rust-toolchain.toml",
    ] {
        if !paths.contains(&path) {
            return fail(format!("missing mandatory generator input: {path}"));
        }
    }
    // A00 and producers review the complete source list before this tool is run.
    // These role paths are explicit staging allocations, not evidence of integration.
    for role in ["terrain", "history", "architecture", "decay"] {
        let prefix = format!("crates/strata-{role}/src/");
        let manifest_path = format!("crates/strata-{role}/Cargo.toml");
        if !paths.contains(&manifest_path.as_str())
            || !paths
                .iter()
                .any(|p| p.starts_with(&prefix) && p.ends_with(".rs"))
        {
            return fail(format!(
                "missing integrated semantic source role {role}; no S1 genesis emitted"
            ));
        }
    }
    Ok(paths)
}
fn git(root: &Path, args: &[&str]) -> Result<Vec<u8>> {
    let output = Command::new("git")
        .current_dir(root)
        .args(args)
        .output()
        .map_err(|e| e.to_string())?;
    if !output.status.success() {
        return fail(format!(
            "git failed: {}",
            String::from_utf8_lossy(&output.stderr)
        ));
    }
    Ok(output.stdout)
}
fn head(root: &Path) -> Result<String> {
    let bytes = git(root, &["rev-parse", "HEAD"])?;
    let value = std::str::from_utf8(&bytes)
        .map_err(|e| e.to_string())?
        .trim();
    if value.len() != 40
        || !value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return fail("expected exact Git commit SHA");
    }
    Ok(value.to_string())
}
fn generator(root: &Path, paths: &[&str], sha: &str) -> Result<Vec<u8>> {
    let mut out = String::from("STRATA-S1-GENERATOR-v1\n");
    for path in paths {
        let bytes = read_source(root, path)?;
        let object = format!("{sha}:{path}");
        if bytes != git(root, &["show", &object])? {
            return fail(format!("source differs from committed bytes: {path}"));
        }
        out.push_str(&format!("{} {path}\n", hex(&commitment(&bytes))));
        if out.len() > MAX_DOCUMENT {
            return fail("generator document too large");
        }
    }
    Ok(out.into_bytes())
}
fn manifest(generator: &[u8], parameters: &[u8]) -> Result<Manifest> {
    Manifest::new(Genesis {
        namespace: NAMESPACE,
        seed: std::array::from_fn(|i| i as u8),
        generator: commitment(generator),
        parameters: commitment(parameters),
        l: LIMIT,
        v: VERTICAL_LIMIT,
        final_epoch: 6,
        revision: 1,
    })
    .map_err(|e| format!("manifest: {e:?}"))
}
fn run() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 4 {
        return fail("usage: s1_manifest build|verify ROOT REVIEWED_SOURCE_LIST OUTPUT_DIR");
    }
    let mode = args[0].to_str().ok_or("invalid mode")?;
    let root = PathBuf::from(&args[1]);
    let list = fs::read(&args[2]).map_err(|e| e.to_string())?;
    let paths = source_paths(&list)?;
    let parameters = read_source(&root, PARAMS)?;
    params(&parameters)?;
    let sha = head(&root)?;
    let generator = generator(&root, &paths, &sha)?;
    if head(&root)? != sha || parameters != read_source(&root, PARAMS)? {
        return fail("source tree changed during assembly");
    }
    let expected = manifest(&generator, &parameters)?;
    let out = PathBuf::from(&args[3]);
    let raw = expected.encode();
    let world = hex(&expected.world_id().bytes());
    let world_text = format!("{world}\n");
    let build_json = format!(
        "{{\"commit\":\"{sha}\",\"stage\":\"s1-dev-candidate\",\"world_id\":\"{world}\",\"generator_digest\":\"{}\",\"parameter_digest\":\"{}\"}}\n",
        hex(&expected.genesis().generator),
        hex(&expected.genesis().parameters)
    );
    let files: [(&str, &[u8]); 5] = [
        ("build.json", build_json.as_bytes()),
        ("generator.txt", &generator),
        ("manifest.bin", &raw),
        ("params.txt", &parameters),
        ("world-id.txt", world_text.as_bytes()),
    ];
    let mut sums = String::new();
    for (name, bytes) in &files {
        writeln!(&mut sums, "{}  {name}", hex(&commitment(bytes))).map_err(|e| e.to_string())?;
    }
    match mode {
        "build" => {
            // Refuse existing directories to prevent accidental genesis overwrite.
            fs::create_dir(&out).map_err(|e| e.to_string())?;
            for (name, bytes) in files {
                fs::write(out.join(name), bytes).map_err(|e| e.to_string())?;
            }
            fs::write(out.join("SHA256SUMS"), &sums).map_err(|e| e.to_string())?;
        }
        "verify" => {
            for (name, bytes) in files {
                if fs::read(out.join(name)).map_err(|e| e.to_string())? != bytes {
                    return fail(format!("artifact mismatch: {name}"));
                }
            }
            if fs::read(out.join("SHA256SUMS")).map_err(|e| e.to_string())? != sums.as_bytes() {
                return fail("checksum list mismatch");
            }
            let stored_gen = fs::read(out.join("generator.txt")).map_err(|e| e.to_string())?;
            let stored_params = fs::read(out.join("params.txt")).map_err(|e| e.to_string())?;
            let raw = fs::read(out.join("manifest.bin")).map_err(|e| e.to_string())?;
            let actual = Manifest::decode(&raw).map_err(|e| format!("decode: {e:?}"))?;
            if stored_gen != generator || stored_params != parameters || actual != expected {
                return fail(
                    "S1 sources, parameters or manifest changed; explicit new genesis required",
                );
            }
            actual
                .verify_generator(&stored_gen)
                .map_err(|e| format!("{e:?}"))?;
            actual
                .verify_parameters(&stored_params)
                .map_err(|e| format!("{e:?}"))?;
        }
        _ => return fail("unsupported mode"),
    }
    println!("world_id={}", hex(&expected.world_id().bytes()));
    println!("generator_digest={}", hex(&expected.genesis().generator));
    println!("parameter_digest={}", hex(&expected.genesis().parameters));
    Ok(())
}
fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_noncanonical_paths_and_documents() {
        for p in [
            "",
            "/tmp/file",
            "../file",
            "a/../b",
            "a//b",
            "a/./b",
            "a\\b",
            "target/file",
            "x/manifest.bin",
        ] {
            assert!(!path_ok(p), "{p}");
        }
        assert!(path_ok("crates/strata-core/src/lib.rs"));
        for doc in [b"".as_slice(), b"a\r\n", b"a", b"\xef\xbb\xbfa\n"] {
            assert!(text(doc).is_err());
        }
        assert!(source_paths(b"z\na\n").is_err());
        assert!(source_paths(b"a\na\n").is_err());
        assert!(params(b"a=01\n").is_err());
        assert!(params(b"a=1\na=2\n").is_err());
    }
}
