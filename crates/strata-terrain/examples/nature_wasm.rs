//! Data-only WASM ABI for the common map provider.
use std::sync::Mutex;
use strata_terrain::successor::Nature;
static OUT: Mutex<Vec<u8>> = Mutex::new(Vec::new());
static WATER: Mutex<Vec<u8>> = Mutex::new(Vec::new());
#[unsafe(no_mangle)]
pub extern "C" fn a03_region(
    rx: i32,
    rz: i32,
    level: u32,
    a: u32,
    b: u32,
    c: u32,
    d: u32,
    e: u32,
    f: u32,
    g: u32,
    h: u32,
) -> i32 {
    let mut out = OUT.lock().unwrap();
    out.clear();
    let mut water = WATER.lock().unwrap();
    water.clear();
    let Ok(level) = u8::try_from(level) else {
        return 1;
    };
    let mut seed = [0; 32];
    for (i, v) in [a, b, c, d, e, f, g, h].into_iter().enumerate() {
        seed[i * 4..i * 4 + 4].copy_from_slice(&v.to_le_bytes());
    }
    let n = Nature::new(seed);
    match n.map(rx, rz, level) {
        Ok(tile) => {
            if level == 0 {
                let Ok(geometry) = n.water_geometry(&tile) else {
                    return 1;
                };
                *water = geometry.json().into_bytes();
            }
            *out = tile.bytes();
            0
        }
        Err(_) => 1,
    }
}
#[unsafe(no_mangle)]
pub extern "C" fn a03_region_ptr() -> *const u8 {
    OUT.lock().unwrap().as_ptr()
}
#[unsafe(no_mangle)]
pub extern "C" fn a03_region_len() -> usize {
    OUT.lock().unwrap().len()
}

#[unsafe(no_mangle)]
pub extern "C" fn a03_water_ptr() -> *const u8 {
    WATER.lock().unwrap().as_ptr()
}
#[unsafe(no_mangle)]
pub extern "C" fn a03_water_len() -> usize {
    WATER.lock().unwrap().len()
}
