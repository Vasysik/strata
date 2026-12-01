//! Experimental cosmetic-only material pipeline. Not a canonical world generator.
#![forbid(unsafe_code)]

pub const TILE: usize = 64;
pub const GUTTER: usize = 2;
pub const STRIDE: usize = TILE + GUTTER * 2;
pub const WIDTH: usize = STRIDE * 6;
pub const HEIGHT: usize = STRIDE * 3;
pub const VISUAL_VERSION: u32 = 3;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u16)]
pub enum Material {
    Concrete = 1,
    PanelJoint = 2,
    Asphalt = 3,
    Steel = 4,
    Glass = 5,
    Paint = 6,
}
pub const MATERIALS: [Material; 6] = [
    Material::Concrete,
    Material::PanelJoint,
    Material::Asphalt,
    Material::Steel,
    Material::Glass,
    Material::Paint,
];

/// C1 scalar registry; the common type remains owned by A01.
impl TryFrom<u16> for Material {
    type Error = UnknownMaterial;

    fn try_from(id: u16) -> Result<Self, Self::Error> {
        match id {
            1 => Ok(Self::Concrete),
            2 => Ok(Self::PanelJoint),
            3 => Ok(Self::Asphalt),
            4 => Ok(Self::Steel),
            5 => Ok(Self::Glass),
            6 => Ok(Self::Paint),
            _ => Err(UnknownMaterial),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct UnknownMaterial;

impl Material {
    pub fn id(self) -> u16 {
        self as u16
    }

    fn column(self) -> usize {
        usize::from(self.id() - 1)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Exposure {
    pub age_years: u16,
    pub moisture: u16,
    pub exposure: u16,
    pub maintenance: u16,
    pub abandoned: bool,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InputError {
    Age,
    Moisture,
    Exposure,
    Maintenance,
}

impl Exposure {
    pub fn validate(self) -> Result<(), InputError> {
        if self.age_years > 300 {
            return Err(InputError::Age);
        }
        if self.moisture > 1000 {
            return Err(InputError::Moisture);
        }
        if self.exposure > 1000 {
            return Err(InputError::Exposure);
        }
        if self.maintenance > 1000 {
            return Err(InputError::Maintenance);
        }
        Ok(())
    }
}
pub const SCENARIOS: [Exposure; 3] = [
    Exposure {
        age_years: 1,
        moisture: 300,
        exposure: 600,
        maintenance: 950,
        abandoned: false,
    },
    Exposure {
        age_years: 35,
        moisture: 500,
        exposure: 700,
        maintenance: 550,
        abandoned: false,
    },
    Exposure {
        age_years: 70,
        moisture: 750,
        exposure: 850,
        maintenance: 0,
        abandoned: true,
    },
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Weathering {
    pub wear: u16,
    pub wetness: u16,
}

pub fn weathering(material: Material, input: Exposure) -> Result<Weathering, InputError> {
    input.validate()?;
    let age = u32::from(input.age_years).min(100) * 10;
    let water = u32::from(input.moisture);
    let exposed = u32::from(input.exposure);
    let neglect = 1000 - u32::from(input.maintenance);
    let (aging, moisture, exposure) = match material {
        Material::Concrete => (5, 3, 2),
        Material::PanelJoint => (4, 4, 2),
        Material::Asphalt => (5, 2, 3),
        Material::Steel => (3, 5, 2),
        Material::Glass => (2, 4, 4),
        Material::Paint => (4, 3, 3),
    };
    // Age gates cumulative damage; maintenance reduces but never reverses it here.
    let stress = (age * aging + water * moisture + exposed * exposure) / 10;
    let wear = (stress * age / 1000 * (250 + neglect * 3 / 4) / 1000
        + if input.abandoned { 160 } else { 0 })
    .min(1000);
    let wetness = (water * (350 + exposed * 650 / 1000) / 1000).min(1000);
    Ok(Weathering {
        wear: wear as u16,
        wetness: wetness as u16,
    })
}

/// Render-only environment controls. Never modify a semantic plan or collider.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Atmosphere {
    pub vegetation: u16,
    pub cloud: u16,
    pub fog: u16,
    pub rain: u16,
}

pub fn atmosphere(input: Exposure) -> Result<Atmosphere, InputError> {
    input.validate()?;
    let moisture = u32::from(input.moisture);
    let neglect = 1000 - u32::from(input.maintenance);
    let years = u32::from(input.age_years).min(100);
    let vegetation = if input.abandoned {
        moisture * neglect / 1000 * years / 100
    } else {
        moisture * neglect / 4000 * years / 100
    };
    Ok(Atmosphere {
        vegetation: vegetation as u16,
        cloud: (300 + moisture * 7 / 10) as u16,
        fog: (moisture * 3 / 5) as u16,
        rain: (moisture.saturating_sub(400) * 5 / 3) as u16,
    })
}

/// A semantic variant must be supplied by the authoritative history/architecture
/// pipeline. Cosmetic sampling cannot create these events or alter collision.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OpeningEvent {
    Boarded,
    Blocked,
    StructuralLoss,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OpeningVariant {
    Intact,
    Boarded,
    Blocked,
    StructuralLoss,
}
pub fn opening_variant(event: Option<OpeningEvent>) -> OpeningVariant {
    match event {
        None => OpeningVariant::Intact,
        Some(OpeningEvent::Boarded) => OpeningVariant::Boarded,
        Some(OpeningEvent::Blocked) => OpeningVariant::Blocked,
        Some(OpeningEvent::StructuralLoss) => OpeningVariant::StructuralLoss,
    }
}

// Stateless non-cryptographic visual hash; integer operations are explicit.
fn mix(mut x: u64) -> u64 {
    x ^= x >> 30;
    x = x.wrapping_mul(0xbf58476d1ce4e5b9);
    x ^= x >> 27;
    x = x.wrapping_mul(0x94d049bb133111eb);
    x ^ (x >> 31)
}
fn hash(seed: u64, x: usize, y: usize, stream: u64) -> i32 {
    (mix(seed
        ^ (x as u64).wrapping_mul(0x9e3779b97f4a7c15)
        ^ (y as u64).wrapping_mul(0xd1b54a32d192ed03)
        ^ stream.wrapping_mul(0x94d049bb133111eb))
        >> 56) as i32
}
fn lerp(a: i32, b: i32, t: usize, step: usize) -> i32 {
    (a * (step - t) as i32 + b * t as i32) / step as i32
}
// Periodic bilinear value noise: lattice wraps at tile boundary.
fn noise(seed: u64, x: usize, y: usize, step: usize, stream: u64) -> i32 {
    let n = TILE / step;
    let (a, b) = (x / step, y / step);
    let (c, d) = ((a + 1) % n, (b + 1) % n);
    lerp(
        lerp(
            hash(seed, a, b, stream),
            hash(seed, c, b, stream),
            x % step,
            step,
        ),
        lerp(
            hash(seed, a, d, stream),
            hash(seed, c, d, stream),
            x % step,
            step,
        ),
        y % step,
        step,
    )
}
fn byte(x: i32) -> u8 {
    x.clamp(0, 255) as u8
}
fn tone(base: [i32; 3], delta: i32) -> [u8; 3] {
    [
        byte(base[0] + delta),
        byte(base[1] + delta),
        byte(base[2] + delta),
    ]
}
fn blend(a: [u8; 3], b: [i32; 3], alpha: i32) -> [u8; 3] {
    let t = alpha.clamp(0, 1000);
    std::array::from_fn(|i| byte((i32::from(a[i]) * (1000 - t) + b[i] * t) / 1000))
}
fn sample(seed: u64, m: Material, w: Weathering, x: usize, y: usize) -> ([u8; 3], u8) {
    let seed = mix(seed ^ u64::from(m.id()) ^ (u64::from(VISUAL_VERSION) << 32));
    let fine = hash(seed, x, y, 1) - 128;
    let coarse = noise(seed, x, y, 16, 2);
    let patch = noise(seed, x, y, 4, 3);
    // Periodic, elongated runoff channels with a slow vertical variation.
    let streak = (noise(seed, x, 0, 4, 4) * 3 + noise(seed, x, y, 16, 5)) / 4;
    let wear = i32::from(w.wear);
    let wet = i32::from(w.wetness);
    let stain = ((coarse + streak - 220).max(0) * wear) / 3000;
    // Moisture follows local pores and runoff rather than uniformly darkening
    // a whole facade. The underlying pattern is stable across historical rows.
    let damp = ((255 - coarse + streak) * wet / 510).min(1000);
    let rust = ((patch + coarse + wear / 3 - 350).max(0) * wear / 160).min(1000);
    let mut rough = match m {
        Material::Concrete => 205,
        Material::PanelJoint => 210,
        Material::Asphalt => 225,
        Material::Steel => 125,
        Material::Glass => 45,
        Material::Paint => 150,
    };
    let mut rgb = match m {
        Material::Concrete => tone([157, 158, 151], fine / 10 + (coarse - 128) / 9 - stain),
        Material::PanelJoint => {
            let seam = x < 2 || y < 2 || x >= TILE - 2 || y >= TILE - 2;
            tone(
                if seam { [81, 85, 82] } else { [150, 151, 145] },
                fine / 12 + (patch - 128) / 14 - stain,
            )
        }
        Material::Asphalt => {
            rough -= wet / 8;
            let puddle = (coarse < 125) as i32 * wet / 24;
            tone(
                [93, 98, 96],
                fine / 5 + (patch - 128) / 12 - puddle - stain / 3,
            )
        }
        Material::Steel => {
            rough += rust / 12;
            blend(
                tone([124, 132, 132], fine / 15 + (streak - 128) / 12),
                [111, 77, 62],
                rust,
            )
        }
        Material::Glass => {
            rough += wear / 9;
            blend(
                tone([105, 127, 131], (coarse - 128) / 6 + fine / 24),
                [143, 143, 128],
                (streak + patch - 160).max(0) * wear / 230,
            )
        }
        Material::Paint => {
            let peel = ((patch + coarse + wear / 2 - 340).max(0) * wear / 100).min(1000);
            rough += peel / 14;
            blend(
                tone([175, 177, 164], fine / 16 - stain / 3 - wear / 30),
                [109, 112, 105],
                peel,
            )
        }
    };
    if matches!(
        m,
        Material::Concrete | Material::PanelJoint | Material::Paint
    ) {
        rgb = blend(rgb, [79, 84, 81], damp * 2 / 5);
        rough -= damp / 18;
    } else if m == Material::Steel {
        rgb = blend(rgb, [65, 70, 69], wet / 8);
    }
    (rgb, byte(rough))
}

/// Fixed dimensions, row-major RGBA8 albedo (opaque) and R8 roughness.
/// Interior tile origin excludes a 2-pixel periodic gutter.
#[derive(Debug, Eq, PartialEq)]
pub struct Atlas {
    pub rgba: Vec<u8>,
    pub roughness: Vec<u8>,
}
pub fn tile_origin(material: Material, row: usize) -> Option<(usize, usize)> {
    if row >= 3 {
        return None;
    }
    Some((material.column() * STRIDE + GUTTER, row * STRIDE + GUTTER))
}
pub fn atlas(seed: u64, inputs: [Exposure; 3]) -> Result<Atlas, InputError> {
    for input in inputs {
        input.validate()?;
    }
    let mut rgba = vec![0; WIDTH * HEIGHT * 4];
    let mut roughness = vec![0; WIDTH * HEIGHT];
    for (row, input) in inputs.into_iter().enumerate() {
        for m in MATERIALS {
            let w = weathering(m, input)?;
            for py in 0..STRIDE {
                for px in 0..STRIDE {
                    let x = (px + TILE - GUTTER) % TILE;
                    let y = (py + TILE - GUTTER) % TILE;
                    let (rgb, rough) = sample(seed, m, w, x, y);
                    let i = (row * STRIDE + py) * WIDTH + m.column() * STRIDE + px;
                    rgba[i * 4..i * 4 + 3].copy_from_slice(&rgb);
                    rgba[i * 4 + 3] = 255;
                    roughness[i] = rough;
                }
            }
        }
    }
    Ok(Atlas { rgba, roughness })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn c1_material_registry() {
        for (i, material) in MATERIALS.into_iter().enumerate() {
            assert_eq!(material.id(), i as u16 + 1);
            assert_eq!(Material::try_from(material.id()), Ok(material));
            assert_eq!(
                tile_origin(material, 0),
                Some((i * STRIDE + GUTTER, GUTTER))
            );
        }
        for id in [0, 7, u16::MAX] {
            assert_eq!(Material::try_from(id), Err(UnknownMaterial));
        }
    }
    #[test]
    fn bounded_and_monotonic() {
        for m in MATERIALS {
            let mut last = 0;
            for age in 0..=300 {
                let w = weathering(
                    m,
                    Exposure {
                        age_years: age,
                        ..SCENARIOS[2]
                    },
                )
                .unwrap();
                assert!(w.wear >= last && w.wear <= 1000 && w.wetness <= 1000);
                last = w.wear;
            }
            let a = SCENARIOS.map(|i| weathering(m, i).unwrap().wear);
            assert!(a[0] < a[1] && a[1] < a[2]);
            let dry = weathering(
                m,
                Exposure {
                    moisture: 0,
                    ..SCENARIOS[2]
                },
            )
            .unwrap();
            assert_eq!(dry.wetness, 0);
            assert!(dry.wear <= last);
            let maintained = weathering(
                m,
                Exposure {
                    maintenance: 1000,
                    ..SCENARIOS[2]
                },
            )
            .unwrap();
            assert!(maintained.wear < last);
        }
    }
    #[test]
    fn atmosphere_is_bounded_and_responds_to_neglect() {
        let abandoned = atmosphere(SCENARIOS[2]).unwrap();
        let maintained = atmosphere(Exposure {
            maintenance: 1000,
            ..SCENARIOS[2]
        })
        .unwrap();
        assert_eq!(maintained.vegetation, 0);
        assert!(abandoned.vegetation > maintained.vegetation);
        for moisture in 0..=1000 {
            let a = atmosphere(Exposure {
                moisture,
                ..SCENARIOS[2]
            })
            .unwrap();
            assert!(a.vegetation <= 1000);
            assert!(a.cloud <= 1000 && a.fog <= 1000 && a.rain <= 1000);
        }
        assert_eq!(
            atmosphere(Exposure {
                moisture: 1001,
                ..SCENARIOS[2]
            }),
            Err(InputError::Moisture)
        );
    }
    #[test]
    fn wet_concrete_is_darker_but_remains_opaque() {
        let dry = Weathering {
            wear: 500,
            wetness: 0,
        };
        let wet = Weathering {
            wear: 500,
            wetness: 1000,
        };
        let mut darker = 0;
        for y in 0..TILE {
            for x in 0..TILE {
                let (a, ar) = sample(42, Material::Concrete, dry, x, y);
                let (b, br) = sample(42, Material::Concrete, wet, x, y);
                assert!(br <= ar);
                assert!(b.iter().all(|&channel| channel >= 60));
                if b[0] < a[0] {
                    darker += 1;
                }
            }
        }
        assert!(darker > TILE * TILE / 2);
    }
    #[test]
    fn invalid_inputs() {
        let i = SCENARIOS[0];
        for (bad, err) in [
            (
                Exposure {
                    age_years: 301,
                    ..i
                },
                InputError::Age,
            ),
            (
                Exposure {
                    moisture: 1001,
                    ..i
                },
                InputError::Moisture,
            ),
            (
                Exposure {
                    exposure: 1001,
                    ..i
                },
                InputError::Exposure,
            ),
            (
                Exposure {
                    maintenance: u16::MAX,
                    ..i
                },
                InputError::Maintenance,
            ),
        ] {
            assert_eq!(atlas(0, [i, bad, i]), Err(err));
        }
        assert_eq!(tile_origin(Material::Paint, usize::MAX), None);
    }
    #[test]
    fn deterministic_and_seed_sensitive() {
        for seed in [0, 1, 42, u64::MAX] {
            let a = atlas(seed, SCENARIOS).unwrap();
            assert_eq!(a, atlas(seed, SCENARIOS).unwrap());
            assert_ne!(a, atlas(seed.wrapping_add(1), SCENARIOS).unwrap());
            assert_eq!(a.rgba.len(), WIDTH * HEIGHT * 4);
            assert_eq!(a.roughness.len(), WIDTH * HEIGHT);
            assert!(a.rgba.iter().skip(3).step_by(4).all(|&a| a == 255));
        }
    }
    #[test]
    fn gutters_and_row_independence() {
        let a = atlas(42, SCENARIOS).unwrap();
        let mut reordered = SCENARIOS;
        reordered.reverse();
        let b = atlas(42, reordered).unwrap();
        for row in 0..3 {
            for m in MATERIALS {
                let (ox, oy) = tile_origin(m, row).unwrap();
                for y in 0..STRIDE {
                    for x in 0..STRIDE {
                        let i = (oy - GUTTER + y) * WIDTH + ox - GUTTER + x;
                        let j = (oy + (y + TILE - GUTTER) % TILE) * WIDTH
                            + ox
                            + (x + TILE - GUTTER) % TILE;
                        let k = ((2 - row) * STRIDE + y) * WIDTH + ox - GUTTER + x;
                        assert_eq!(a.rgba[i * 4..i * 4 + 4], a.rgba[j * 4..j * 4 + 4]);
                        assert_eq!(a.roughness[i], a.roughness[j]);
                        assert_eq!(a.rgba[i * 4..i * 4 + 4], b.rgba[k * 4..k * 4 + 4]);
                        assert_eq!(a.roughness[i], b.roughness[k]);
                    }
                }
            }
        }
    }
    #[test]
    fn semantic_damage_is_explicit() {
        for m in MATERIALS {
            for i in SCENARIOS {
                let _ = weathering(m, i).unwrap();
                assert_eq!(opening_variant(None), OpeningVariant::Intact);
            }
        }
        assert_eq!(
            opening_variant(Some(OpeningEvent::Boarded)),
            OpeningVariant::Boarded
        );
        assert_eq!(
            opening_variant(Some(OpeningEvent::Blocked)),
            OpeningVariant::Blocked
        );
        assert_eq!(
            opening_variant(Some(OpeningEvent::StructuralLoss)),
            OpeningVariant::StructuralLoss
        );
    }
}
