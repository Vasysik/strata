use strata_core::{Error, Manifest, LIMIT, REGION_CM};
use strata_math::{Coord, Vec3};
use strata_world::fixture::{dev_manifest, vector_text, CASES};
use strata_world::{edge_id, grid_at, grid_id, Grid, ObjectKey, Stage};

#[test]
fn golden_and_identity() {
    assert_eq!(
        vector_text(),
        include_str!("../../../experiments/agent-01/fixtures/vectors.txt")
    );
    let m = dev_manifest([42; 32]);
    assert_eq!(Manifest::decode(&m.encode()), Ok(m.clone()));
    for index in [16, 32, 64, 96, 152, 156] {
        let mut changed = m.encode();
        changed[index] ^= 2;
        assert_ne!(m.world_id(), Manifest::decode(&changed).unwrap().world_id());
    }
    assert_eq!(m.verify_parameters(b"fixture-parameters-v1"), Ok(()));
    assert_eq!(m.verify_parameters(b"other"), Err(Error::Parameters));
    assert_eq!(m.verify_generator(b"fixture-generator-v1"), Ok(()));
    assert_eq!(m.verify_generator(b"other"), Err(Error::Generator));
}
#[test]
fn rejects_bad_manifest() {
    let b = dev_manifest([0; 32]).encode();
    for n in 0..b.len() {
        assert_eq!(Manifest::decode(&b[..n]), Err(Error::Length));
    }
    assert_eq!(Manifest::decode(&[0; 161]), Err(Error::Length));
    // Big-endian versions must not negotiate or decode as C1.
    let mut be = b;
    be[8..10].copy_from_slice(&1u16.to_be_bytes());
    assert_eq!(Manifest::decode(&be), Err(Error::Version));
    for (offset, error) in [
        (0, Error::Magic),
        (8, Error::Version),
        (10, Error::Version),
        (12, Error::Version),
        (14, Error::Version),
        (144, Error::Grid),
        (148, Error::Grid),
    ] {
        let mut bad = b;
        bad[offset] ^= 0x80;
        assert_eq!(Manifest::decode(&bad), Err(error));
    }
    for (lo, hi, error) in [
        (16, 32, Error::Namespace),
        (64, 96, Error::Generator),
        (96, 128, Error::Parameters),
        (128, 136, Error::Coordinate),
        (136, 144, Error::Coordinate),
        (152, 156, Error::Epoch),
        (156, 160, Error::Generator),
    ] {
        let mut bad = b;
        bad[lo..hi].fill(0);
        assert_eq!(Manifest::decode(&bad), Err(error));
    }
}
#[test]
fn arithmetic_and_bounds() {
    assert_eq!(Coord::new(i64::MIN), Err(Error::Coordinate));
    assert_eq!(Coord::new(LIMIT), Err(Error::Coordinate));
    let max = Coord::new(LIMIT - 1).unwrap();
    assert_eq!(max.checked_add(i64::MAX), Err(Error::Coordinate));
    assert_eq!(
        max.checked_sub(Coord::new(-LIMIT).unwrap()),
        Err(Error::Coordinate)
    );
    assert_eq!(Coord::from_meters(i64::MAX), Err(Error::Coordinate));
    assert_eq!(max.scale_floor(i64::MAX, 1), Err(Error::Coordinate));
    assert_eq!(max.scale_floor(1, 0), Err(Error::Divisor));
    assert_eq!(Coord::new(-1).unwrap().scale_floor(1, 2).unwrap().cm(), -1);
    let mut g = dev_manifest([0; 32]).genesis().clone();
    g.l = 10;
    g.v = 5;
    let m = Manifest::new(g).unwrap();
    let p = Vec3 {
        x: -10,
        y: -5,
        z: 9,
    };
    assert_eq!(p.validate(&m), Ok(()));
    assert_eq!(
        p.translate(Vec3 { x: 0, y: 10, z: 0 }, &m),
        Err(Error::Coordinate)
    );
    assert_eq!(
        grid_at(
            Grid::Region,
            &m,
            Coord::new(10).unwrap(),
            Coord::new(0).unwrap()
        ),
        Err(Error::Coordinate)
    );
}
#[test]
fn grid_properties() {
    for k in -1000i64..=1000 {
        for offset in [-1, 0, 1, REGION_CM - 1] {
            let x = k * REGION_CM + offset;
            let c = Coord::new(x).unwrap();
            for grid in [Grid::Region, Grid::Chunk, Grid::Macro] {
                let (q, r) = c.split(grid);
                let d = grid.size();
                assert!((0..d).contains(&r));
                assert_eq!(q * d + r, x);
            }
            assert_eq!(
                c.split(Grid::Chunk).0.div_euclid(40),
                c.split(Grid::Region).0
            );
            assert_eq!(
                c.split(Grid::Region).0.div_euclid(16),
                c.split(Grid::Macro).0
            );
        }
    }
    let m = dev_manifest([0; 32]);
    for grid in [Grid::Region, Grid::Macro] {
        assert_eq!(
            edge_id(&m, grid, (-1, 0), (0, 0)),
            edge_id(&m, grid, (0, 0), (-1, 0))
        );
        assert_eq!(edge_id(&m, grid, (0, 0), (1, 1)), Err(Error::Edge));
    }
    assert_eq!(
        grid_id(Grid::Region, &m, i64::MAX, 0),
        Err(Error::Coordinate)
    );
}
#[test]
fn ordering_and_separation() {
    let m = dev_manifest([5; 32]);
    let calc = |(x, z, s, o, c): (i64, i64, u32, u64, u64)| {
        let region = grid_at(
            Grid::Region,
            &m,
            Coord::new(x).unwrap(),
            Coord::new(z).unwrap(),
        )
        .unwrap();
        let id = ObjectKey {
            stage: Stage::try_from(s).unwrap(),
            parent: region,
            anchor: Vec3 { x, y: 0, z },
            birth_epoch: 1,
            slot: o,
        }
        .id(&m)
        .unwrap();
        (id.sample(c), id)
    };
    let expected: Vec<_> = CASES.iter().copied().map(calc).collect();
    for shift in 0..CASES.len() {
        for i in (0..CASES.len()).rev() {
            let index = (i + shift) % CASES.len();
            assert_eq!(calc(CASES[index]), expected[index]);
        }
    }
    let base = calc((0, 0, 1, 0, 0));
    for variant in [
        (0, 0, 2, 0, 0),
        (0, 0, 1, 1, 0),
        (1, 0, 1, 0, 0),
        (0, 1, 1, 0, 0),
    ] {
        let other = calc(variant);
        assert_ne!(base.0, other.0);
        assert_ne!(base.1, other.1);
    }
    let other = calc((0, 0, 1, 0, 1));
    assert_ne!(base.0, other.0);
    assert_eq!(base.1, other.1);
    assert_eq!(Stage::try_from(0), Err(Error::Stage));
    assert_eq!(Stage::try_from(0x80000001), Err(Error::Stage));
    let key = ObjectKey {
        stage: Stage::Building,
        parent: [1; 32],
        anchor: Vec3 { x: 0, y: 0, z: 0 },
        birth_epoch: 1,
        slot: 1,
    };
    let id = key.id(&m).unwrap();
    assert_ne!(
        id,
        ObjectKey {
            birth_epoch: 2,
            ..key
        }
        .id(&m)
        .unwrap()
    );
    assert_ne!(
        id,
        ObjectKey {
            parent: [2; 32],
            ..key
        }
        .id(&m)
        .unwrap()
    );
    assert_eq!(
        ObjectKey {
            birth_epoch: 101,
            ..key
        }
        .id(&m),
        Err(Error::Epoch)
    );
    for i in 0..1000 {
        let (value, draw) = id.bounded(i, 17).unwrap();
        assert!(value < 17 && draw >= i);
    }
}
