//! A06 render-only seed adapter using A01's actual Manifest and SHA-256.
use strata_core::{domain_hash, hex, Manifest};

fn object_id(s: &str) -> Result<[u8; 32], String> {
    if s.len() != 64 || !s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err("invalid semantic object ID".into());
    }
    let mut result = [0; 32];
    for (i, b) in result.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(|e| e.to_string())?;
    }
    if result == [0; 32] {
        return Err("zero semantic ID".into());
    }
    Ok(result)
}

fn visual_seed(world: [u8; 32], object: [u8; 32], version: u32, slot: u64) -> u64 {
    let mut bytes = [0; 76];
    bytes[..32].copy_from_slice(&world);
    bytes[32..64].copy_from_slice(&object);
    bytes[64..68].copy_from_slice(&version.to_le_bytes());
    bytes[68..].copy_from_slice(&slot.to_le_bytes());
    let digest = domain_hash(b"STRATA/visual/C1", &bytes);
    u64::from_le_bytes(digest[..8].try_into().unwrap())
}

fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 6 {
        return Err("usage: visual-seed MANIFEST GENERATOR_PARAMS_FILE PARAMETER_FILE BUILDING_ID VERSION SLOT".into());
    }
    let read = |i: usize, max: u64| -> Result<Vec<u8>, String> {
        let path = &args[i];
        if std::fs::metadata(path).map_err(|e| e.to_string())?.len() > max {
            return Err("input limit".into());
        }
        std::fs::read(path).map_err(|e| e.to_string())
    };
    let m = Manifest::decode(&read(0, 160)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(1, 16 * 1024 * 1024)?)
        .map_err(|e| format!("{e:?}"))?;
    m.verify_parameters(&read(2, 16 * 1024 * 1024)?)
        .map_err(|e| format!("{e:?}"))?;
    let object = object_id(&args[3])?;
    let version = args[4].parse::<u32>().map_err(|e| e.to_string())?;
    let slot = args[5].parse::<u64>().map_err(|e| e.to_string())?;
    let world = m.world_id().bytes();
    println!("{} {}", hex(&world), visual_seed(world, object, version, slot));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn visual_domain_is_stable_and_separate() {
        let base = visual_seed([1; 32], [2; 32], 2, 0);
        assert_eq!(base, visual_seed([1; 32], [2; 32], 2, 0));
        assert_ne!(base, visual_seed([1; 32], [2; 32], 2, 1));
        assert_ne!(base, visual_seed([2; 32], [2; 32], 2, 0));
        assert_ne!(base, visual_seed([1; 32], [3; 32], 2, 0));
        assert_ne!(base, visual_seed([1; 32], [2; 32], 3, 0));
    }
}
