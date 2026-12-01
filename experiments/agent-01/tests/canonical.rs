use strata_a01_core::*;
#[test]
fn golden_and_roundtrip() {
    assert_eq!(vector_text(), include_str!("../fixtures/vectors.txt"));
    let m = dev_manifest([42;32]);
    assert_eq!(Manifest::decode(&m.encode()), Ok(m.clone()));
    assert_ne!(m.world_id(), dev_manifest([43;32]).world_id());
    assert_ne!(m.world_id(), Manifest::new(*b"strata-dev-a01\0\0", [42;32], MAX_CM, 101).unwrap().world_id());
}
#[test]
fn rejects_bad_manifest() {
    let b = dev_manifest([0;32]).encode();
    for n in 0..b.len() { assert_eq!(Manifest::decode(&b[..n]), Err(Error::Length)); }
    assert_eq!(Manifest::decode(&[0;81]), Err(Error::Length));
    for (offset, error) in [(0,Error::Magic),(8,Error::Version),(10,Error::Version),
        (14,Error::Version),(76,Error::Region)] {
        let mut bad = b; bad[offset] ^= 0x80;
        assert_eq!(Manifest::decode(&bad), Err(error));
    }
    for (lo,hi,error) in [(16,32,Error::Namespace),(64,72,Error::Limit),(72,76,Error::Epoch)] {
        let mut bad = b; bad[lo..hi].fill(0);
        assert_eq!(Manifest::decode(&bad), Err(error));
    }
    let mut bad = b; bad[64..72].copy_from_slice(&i64::MAX.to_le_bytes());
    assert_eq!(Manifest::decode(&bad), Err(Error::Limit));
}
#[test]
fn arithmetic_and_bounds() {
    assert_eq!(Coord::new(i64::MIN), Err(Error::Coordinate));
    assert_eq!(Coord::new(MAX_CM+1), Err(Error::Coordinate));
    let max = Coord::new(MAX_CM).unwrap();
    assert_eq!(max.checked_add(i64::MAX), Err(Error::Coordinate));
    assert_eq!(max.checked_sub(Coord::new(-MAX_CM).unwrap()), Err(Error::Coordinate));
    assert_eq!(Coord::from_meters(i64::MAX), Err(Error::Coordinate));
    assert_eq!(max.scale_floor(i64::MAX,1), Err(Error::Coordinate));
    assert_eq!(max.scale_floor(1,0), Err(Error::Divisor));
    assert_eq!(max.split(0), Err(Error::Divisor));
    assert_eq!(Coord::new(-1).unwrap().scale_floor(1,2).unwrap().cm(), -1);
    assert_eq!(Coord::new(-1).unwrap().split(REGION_CM), Ok((-1,REGION_CM-1)));
    assert_eq!(Coord::new(-REGION_CM).unwrap().split(REGION_CM), Ok((-1,0)));
    let m=Manifest::new([1;16],[0;32],10,1).unwrap();
    assert!(matches!(m.key(1,Coord::new(11).unwrap(),Coord::new(0).unwrap(),0),Err(Error::Coordinate)));
    assert!(matches!(m.key(0,Coord::new(0).unwrap(),Coord::new(0).unwrap(),0),Err(Error::Stage)));
}
#[test]
fn euclidean_and_scale_properties() {
    for k in -1000i64..=1000 {
        for offset in [-1,0,1,REGION_CM-1] {
            let x = k*REGION_CM+offset;
            let c = Coord::new(x).unwrap();
            for d in [1,3,REGION_CM, i64::MAX] {
                let (q,r)=c.split(d).unwrap();
                assert!((0..d).contains(&r));
                assert_eq!(i128::from(q)*i128::from(d)+i128::from(r),i128::from(x));
            }
            let y = c.scale_floor(3,7).unwrap().cm();
            assert!(i128::from(y)*7 <= i128::from(x)*3);
            assert!(i128::from(y+1)*7 > i128::from(x)*3);
        }
    }
}
#[test]
fn ordering_and_domain_separation() {
    let m=dev_manifest([5;32]);
    let calc=|(x,z,s,o,c)| {
        let key=m.key(s,Coord::new(x).unwrap(),Coord::new(z).unwrap(),o).unwrap();
        (key.sample(c),key.object_id())
    };
    let expected: Vec<_>=CASES.iter().copied().map(calc).collect();
    for shift in 0..CASES.len() {
        for i in (0..CASES.len()).rev() {
            let index=(i+shift)%CASES.len();
            assert_eq!(calc(CASES[index]),expected[index]);
        }
    }
    let base=calc((0,0,1,0,0));
    for variant in [(0,0,2,0,0),(0,0,1,1,0),(1,0,1,0,0),(0,1,1,0,0)] {
        let other=calc(variant);
        assert_ne!(base.0,other.0); assert_ne!(base.1,other.1);
    }
    let other=calc((0,0,1,0,1));
    assert_ne!(base.0,other.0); assert_eq!(base.1,other.1);
}
