use strata_core::commitment;
use strata_world::fixture_development::sample;
use strata_world::records::development::*;
use strata_world::records::{BuildingPlan, RecordError};

#[test]
fn development_roundtrip_and_isolation() {
    let (context, plan) = sample();
    assert_eq!(
        DevelopmentContext::decode(&context.encode()).unwrap(),
        context
    );
    assert_ne!(context.context_id(), context.source_world());
    assert_eq!(context.manifest().genesis().namespace, NAMESPACE);
    assert!(DevelopmentContext::new(context.manifest(), [1; 32], [2; 32]).is_err());
    assert!(DevelopmentContext::decode(&context.encode()[..231]).is_err());
    assert!(context
        .verify_inputs(b"fixture-city-v1", b"fixture-grammar-v1")
        .is_ok());
    assert!(context
        .verify_inputs(b"wrong-city", b"fixture-grammar-v1")
        .is_err());
    let bytes = plan.encode(&context).unwrap();
    assert_eq!(DevelopmentPlan::decode(&bytes, &context).unwrap(), plan);
    assert_eq!(
        BuildingPlan::decode(&bytes, context.manifest()),
        Err(RecordError::UnsupportedVersion)
    );
    assert_eq!(
        plan.plan.encode(context.manifest()),
        Err(RecordError::UnknownKind)
    );
    let other = DevelopmentContext::new(
        &strata_world::fixture::dev_manifest([0; 32]),
        commitment(b"another-city"),
        context.grammar_digest(),
    )
    .unwrap();
    assert_eq!(
        DevelopmentPlan::decode(&bytes, &other),
        Err(RecordError::WorldMismatch)
    );
    assert!(plan.verify_brief(b"fixture-brief-v1").is_ok());
    assert!(plan.verify_brief(b"tampered").is_err());
    for end in [0, 1, 33, bytes.len() - 1] {
        assert!(DevelopmentPlan::decode(&bytes[..end], &context).is_err());
    }
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert_eq!(
        DevelopmentPlan::decode(&trailing, &context),
        Err(RecordError::BadLength)
    );
    let mut wrong_schema = bytes;
    wrong_schema[0] = 1;
    assert_eq!(
        DevelopmentPlan::decode(&wrong_schema, &context),
        Err(RecordError::UnsupportedVersion)
    );
}

#[test]
fn parameterized_geometry_and_lineage() {
    let (context, original) = sample();
    let hash = original.hash(&context).unwrap();
    let mut p = original.clone();
    for floors in [1, 7, 13, 27, 128, 256] {
        p.plan.floors = floors;
        assert!(p.encode(&context).is_ok());
    }
    p.plan.floors = 257;
    assert_eq!(p.encode(&context), Err(RecordError::OutOfBounds));
    p = original.clone();
    for classification in 0..=6 {
        p.plan.typology = classification;
        assert!(p.encode(&context).is_ok());
    }
    p.plan.typology = 7;
    assert_eq!(p.encode(&context), Err(RecordError::UnknownKind));
    p = original.clone();
    p.state_epoch += 1;
    p.state_event = [18; 32];
    assert_eq!(p.plan.id, original.plan.id);
    assert_ne!(p.hash(&context).unwrap(), hash);
    p = original.clone();
    p.construction_epoch += 1;
    assert_eq!(p.encode(&context), Err(RecordError::InvalidId));
    p = original.clone();
    p.previous.as_mut().unwrap().construction_epoch = p.construction_epoch;
    assert!(p.encode(&context).is_err());
    p = original.clone();
    p.previous.as_mut().unwrap().source_building = p.source_building;
    assert!(p.encode(&context).is_err());
    p = original.clone();
    p.programs.reverse();
    assert_eq!(p.encode(&context), Err(RecordError::NonCanonical));
    p = original.clone();
    p.programs[0].capacity = 0;
    assert_eq!(p.encode(&context), Err(RecordError::OutOfBounds));
    p = original.clone();
    p.plan.portals[0].to = [99; 32];
    assert_eq!(p.encode(&context), Err(RecordError::MissingDependency));
    p = original;
    p.plan.components[0].bounds.max.x = 601;
    assert_eq!(p.encode(&context), Err(RecordError::OutOfBounds));
}

#[test]
fn unknown_codes_and_oversized_vectors() {
    let (context, plan) = sample();
    let mut bytes = plan.encode(&context).unwrap();
    // Two program rows at end (u16 purpose,u32 capacity), preceded by count.
    let end = bytes.len();
    bytes[end - 12..end - 10].copy_from_slice(&99u16.to_le_bytes());
    assert_eq!(
        DevelopmentPlan::decode(&bytes, &context),
        Err(RecordError::UnknownKind)
    );
    let mut bytes = plan.encode(&context).unwrap();
    bytes[end - 16..end - 12].copy_from_slice(&u32::MAX.to_le_bytes());
    assert_eq!(
        DevelopmentPlan::decode(&bytes, &context),
        Err(RecordError::ResourceLimit)
    );
    // Technology precedes section/basement/gross-area/count/program rows.
    let mut bytes = plan.encode(&context).unwrap();
    bytes[end - 30..end - 28].copy_from_slice(&99u16.to_le_bytes());
    assert_eq!(
        DevelopmentPlan::decode(&bytes, &context),
        Err(RecordError::UnknownKind)
    );
}
