use strata_a01_core::*;

#[test]
fn golden_and_identity() {
    assert_eq!(vector_text(), include_str!("../fixtures/vectors.txt"));
    let m = dev_manifest([42; 32]);
    let raw = m.encode();
    assert_eq!(Manifest::decode(&raw), Ok(m.clone()));
    for index in [12, 44, 100, 104, 136] {
        let mut changed = raw;
        changed[index] ^= 1;
        assert_ne!(m.world_id(), Manifest::decode(&changed).unwrap().world_id());
    }
    assert_eq!(m.verify_parameters(&[1, 0, 0, 0]), Ok(()));
    assert_eq!(m.verify_parameters(&[2, 0, 0, 0]), Err(Error::Parameters));
    assert_eq!(m.verify_generator([0; 32]), Err(Error::Generator));
    assert_eq!(m.verify_generator(std::array::from_fn(|i| (i + 32) as u8)), Ok(()));
}
#[test]
fn rejects_bad_manifest() {
    let b = dev_manifest([0; 32]).encode();
    for n in 0..b.len() {
        assert_eq!(Manifest::decode(&b[..n]), Err(Error::Length));
    }
    assert_eq!(Manifest::decode(&[0; 153]), Err(Error::Length));
    for (offset, error) in [
        (0, Error::Magic), (4, Error::Version), (6, Error::Version),
        (8, Error::Version), (10, Error::Version), (76, Error::Grid),
        (84, Error::Grid), (92, Error::Grid), (96, Error::Grid),
    ] {
        let mut bad = b;
        bad[offset] ^= 0x80;
        assert_eq!(Manifest::decode(&bad), Err(error));
    }
    for (lo, hi, error) in [
        (44, 76, Error::Generator), (104, 136, Error::Parameters), (136, 152, Error::Namespace),
    ] {
        let mut bad = b;
        bad[lo..hi].fill(0);
        assert_eq!(Manifest::decode(&bad), Err(error));
    }
    assert_eq!(parameter_digest(&[]), Err(Error::Parameters));
    assert_eq!(parameter_digest(&vec![0; MAX_PARAMS + 1]), Err(Error::Parameters));
}
#[test]
fn arithmetic_and_bounds() {
    assert_eq!(Coord::new(i64::MIN), Err(Error::Coordinate));
    assert_eq!(Coord::new(LIMIT), Err(Error::Coordinate));
    let max = Coord::new(LIMIT - 1).unwrap();
    assert_eq!(max.checked_add(i64::MAX), Err(Error::Coordinate));
    assert_eq!(max.checked_sub(Coord::new(-LIMIT).unwrap()), Err(Error::Coordinate));
    assert_eq!(Coord::from_meters(i64::MAX), Err(Error::Coordinate));
    assert_eq!(max.scale(i64::MAX, 1), Err(Error::Coordinate));
    assert_eq!(max.scale(1, 0), Err(Error::Divisor));
    for (x, expected) in [(-5, -2), (-3, -2), (-1, 0), (1, 0), (3, 2), (5, 2)] {
        assert_eq!(Coord::new(x).unwrap().scale(1, 2).unwrap().cm(), expected);
    }
    assert_eq!(Vertical::new(VERTICAL_LIMIT), Err(Error::Coordinate));
    assert_eq!(Vertical::new(-VERTICAL_LIMIT).unwrap().checked_add(i64::MIN), Err(Error::Coordinate));
}
#[test]
fn grid_properties() {
    for k in -1000i64..=1000 {
        for offset in [-1, 0, 1, REGION_CM - 1] {
            let x = k * REGION_CM + offset;
            let c = Coord::new(x).unwrap();
            for grid in [Grid::Region, Grid::Chunk] {
                let (q, r) = c.split(grid);
                let d = grid.size();
                assert!((0..d).contains(&r));
                assert_eq!(q * d + r, x);
            }
            assert_eq!(c.split(Grid::Chunk).0.div_euclid(64), c.split(Grid::Region).0);
        }
    }
    let world = dev_manifest([0; 32]).world_id();
    assert_eq!(edge_id(world, (-1, 0), (0, 0)), edge_id(world, (0, 0), (-1, 0)));
    assert_eq!(edge_id(world, (0, 0), (1, 1)), Err(Error::Edge));
    assert_eq!(edge_id(world, (0, 0), (0, 0)), Err(Error::Edge));
    assert_eq!(Grid::Region.id(world, i64::MAX, 0), Err(Error::Coordinate));
}
#[test]
fn ordering_and_separation() {
    let world = dev_manifest([5; 32]).world_id();
    let calc = |(x,z,s,o,c): (i64,i64,u16,u64,u64)| {
        let region = Grid::Region.at(world, Coord::new(x).unwrap(), Coord::new(z).unwrap());
        let mut semantic = [0;24];
        semantic[..8].copy_from_slice(&x.to_le_bytes());
        semantic[8..16].copy_from_slice(&z.to_le_bytes());
        semantic[16..].copy_from_slice(&o.to_le_bytes());
        let k = Key::new(world, Stage::try_from(s).unwrap(), region, &semantic).unwrap();
        (k.sample(c), k.object_id())
    };
    let expected: Vec<_> = CASES.iter().copied().map(calc).collect();
    for shift in 0..CASES.len() {
        for i in (0..CASES.len()).rev() {
            let index = (i + shift) % CASES.len();
            assert_eq!(calc(CASES[index]), expected[index]);
        }
    }
    let base = calc((0,0,1,0,0));
    for variant in [(0,0,2,0,0),(0,0,1,1,0),(1,0,1,0,0),(0,1,1,0,0)] {
        let other = calc(variant);
        assert_ne!(base.0, other.0);
        assert_ne!(base.1, other.1);
    }
    let other = calc((0,0,1,0,1));
    assert_ne!(base.0, other.0);
    assert_eq!(base.1, other.1);
    assert_eq!(Stage::try_from(0), Err(Error::Stage));
    assert_eq!(Stage::try_from(65535), Err(Error::Stage));
    let key = Key::new(world, Stage::Nature, [0;32], b"test").unwrap();
    assert!(matches!(Key::new(world, Stage::Nature, [0;32], &[]), Err(Error::Length)));
    for i in 0..1000 {
        assert!(key.bounded(i, 17).unwrap() < 17);
    }
    assert_ne!(key.object_id(), Key::new(world, Stage::Nature, [1;32], b"test").unwrap().object_id());
}
