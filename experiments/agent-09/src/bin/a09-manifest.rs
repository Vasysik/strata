//! Development fixture only; use the actual S1 manifest in A10.
fn main() -> std::io::Result<()> {
    let output = std::env::args_os().nth(1).ok_or_else(|| {
        std::io::Error::new(std::io::ErrorKind::InvalidInput, "expected output path")
    })?;
    let manifest = strata_world::fixture::dev_manifest(std::array::from_fn(|i| i as u8));
    std::fs::write(output, manifest.encode())
}
