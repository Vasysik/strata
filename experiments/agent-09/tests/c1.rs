use ed25519_dalek::SigningKey;
use strata_a09_signed_log::*;

const R: Region = [-1, 2];

fn manifest() -> Manifest {
    strata_world::fixture::dev_manifest(std::array::from_fn(|i| i as u8))
}

fn hex(s: &str) -> Vec<u8> {
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}

fn world() -> Hash {
    hex("921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e")
        .try_into()
        .unwrap()
}

fn key(n: u8) -> SigningKey {
    SigningKey::from_bytes(&[n; 32])
}

fn replica() -> Replica {
    Replica::from_manifest(&manifest(), RegionKey { rx: -1, rz: 2 }).unwrap()
}

fn create(k: &SigningKey, counter: u64, prev: Hash, kind: Kind, text: &str) -> SignedEvent {
    SignedEvent::sign(
        Draft {
            world: world(),
            region: R,
            counter,
            prev,
            kind,
            op: Op::Create,
            object: trace_id(world(), R, k.verifying_key().to_bytes(), kind, counter),
            deps: vec![],
            payload: create_payload([-1, 20, 800_000], text).unwrap(),
        },
        k,
        &manifest(),
    )
    .unwrap()
}

fn mutate(
    k: &SigningKey,
    counter: u64,
    prev: Hash,
    creator: Hash,
    latest: Hash,
    text: Option<&str>,
) -> SignedEvent {
    let mut deps = vec![creator, latest];
    deps.sort_unstable();
    deps.dedup();
    SignedEvent::sign(
        Draft {
            world: world(),
            region: R,
            counter,
            prev,
            kind: Kind::Note,
            op: if text.is_some() {
                Op::Replace
            } else {
                Op::Delete
            },
            object: trace_id(world(), R, k.verifying_key().to_bytes(), Kind::Note, 1),
            deps,
            payload: text.map_or_else(Vec::new, |s| text_payload(s).unwrap()),
        },
        k,
        &manifest(),
    )
    .unwrap()
}

#[test]
fn golden_signed_vector() {
    // Independent Python cryptography Ed25519 + hashlib oracle.
    let a = create(&key(1), 1, ZERO, Kind::Note, "note");
    assert_eq!(
        a.id().to_vec(),
        hex("5dadcfc6337fbdc04c0a3a9fd67e7e9dcfdbff7bf8ca79fbf953f86c45a6158f")
    );
    let frame = hex(concat!(
        "5354534501000000921b08694aaaacf31288944d6e87a3c14b167a9d0f361b0c8d65958c3e0b511e",
        "ffffffffffffffff02000000000000008a88e3dd7409f195fd52db2d3cba5d72ca6709bf1d94121bf3748801b40f6f5c",
        "01000000000000000000000000000000000000000000000000000000000000000000000000000000",
        "d4b62eb86063c343b988b8877aaab2b06ac0086d6acc51523902cbacf651b2fe010100001e000000",
        "ffffffffffffffff140000000000000000350c000000000004006e6f7465",
        "3fba23e34c1a3c87f34a9cdb7978d8adb0c78ced75871070c39b0f6c66a3c14764118321d85392a56f87b8cd4a67e65fc662408f6825214ba673b11a2537f900"
    ));
    assert_eq!(a.bytes(), frame.as_slice());
    assert_eq!(
        SignedEvent::decode(&frame, &manifest()).unwrap().id(),
        a.id()
    );
}

#[test]
fn causal_reorder_and_replay() {
    let k = key(1);
    let a = create(&k, 1, ZERO, Kind::Note, "old");
    let b = mutate(&k, 2, a.id(), a.id(), a.id(), Some("new"));
    let c = mutate(&k, 3, b.id(), a.id(), b.id(), None);
    let d = mutate(&k, 4, c.id(), a.id(), c.id(), Some("resurrect"));
    let mut r = replica();
    r.ingest(b.bytes()).unwrap();
    assert_eq!(r.view().status[&b.id()], Status::Pending);
    r.ingest(a.bytes()).unwrap();
    assert_eq!(r.ingest(a.bytes()).unwrap(), Insert::Duplicate);
    assert_eq!(
        r.view().objects.values().next().unwrap().text.as_deref(),
        Some("new")
    );
    r.ingest(c.bytes()).unwrap();
    r.ingest(d.bytes()).unwrap();
    assert_eq!(r.view().status[&d.id()], Status::Invalid);
    assert!(r.view().objects.values().next().unwrap().text.is_none());
}

#[test]
fn permutations_and_partition() {
    let k = key(1);
    let a = create(&k, 1, ZERO, Kind::Note, "one");
    let b = mutate(&k, 2, a.id(), a.id(), a.id(), Some("two"));
    let c = mutate(&k, 2, a.id(), a.id(), a.id(), Some("fork"));
    let d = mutate(&k, 3, b.id(), a.id(), b.id(), None);
    let e = create(&key(2), 1, ZERO, Kind::Marker, "independent");
    let f = create(&k, 4, d.id(), Kind::Marker, "quarantined suffix");
    let mut x = replica();
    let mut y = replica();
    let mut z = replica();
    for v in [&a, &b, &d] {
        x.ingest(v.bytes()).unwrap();
    }
    assert!(x.view().objects.values().next().unwrap().text.is_none());
    y.ingest(c.bytes()).unwrap();
    z.ingest(e.bytes()).unwrap();
    z.ingest(f.bytes()).unwrap();
    x.sync_from(&y).unwrap();
    assert_eq!(
        x.view().objects.values().next().unwrap().text.as_deref(),
        Some("one")
    );
    z.sync_from(&x).unwrap();
    y.sync_from(&z).unwrap();
    x.sync_from(&z).unwrap();
    assert_eq!(x.content_hash(), y.content_hash());
    assert_eq!(x.content_hash(), z.content_hash());
    assert_eq!(x.view(), y.view());
    for v in [&b, &c, &d, &f] {
        assert_eq!(x.view().status[&v.id()], Status::Quarantined);
    }
    assert_eq!(x.view().objects.len(), 2);

    fn permute(events: &[SignedEvent], order: &mut [usize], i: usize, target: &Replica) {
        if i == order.len() {
            let mut r = replica();
            for &j in order.iter() {
                r.ingest(events[j].bytes()).unwrap();
            }
            assert_eq!(r.content_hash(), target.content_hash());
            assert_eq!(r.view(), target.view());
            return;
        }
        for j in i..order.len() {
            order.swap(i, j);
            permute(events, order, i + 1, target);
            order.swap(i, j);
        }
    }

    permute(&[a, b, c, d, e, f], &mut [0, 1, 2, 3, 4, 5], 0, &x);
    println!("three replicas, 720 delivery permutations, identical evidence and view");
}

#[test]
fn corrupt_frames_and_wrong_scope() {
    let a = create(&key(1), 1, ZERO, Kind::Note, "note");
    for n in 0..a.bytes().len() {
        assert!(SignedEvent::decode(&a.bytes()[..n], &manifest()).is_err());
    }
    let mut bytes = a.bytes().to_vec();
    *bytes.last_mut().unwrap() ^= 1;
    assert!(matches!(
        SignedEvent::decode(&bytes, &manifest()),
        Err(Error::Signature)
    ));
    let mut spoof = a.bytes().to_vec();
    // Replace event author on a valid replacement (create ID would fail first).
    let b = mutate(&key(1), 2, a.id(), a.id(), a.id(), Some("edit"));
    spoof.clear();
    spoof.extend(b.bytes());
    spoof[56..88].copy_from_slice(&key(2).verifying_key().to_bytes());
    assert!(matches!(
        SignedEvent::decode(&spoof, &manifest()),
        Err(Error::Signature)
    ));
    let other = strata_world::fixture::dev_manifest([0; 32]);
    let mut r = Replica::new(other.world_id().bytes(), R, &other).unwrap();
    assert!(matches!(r.ingest(a.bytes()), Err(Error::Scope)));
    assert!(matches!(
        replica().ingest_requested(ZERO, a.bytes()),
        Err(Error::Integrity)
    ));
    assert!(SignedEvent::decode(&vec![0; MAX_FRAME + 1], &manifest()).is_err());
    assert!(replica().missing(&vec![ZERO; MAX_BATCH + 1]).is_err());
    let mut reserved = a.bytes().to_vec();
    reserved[6] = 1;
    assert!(SignedEvent::decode(&reserved, &manifest()).is_err());
}

#[test]
fn restart_and_corruption() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("log");
    let mut r = replica();
    let k = key(1);
    let a = create(&k, 1, ZERO, Kind::Note, "first");
    let b = mutate(&k, 2, a.id(), a.id(), a.id(), Some("second"));
    let c = mutate(&k, 2, a.id(), a.id(), a.id(), Some("fork"));
    for e in [&a, &b, &c] {
        r.durable_ingest(&path, e.bytes()).unwrap();
    }
    std::fs::write(dir.path().join("log.a09-tmp"), b"torn").unwrap();
    let restored = Replica::load(&path, world(), R, &manifest()).unwrap();
    assert_eq!(restored.content_hash(), r.content_hash());
    assert_eq!(restored.view(), r.view());
    assert_eq!(restored.view().status[&b.id()], Status::Quarantined);
    let bytes = r.snapshot();
    for n in 0..bytes.len() {
        assert!(Replica::restore(&bytes[..n], world(), R, &manifest()).is_err());
    }
    let mut damaged = bytes;
    damaged[10] ^= 1;
    assert!(matches!(
        Replica::restore(&damaged, world(), R, &manifest()),
        Err(Error::Integrity)
    ));
    let backup = dir.path().join("backup");
    restored.persist(&backup).unwrap();
    assert_eq!(
        Replica::load(&backup, world(), R, &manifest())
            .unwrap()
            .content_hash(),
        r.content_hash()
    );
}

#[test]
fn quotas_and_pagination() {
    let k = key(1);
    let mut r = replica();
    let mut prev = ZERO;
    let mut first = None;
    for n in 1..=MAX_AUTHOR {
        let e = create(&k, n as u64, prev, Kind::Note, "x");
        prev = e.id();
        r.ingest(e.bytes()).unwrap();
        if first.is_none() {
            first = Some(e);
        }
    }
    assert_eq!(r.ingest(first.unwrap().bytes()).unwrap(), Insert::Duplicate);
    let extra = create(&k, MAX_AUTHOR as u64 + 1, prev, Kind::Note, "x");
    assert!(matches!(r.ingest(extra.bytes()), Err(Error::Limit)));
    let mut q = replica();
    q.sync_from(&r).unwrap();
    assert_eq!(q.content_hash(), r.content_hash());
    assert_eq!(q.view().objects.len(), MAX_AUTHOR);
}

#[test]
fn invalid_dependency_and_position() {
    let k = key(1);
    let a = create(&k, 1, ZERO, Kind::Note, "first");
    let b = create(&key(2), 2, a.id(), Kind::Note, "foreign prev");
    let mut r = replica();
    r.ingest(a.bytes()).unwrap();
    r.ingest(b.bytes()).unwrap();
    assert_eq!(r.view().status[&b.id()], Status::Invalid);
    let mut frame = a.bytes().to_vec();
    // Global position starts at byte 168 for dependency-free create.
    frame[168..176].copy_from_slice(&0i64.to_le_bytes());
    assert!(matches!(
        SignedEvent::decode(&frame, &manifest()),
        Err(Error::Scope)
    ));
}

#[test]
fn offline_queue_restart_and_durable_receipt() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("outbox");
    let log = dir.path().join("replica");
    let a = create(&key(1), 1, ZERO, Kind::Marker, "offline");
    let mut q = Outbox::new(world(), R, &manifest()).unwrap();
    q.enqueue(&path, a.bytes()).unwrap();
    drop(q);
    let mut q = Outbox::load(&path, world(), R, &manifest()).unwrap();
    assert_eq!(q.batch(), vec![a.bytes().to_vec()]);
    let mut r = replica();
    for frame in q.batch() {
        r.durable_ingest(&log, &frame).unwrap();
    }
    assert_eq!(q.batch().len(), 1);
    // A storage commit is not an authenticated network receipt. Retain the
    // signed author history even after a local or remote commit.
    let restored = Outbox::load(&path, world(), R, &manifest()).unwrap();
    assert_eq!(restored.batch(), vec![a.bytes().to_vec()]);
    let entry = restored.inventory(None, None).unwrap().entries[0];
    assert_eq!(restored.exact_frame(entry).unwrap(), a.bytes());
    assert_eq!(
        Replica::load(&log, world(), R, &manifest())
            .unwrap()
            .view()
            .status[&a.id()],
        Status::Applied
    );
}

#[test]
fn shared_manifest_commitments_and_scope() {
    let m = manifest();
    assert_eq!(m.world_id().bytes(), world());
    let bytes = m.encode();
    assert_eq!(
        verified_manifest(&bytes, b"fixture-generator-v1", b"fixture-parameters-v1").unwrap(),
        m
    );
    assert!(verified_manifest(&bytes, b"wrong", b"fixture-parameters-v1").is_err());
    let mut invalid = bytes;
    invalid[144] ^= 1;
    assert!(decode_manifest(&invalid).is_err());
    assert!(Replica::new([1; 32], R, &m).is_err());
    assert!(Replica::from_manifest(
        &m,
        RegionKey {
            rx: i64::MAX,
            rz: 0
        }
    )
    .is_err());
}

#[test]
fn inventory_and_exact_durable_batch() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("replica");
    let mut source = replica();
    let mut target = replica();
    let k = key(1);
    let a = create(&k, 1, ZERO, Kind::Note, "a");
    let b = mutate(&k, 2, a.id(), a.id(), a.id(), Some("b"));
    let c = mutate(&k, 2, a.id(), a.id(), a.id(), Some("fork"));
    source.ingest(b.bytes()).unwrap();
    let first = source.inventory(None, None).unwrap();
    assert_eq!(first.entries.len(), 1);
    let request = target.wants(&first.entries).unwrap()[0];
    let frame = source.exact_frame(request).unwrap();
    let result = target.durable_batch(&path, &[(request, frame)]).unwrap();
    assert_eq!(result[0].evidence, Evidence::Persisted(Status::Pending));
    source.ingest(a.bytes()).unwrap();
    let restart = source
        .inventory(Some(request.id), Some(first.snapshot))
        .unwrap();
    assert!(restart.restart && restart.entries.is_empty() && !restart.more);
    let page = source.inventory(None, None).unwrap();
    let requested = target.wants(&page.entries).unwrap();
    let batch: Vec<_> = requested
        .iter()
        .map(|entry| (*entry, source.exact_frame(*entry).unwrap()))
        .collect();
    target.durable_batch(&path, &batch).unwrap();
    assert_eq!(source.content_hash(), target.content_hash());
    assert_eq!(target.view().status[&b.id()], Status::Applied);
    source.ingest(c.bytes()).unwrap();
    let entry = target
        .wants(&source.inventory(None, None).unwrap().entries)
        .unwrap()[0];
    let frame = source.exact_frame(entry).unwrap();
    let old = target.content_hash();
    let bad_path = dir.path().join("missing").join("store");
    assert!(target
        .durable_batch(&bad_path, &[(entry, frame.clone())])
        .is_err());
    assert_eq!(target.content_hash(), old);
    let result = target.durable_batch(&path, &[(entry, frame)]).unwrap();
    assert_eq!(result[0].evidence, Evidence::Persisted(Status::Quarantined));
    assert_eq!(target.view().status[&b.id()], Status::Quarantined);
    let restored = Replica::load(&path, world(), R, &manifest()).unwrap();
    assert_eq!(source.content_hash(), restored.content_hash());
    assert_eq!(source.view(), restored.view());
    let mut wrong = entry;
    wrong.digest[0] ^= 1;
    let result = target
        .durable_batch(&path, &[(wrong, c.bytes().to_vec())])
        .unwrap();
    assert_eq!(result[0].evidence, Evidence::Rejected);
}

#[test]
fn same_unsigned_id_alternate_valid_signature() {
    // Fixture independently generated using libsodium basepoint multiplication
    // and verified with Python cryptography Ed25519; not production signing code.
    let a = create(&key(1), 1, ZERO, Kind::Note, "note");
    let mut alternate = a.bytes()[..a.bytes().len() - 64].to_vec();
    alternate.extend(hex(concat!(
        "5f98d508dba10e3a2a441052bfe6bd9db00ad2d284149538a0491af8f2398be890",
        "91bf8b68c47bbf4c8ab82620d6ab6ed606c0add661bfaf294e0a3c8e14e10f"
    )));
    let alt = SignedEvent::decode(&alternate, &manifest()).unwrap();
    assert_eq!(alt.id(), a.id());
    assert_ne!(alt.bytes(), a.bytes());
    let mut left = replica();
    let mut right = replica();
    left.ingest(a.bytes()).unwrap();
    right.ingest(alt.bytes()).unwrap();
    let offered = right.inventory(None, None).unwrap().entries;
    assert_eq!(left.wants(&offered).unwrap(), offered);
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("left");
    let outcomes = left
        .durable_batch(&path, &[(offered[0], alternate)])
        .unwrap();
    assert_eq!(outcomes[0].evidence, Evidence::ChangedVariant);
    right.sync_from(&left).unwrap();
    left.sync_from(&right).unwrap();
    assert_eq!(left.content_hash(), right.content_hash());
    assert_eq!(left.view().status[&a.id()], Status::Applied);
    assert_eq!(left.frames(&[a.id()]).unwrap(), vec![a.bytes().to_vec()]);
}

#[test]
fn session_proof_crypto_for_a08() {
    let m = manifest();
    let signer = key(1);
    let author = signer.verifying_key().to_bytes();
    let verifier = key(2).verifying_key().to_bytes();
    let mut proof = b"STRATA/session-proof/C1\0".to_vec();
    proof.extend(m.world_id().bytes());
    proof.extend([1, 0, 0, 0]);
    proof.extend(author);
    proof.extend(verifier);
    proof.extend([3; 16]);
    proof.extend([4; 16]);
    proof.extend([5; 32]);
    assert_eq!(proof.len(), 188);
    let signature = sign_session_proof(&m, &signer, &proof).unwrap();
    verify_session_proof(&m, author, &proof, signature).unwrap();
    assert!(verify_session_proof(&m, verifier, &proof, signature).is_err());
    assert!(sign_session_proof(&m, &key(2), &proof).is_err());
    proof[187] ^= 1;
    assert!(verify_session_proof(&m, author, &proof, signature).is_err());
    proof[187] ^= 1;
    let other = strata_world::fixture::dev_manifest([0; 32]);
    assert!(verify_session_proof(&other, author, &proof, signature).is_err());
    assert!(verify_session_proof(&m, author, &proof[..187], signature).is_err());
}

#[test]
fn three_disk_replicas_equal_evidence_after_partition() {
    let dir = tempfile::tempdir().unwrap();
    let paths = [
        dir.path().join("replica-a"),
        dir.path().join("replica-b"),
        dir.path().join("replica-c"),
    ];
    let k = key(1);
    let a = create(&k, 1, ZERO, Kind::Note, "before");
    let b = mutate(&k, 2, a.id(), a.id(), a.id(), Some("branch one"));
    let c = mutate(&k, 2, a.id(), a.id(), a.id(), Some("branch two"));
    let mut left = replica();
    let mut middle = replica();
    let mut right = replica();

    fn admit(target: &mut Replica, path: &std::path::Path, e: &SignedEvent) -> Evidence {
        let entry = InventoryEntry {
            id: e.id(),
            digest: strata_core::commitment(e.bytes()),
        };
        target
            .durable_batch(path, &[(entry, e.bytes().to_vec())])
            .unwrap()[0]
            .evidence
    }

    assert_eq!(
        admit(&mut left, &paths[0], &a),
        Evidence::Persisted(Status::Applied)
    );
    assert_eq!(
        admit(&mut left, &paths[0], &b),
        Evidence::Persisted(Status::Applied)
    );
    assert_eq!(
        admit(&mut middle, &paths[1], &c),
        Evidence::Persisted(Status::Pending)
    );
    assert_eq!(
        admit(&mut right, &paths[2], &b),
        Evidence::Persisted(Status::Pending)
    );
    assert_eq!(
        admit(&mut left, &paths[0], &c),
        Evidence::Persisted(Status::Quarantined)
    );
    assert_eq!(left.view().status[&b.id()], Status::Quarantined);

    // Independent files, not independent network operators. Exchange the
    // exact inventory-requested frames, then reopen each committed snapshot.
    for (target, path) in [(&mut middle, &paths[1]), (&mut right, &paths[2])] {
        let page = left.inventory(None, None).unwrap();
        let wanted = target.wants(&page.entries).unwrap();
        let batch: Vec<_> = wanted
            .iter()
            .map(|entry| (*entry, left.exact_frame(*entry).unwrap()))
            .collect();
        target.durable_batch(path, &batch).unwrap();
        assert_eq!(
            admit(target, path, &b),
            Evidence::Persisted(Status::Quarantined)
        );
    }
    for path in paths {
        let restored = Replica::load(&path, world(), R, &manifest()).unwrap();
        assert_eq!(left.content_hash(), restored.content_hash());
        assert_eq!(left.view(), restored.view());
        assert_eq!(restored.view().status[&a.id()], Status::Applied);
        assert_eq!(restored.view().status[&b.id()], Status::Quarantined);
        assert_eq!(restored.view().status[&c.id()], Status::Quarantined);
    }
}
