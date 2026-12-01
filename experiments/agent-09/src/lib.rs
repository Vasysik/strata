//! C1 candidate durable events. A01 supplies validated manifest identity/bounds.
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs::{self, File},
    io::{Read, Write},
    path::Path,
};
use strata_core::{commitment, domain_hash as hash};
pub use strata_core::{Hash, Manifest, WorldId};
use strata_math::{Grid, Vec3};
use strata_world::grid_id;
pub use strata_world::RegionKey;

pub type Region = [i64; 2];
pub const ZERO: Hash = [0; 32];
pub const MAX_PAYLOAD: usize = 1024;
pub const MAX_DEPS: usize = 8;
pub const MAX_FRAME: usize = 1512;
pub const MAX_EVENTS: usize = 4096;
pub const MAX_AUTHOR: usize = 256;
pub const MAX_BATCH: usize = 64;
pub const MAX_SNAPSHOT: usize = 128 + MAX_EVENTS * (32 + 2 + MAX_FRAME);
const MAGIC: &[u8; 4] = b"STSE";
const SNAP: &[u8; 4] = b"STS1";
const VERSION: u16 = 1;

#[derive(Debug)]
pub enum Error {
    Format,
    Scope,
    Signature,
    Limit,
    Integrity,
    Io(std::io::Error),
}

impl From<std::io::Error> for Error {
    fn from(e: std::io::Error) -> Self {
        Self::Io(e)
    }
}

pub type Result<T> = std::result::Result<T, Error>;

fn preimage(bytes: &[u8]) -> Vec<u8> {
    let mut p = b"STRATA/event-sign/C1\0".to_vec();
    p.extend(bytes);
    p
}


const PROOF_DOMAIN: &[u8] = b"STRATA/session-proof/C1\0";

/// Crypto-only adapter for A08's already constructed exact C1 proof preimage.
/// A08 owns the channel, challenge, peer tuples, expiry and replay checks.
fn proof_author(manifest: &Manifest, proof: &[u8]) -> Result<Hash> {
    let n = PROOF_DOMAIN.len();
    if proof.len() != n + 164
        || !proof.starts_with(PROOF_DOMAIN)
        || proof[n..n + 32] != manifest.world_id().bytes()
        || proof[n + 32..n + 36] != [1, 0, 0, 0]
    {
        return Err(Error::Scope);
    }
    proof[n + 36..n + 68].try_into().map_err(|_| Error::Format)
}

pub fn sign_session_proof(
    manifest: &Manifest,
    key: &SigningKey,
    proof: &[u8],
) -> Result<[u8; 64]> {
    if proof_author(manifest, proof)? != key.verifying_key().to_bytes() {
        return Err(Error::Signature);
    }
    Ok(key.sign(proof).to_bytes())
}

pub fn verify_session_proof(
    manifest: &Manifest,
    author: Hash,
    proof: &[u8],
    signature: [u8; 64],
) -> Result<()> {
    if proof_author(manifest, proof)? != author {
        return Err(Error::Signature);
    }
    VerifyingKey::from_bytes(&author)
        .map_err(|_| Error::Signature)?
        .verify_strict(proof, &Signature::from_bytes(&signature))
        .map_err(|_| Error::Signature)
}

struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8]> {
        if n > self.0.len() {
            return Err(Error::Format);
        }
        let (a, b) = self.0.split_at(n);
        self.0 = b;
        Ok(a)
    }

    fn arr<const N: usize>(&mut self) -> Result<[u8; N]> {
        self.take(N)?.try_into().map_err(|_| Error::Format)
    }

    fn byte(&mut self) -> Result<u8> {
        Ok(self.arr::<1>()?[0])
    }

    fn u16(&mut self) -> Result<u16> {
        Ok(u16::from_le_bytes(self.arr()?))
    }

    fn u32(&mut self) -> Result<u32> {
        Ok(u32::from_le_bytes(self.arr()?))
    }

    fn u64(&mut self) -> Result<u64> {
        Ok(u64::from_le_bytes(self.arr()?))
    }

    fn i64(&mut self) -> Result<i64> {
        Ok(i64::from_le_bytes(self.arr()?))
    }
}

fn region_valid(manifest: &Manifest, region: Region) -> bool {
    grid_id(Grid::Region, manifest, region[0], region[1]).is_ok()
}

fn position_valid(manifest: &Manifest, p: [i64; 3], region: Region) -> bool {
    let pos = Vec3 {
        x: p[0],
        y: p[1],
        z: p[2],
    };
    pos.validate(manifest).is_ok()
        && [
            p[0].div_euclid(Grid::Region.size()),
            p[2].div_euclid(Grid::Region.size()),
        ] == region
}

pub fn decode_manifest(bytes: &[u8]) -> Result<Manifest> {
    Manifest::decode(bytes).map_err(|_| Error::Scope)
}

pub fn verified_manifest(bytes: &[u8], generator: &[u8], parameters: &[u8]) -> Result<Manifest> {
    let manifest = decode_manifest(bytes)?;
    manifest
        .verify_generator(generator)
        .map_err(|_| Error::Integrity)?;
    manifest
        .verify_parameters(parameters)
        .map_err(|_| Error::Integrity)?;
    Ok(manifest)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Kind {
    Note = 1,
    Marker = 2,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Op {
    Create = 1,
    Replace = 2,
    Delete = 3,
}

#[derive(Clone, Debug)]
pub struct Draft {
    pub world: Hash,
    pub region: Region,
    pub counter: u64,
    pub prev: Hash,
    pub kind: Kind,
    pub op: Op,
    pub object: Hash,
    pub deps: Vec<Hash>,
    pub payload: Vec<u8>,
}

#[derive(Clone, Debug)]
pub struct SignedEvent {
    draft: Draft,
    author: Hash,
    id: Hash,
    frame: Vec<u8>,
}

pub fn trace_id(world: Hash, region: Region, author: Hash, kind: Kind, counter: u64) -> Hash {
    let mut b = Vec::new();
    b.extend(world);
    for v in region {
        b.extend(v.to_le_bytes());
    }
    b.extend(author);
    b.push(kind as u8);
    b.extend(counter.to_le_bytes());
    hash(b"STRATA/trace/C1", &b)
}

fn parse_text(bytes: &[u8]) -> Result<&str> {
    let mut r = Reader(bytes);
    let len = usize::from(r.u16()?);
    let s = std::str::from_utf8(r.take(len)?).map_err(|_| Error::Format)?;
    if len == 0 || !r.0.is_empty() || s.chars().any(char::is_control) {
        return Err(Error::Format);
    }
    Ok(s)
}

pub fn text_payload(s: &str) -> Result<Vec<u8>> {
    if s.len() > MAX_PAYLOAD - 2 || s.is_empty() || s.chars().any(char::is_control) {
        return Err(Error::Format);
    }
    let mut b = (s.len() as u16).to_le_bytes().to_vec();
    b.extend(s.as_bytes());
    Ok(b)
}

pub fn create_payload(position: [i64; 3], text: &str) -> Result<Vec<u8>> {
    if text.len() > MAX_PAYLOAD - 26 {
        return Err(Error::Limit);
    }
    let mut b = Vec::new();
    for v in position {
        b.extend(v.to_le_bytes());
    }
    b.extend(text_payload(text)?);
    Ok(b)
}

fn validate(d: &Draft, author: Hash, manifest: &Manifest) -> Result<()> {
    if d.world != manifest.world_id().bytes() || !region_valid(manifest, d.region) {
        return Err(Error::Scope);
    }
    if d.counter == 0 || d.counter > 1_000_000_000 || (d.counter == 1) != (d.prev == ZERO) {
        return Err(Error::Format);
    }
    if d.deps.len() > MAX_DEPS || d.payload.len() > MAX_PAYLOAD {
        return Err(Error::Limit);
    }
    if d.deps.windows(2).any(|p| p[0] >= p[1]) || d.deps.contains(&ZERO) {
        return Err(Error::Format);
    }
    match d.op {
        Op::Create => {
            if !d.deps.is_empty()
                || d.object != trace_id(d.world, d.region, author, d.kind, d.counter)
            {
                return Err(Error::Format);
            }
            let mut r = Reader(&d.payload);
            let p = [r.i64()?, r.i64()?, r.i64()?];
            if !position_valid(manifest, p, d.region) {
                return Err(Error::Scope);
            }
            parse_text(r.0)?;
        }
        Op::Replace => {
            if d.deps.is_empty() {
                return Err(Error::Format);
            }
            parse_text(&d.payload)?;
        }
        Op::Delete => {
            if d.deps.is_empty() || !d.payload.is_empty() {
                return Err(Error::Format);
            }
        }
    }
    Ok(())
}

fn body(d: &Draft, author: Hash, manifest: &Manifest) -> Result<Vec<u8>> {
    validate(d, author, manifest)?;
    let mut b = Vec::new();
    b.extend(MAGIC);
    b.extend(VERSION.to_le_bytes());
    b.extend(0u16.to_le_bytes());
    b.extend(d.world);
    for v in d.region {
        b.extend(v.to_le_bytes());
    }
    b.extend(author);
    b.extend(d.counter.to_le_bytes());
    b.extend(d.prev);
    b.extend(d.object);
    b.push(d.kind as u8);
    b.push(d.op as u8);
    b.extend((d.deps.len() as u16).to_le_bytes());
    for h in &d.deps {
        b.extend(h);
    }
    b.extend((d.payload.len() as u32).to_le_bytes());
    b.extend(&d.payload);
    Ok(b)
}

impl SignedEvent {
    pub fn sign(d: Draft, key: &SigningKey, manifest: &Manifest) -> Result<Self> {
        let mut b = body(&d, key.verifying_key().to_bytes(), manifest)?;
        let sig = key.sign(&preimage(&b));
        b.extend(sig.to_bytes());
        Self::decode(&b, manifest)
    }

    pub fn decode(frame: &[u8], manifest: &Manifest) -> Result<Self> {
        if frame.len() > MAX_FRAME {
            return Err(Error::Limit);
        }
        let mut r = Reader(frame);
        if r.take(4)? != MAGIC || r.u16()? != VERSION || r.u16()? != 0 {
            return Err(Error::Format);
        }
        let world = r.arr()?;
        let region = [r.i64()?, r.i64()?];
        let author: Hash = r.arr()?;
        let counter = r.u64()?;
        let prev = r.arr()?;
        let object = r.arr()?;
        let kind = match r.byte()? {
            1 => Kind::Note,
            2 => Kind::Marker,
            _ => return Err(Error::Format),
        };
        let op = match r.byte()? {
            1 => Op::Create,
            2 => Op::Replace,
            3 => Op::Delete,
            _ => return Err(Error::Format),
        };
        let n = usize::from(r.u16()?);
        if n > MAX_DEPS {
            return Err(Error::Limit);
        }
        let mut deps = Vec::with_capacity(n);
        for _ in 0..n {
            deps.push(r.arr()?);
        }
        let n = r.u32()? as usize;
        if n > MAX_PAYLOAD {
            return Err(Error::Limit);
        }
        let payload = r.take(n)?.to_vec();
        let sig = Signature::from_bytes(&r.arr()?);
        if !r.0.is_empty() {
            return Err(Error::Format);
        }
        let draft = Draft {
            world,
            region,
            counter,
            prev,
            kind,
            op,
            object,
            deps,
            payload,
        };
        validate(&draft, author, manifest)?;
        let unsigned = &frame[..frame.len() - 64];
        let key = VerifyingKey::from_bytes(&author).map_err(|_| Error::Signature)?;
        key.verify_strict(&preimage(unsigned), &sig)
            .map_err(|_| Error::Signature)?;
        Ok(Self {
            draft,
            author,
            id: hash(b"STRATA/event-id/C1", unsigned),
            frame: frame.to_vec(),
        })
    }

    pub fn id(&self) -> Hash {
        self.id
    }

    pub fn bytes(&self) -> &[u8] {
        &self.frame
    }

    pub fn author(&self) -> Hash {
        self.author
    }
}

pub type ObjectKey = (Hash, Kind, Hash);

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Trace {
    pub position: [i64; 3],
    pub creator: Hash,
    pub latest: Hash,
    pub text: Option<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    Pending,
    Applied,
    Invalid,
    Quarantined,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Insert {
    Added,
    Duplicate,
}

#[derive(Clone, Debug)]
pub struct Replica {
    world: Hash,
    region: Region,
    manifest: Manifest,
    events: BTreeMap<Hash, SignedEvent>,
    authors: BTreeMap<Hash, usize>,
}

#[derive(Debug, PartialEq, Eq)]
pub struct View {
    pub objects: BTreeMap<ObjectKey, Trace>,
    pub status: BTreeMap<Hash, Status>,
}

/// Storage-side E1 interface. A08 owns the negotiated STRF codec and sessions.
/// None of these Rust types is a wire format.
pub const MAX_E1_REQUEST: usize = 32;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct InventoryEntry {
    pub id: Hash,
    pub digest: Hash,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct InventoryPage {
    pub snapshot: Hash,
    pub restart: bool,
    pub more: bool,
    pub entries: Vec<InventoryEntry>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Evidence {
    /// Exact variant present after the successful storage transaction.
    Persisted(Status),
    ChangedVariant,
    Rejected,
    Quota,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct BatchOutcome {
    pub entry: InventoryEntry,
    pub evidence: Evidence,
}

impl Replica {
    pub fn from_manifest(manifest: &Manifest, region: RegionKey) -> Result<Self> {
        Self::new(
            manifest.world_id().bytes(),
            [region.rx, region.rz],
            manifest,
        )
    }

    pub fn new(world: Hash, region: Region, manifest: &Manifest) -> Result<Self> {
        if world != manifest.world_id().bytes() || !region_valid(manifest, region) {
            return Err(Error::Scope);
        }
        Ok(Self {
            world,
            region,
            manifest: manifest.clone(),
            events: BTreeMap::new(),
            authors: BTreeMap::new(),
        })
    }

    pub fn ingest(&mut self, bytes: &[u8]) -> Result<Insert> {
        let e = SignedEvent::decode(bytes, &self.manifest)?;
        self.admit(e)
    }

    pub fn ingest_requested(&mut self, id: Hash, bytes: &[u8]) -> Result<Insert> {
        let e = SignedEvent::decode(bytes, &self.manifest)?;
        if id != e.id {
            return Err(Error::Integrity);
        }
        self.admit(e)
    }

    fn admit(&mut self, e: SignedEvent) -> Result<Insert> {
        if e.draft.world != self.world || e.draft.region != self.region {
            return Err(Error::Scope);
        }
        if let Some(existing) = self.events.get(&e.id) {
            // Different valid signatures for one body: canonical byte minimum.
            // No semantic fork: EventId is unsigned. Keep one deterministic frame.
            if e.frame < existing.frame {
                self.events.insert(e.id, e);
                return Ok(Insert::Added);
            }
            return Ok(Insert::Duplicate);
        }
        if self.events.len() >= MAX_EVENTS
            || self.authors.get(&e.author).copied().unwrap_or(0) >= MAX_AUTHOR
        {
            return Err(Error::Limit);
        }
        *self.authors.entry(e.author).or_default() += 1;
        self.events.insert(e.id, e);
        Ok(Insert::Added)
    }

    /// Rebuild from immutable evidence; forks roll back already-visible suffixes.
    pub fn view(&self) -> View {
        let mut counters = BTreeSet::new();
        let mut forks: BTreeMap<Hash, u64> = BTreeMap::new();
        for e in self.events.values() {
            if !counters.insert((e.author, e.draft.counter)) {
                let n = forks.entry(e.author).or_insert(e.draft.counter);
                *n = (*n).min(e.draft.counter);
            }
        }
        let mut ordered: Vec<_> = self.events.values().collect();
        ordered.sort_by_key(|e| (e.draft.counter, e.id));
        let mut view = View {
            objects: BTreeMap::new(),
            status: BTreeMap::new(),
        };
        for e in ordered {
            let status = self.apply(e, &mut view, &forks);
            view.status.insert(e.id, status);
        }
        view
    }

    fn apply(&self, e: &SignedEvent, view: &mut View, forks: &BTreeMap<Hash, u64>) -> Status {
        let d = &e.draft;
        if forks.get(&e.author).is_some_and(|n| d.counter >= *n) {
            return Status::Quarantined;
        }
        // Check all known references before classifying a missing reference.
        let mut missing = false;
        let mut invalid = false;
        let mut quarantined = false;
        let refs = d
            .deps
            .iter()
            .map(|h| (h, false))
            .chain((d.counter > 1).then_some((&d.prev, true)));
        for (h, previous) in refs {
            let Some(p) = self.events.get(h) else {
                missing = true;
                continue;
            };
            if p.author != e.author
                || p.draft.counter >= d.counter
                || (previous && p.draft.counter + 1 != d.counter)
                || (!previous && (p.draft.object != d.object || p.draft.kind != d.kind))
            {
                invalid = true;
            }
            match view.status.get(h) {
                Some(Status::Quarantined) => quarantined = true,
                Some(Status::Invalid) => invalid = true,
                Some(Status::Applied) => {}
                _ => missing = true,
            }
        }
        if quarantined {
            return Status::Quarantined;
        }
        if invalid {
            return Status::Invalid;
        }
        if missing {
            return Status::Pending;
        }
        let k = (e.author, d.kind, d.object);
        match d.op {
            Op::Create => {
                let mut r = Reader(&d.payload);
                let Ok(position) =
                    (|| -> Result<[i64; 3]> { Ok([r.i64()?, r.i64()?, r.i64()?]) })()
                else {
                    return Status::Invalid;
                };
                let Ok(text) = parse_text(r.0) else {
                    return Status::Invalid;
                };
                if view.objects.contains_key(&k) {
                    return Status::Invalid;
                }
                view.objects.insert(
                    k,
                    Trace {
                        position,
                        creator: e.id,
                        latest: e.id,
                        text: Some(text.to_owned()),
                    },
                );
            }
            Op::Replace | Op::Delete => {
                let Some(trace) = view.objects.get_mut(&k) else {
                    return Status::Invalid;
                };
                if trace.text.is_none()
                    || !d.deps.contains(&trace.creator)
                    || !d.deps.contains(&trace.latest)
                {
                    return Status::Invalid;
                }
                trace.text = match d.op {
                    Op::Replace => match parse_text(&d.payload) {
                        Ok(s) => Some(s.to_owned()),
                        Err(_) => return Status::Invalid,
                    },
                    Op::Delete => None,
                    Op::Create => return Status::Invalid,
                };
                trace.latest = e.id;
            }
        }
        Status::Applied
    }

    pub fn summary(&self, after: Option<Hash>) -> Vec<Hash> {
        use std::ops::Bound::{Excluded, Unbounded};
        match after {
            None => self.events.keys().take(MAX_BATCH).copied().collect(),
            Some(h) => self
                .events
                .range((Excluded(h), Unbounded))
                .take(MAX_BATCH)
                .map(|(h, _)| *h)
                .collect(),
        }
    }

    pub fn missing(&self, offered: &[Hash]) -> Result<Vec<Hash>> {
        check_page(offered)?;
        Ok(offered
            .iter()
            .filter(|h| !self.events.contains_key(*h))
            .copied()
            .collect())
    }

    pub fn frames(&self, requested: &[Hash]) -> Result<Vec<Vec<u8>>> {
        check_page(requested)?;
        Ok(requested
            .iter()
            .filter_map(|h| self.events.get(h).map(|e| e.frame.clone()))
            .collect())
    }

    /// Compare complete signed frames as well as unsigned IDs; same body can
    /// have different valid signatures, so ID-only exchange is insufficient.
    pub fn sync_from(&mut self, source: &Self) -> Result<()> {
        if (self.world, self.region, &self.manifest)
            != (source.world, source.region, &source.manifest)
        {
            return Err(Error::Scope);
        }
        let mut cursor = None;
        loop {
            let page = source.summary(cursor);
            if page.is_empty() {
                return Ok(());
            }
            for (id, frame) in page.iter().zip(source.frames(&page)?) {
                self.ingest_requested(*id, &frame)?;
            }
            cursor = page.last().copied();
        }
    }

    /// Page from the current snapshot; changes force a full restart.
    pub fn inventory(&self, after: Option<Hash>, expected: Option<Hash>) -> Result<InventoryPage> {
        if after.is_some() && expected.is_none() {
            return Err(Error::Format);
        }
        let snapshot = self.content_hash();
        if expected.is_some_and(|h| h != snapshot) {
            return Ok(InventoryPage {
                snapshot,
                restart: true,
                more: false,
                entries: Vec::new(),
            });
        }
        let ids = self.summary(after);
        let entries = ids
            .iter()
            .map(|id| InventoryEntry {
                id: *id,
                digest: commitment(self.events[id].bytes()),
            })
            .collect();
        let more = ids.last().is_some_and(|id| {
            use std::ops::Bound::{Excluded, Unbounded};
            self.events
                .range((Excluded(*id), Unbounded))
                .next()
                .is_some()
        });
        Ok(InventoryPage {
            snapshot,
            restart: false,
            more,
            entries,
        })
    }

    /// Request absent bodies OR a different signed representative. A hash
    /// comparison is not an ordering comparison of the actual signature.
    pub fn wants(&self, entries: &[InventoryEntry]) -> Result<Vec<InventoryEntry>> {
        if entries.len() > MAX_BATCH || entries.windows(2).any(|p| p[0].id >= p[1].id) {
            return Err(Error::Format);
        }
        Ok(entries
            .iter()
            .filter(|entry| {
                self.events
                    .get(&entry.id)
                    .is_none_or(|e| commitment(e.bytes()) != entry.digest)
            })
            .copied()
            .collect())
    }

    /// Exact requested variant only; a changed representative needs a fresh
    /// inventory and never masquerades as the requested frame.
    pub fn exact_frame(&self, entry: InventoryEntry) -> Option<Vec<u8>> {
        self.events
            .get(&entry.id)
            .filter(|e| commitment(e.bytes()) == entry.digest)
            .map(|e| e.frame.clone())
    }

    /// Stage a bounded batch, persist once, then return exact-byte evidence.
    /// No receipt may be generated on an I/O failure: reload before retry.
    /// A08 authenticates the peer and signs the session-bound receipt.
    pub fn durable_batch(
        &mut self,
        path: &Path,
        entries: &[(InventoryEntry, Vec<u8>)],
    ) -> Result<Vec<BatchOutcome>> {
        if entries.is_empty()
            || entries.len() > MAX_E1_REQUEST
            || entries.windows(2).any(|p| p[0].0.id >= p[1].0.id)
        {
            return Err(Error::Format);
        }
        let mut candidate = self.clone();
        let mut results = Vec::with_capacity(entries.len());
        for (entry, frame) in entries {
            let evidence = if frame.len() > MAX_FRAME || commitment(frame) != entry.digest {
                Evidence::Rejected
            } else {
                match candidate.ingest_requested(entry.id, frame) {
                    Ok(_) => Evidence::ChangedVariant,
                    Err(Error::Limit) => Evidence::Quota,
                    Err(_) => Evidence::Rejected,
                }
            };
            results.push(BatchOutcome {
                entry: *entry,
                evidence,
            });
        }
        candidate.persist(path)?;
        let view = candidate.view();
        for outcome in &mut results {
            if outcome.evidence == Evidence::ChangedVariant
                && candidate.exact_frame(outcome.entry).is_some()
            {
                if let Some(status) = view.status.get(&outcome.entry.id) {
                    outcome.evidence = Evidence::Persisted(*status);
                }
            }
        }
        *self = candidate;
        Ok(results)
    }

    pub fn snapshot(&self) -> Vec<u8> {
        let mut b = Vec::new();
        b.extend(SNAP);
        b.extend(VERSION.to_le_bytes());
        b.extend(self.world);
        for v in self.region {
            b.extend(v.to_le_bytes());
        }
        b.extend((self.events.len() as u32).to_le_bytes());
        for (id, e) in &self.events {
            b.extend(id);
            b.extend((e.frame.len() as u16).to_le_bytes());
            b.extend(&e.frame);
        }
        let h = hash(b"STRATA/snapshot/C1", &b);
        b.extend(h);
        b
    }

    pub fn restore(bytes: &[u8], world: Hash, region: Region, manifest: &Manifest) -> Result<Self> {
        if bytes.len() > MAX_SNAPSHOT {
            return Err(Error::Limit);
        }
        if bytes.len() < 32 {
            return Err(Error::Format);
        }
        let (b, h) = bytes.split_at(bytes.len() - 32);
        if hash(b"STRATA/snapshot/C1", b).as_slice() != h {
            return Err(Error::Integrity);
        }
        let mut r = Reader(b);
        if r.take(4)? != SNAP || r.u16()? != VERSION {
            return Err(Error::Format);
        }
        if r.arr::<32>()? != world || [r.i64()?, r.i64()?] != region {
            return Err(Error::Scope);
        }
        let count = r.u32()? as usize;
        if count > MAX_EVENTS {
            return Err(Error::Limit);
        }
        let mut out = Self::new(world, region, manifest)?;
        let mut prev = None;
        for _ in 0..count {
            let id: Hash = r.arr()?;
            if prev.is_some_and(|p| p >= id) {
                return Err(Error::Format);
            }
            prev = Some(id);
            let n = usize::from(r.u16()?);
            if n > MAX_FRAME {
                return Err(Error::Limit);
            }
            if out.ingest_requested(id, r.take(n)?)? != Insert::Added {
                return Err(Error::Format);
            }
        }
        if !r.0.is_empty() {
            return Err(Error::Format);
        }
        Ok(out)
    }

    pub fn content_hash(&self) -> Hash {
        hash(b"STRATA/snapshot-id/C1", &self.snapshot())
    }

    pub fn persist(&self, path: &Path) -> Result<()> {
        atomic_write(path, &self.snapshot())
    }

    pub fn load(path: &Path, world: Hash, region: Region, manifest: &Manifest) -> Result<Self> {
        let mut b = Vec::new();
        File::open(path)?
            .take((MAX_SNAPSHOT + 1) as u64)
            .read_to_end(&mut b)?;
        Self::restore(&b, world, region, manifest)
    }

    /// Persist evidence before ACK. Applied vs pending/quarantine comes from view().
    /// On any I/O failure reload before retry.
    pub fn durable_ingest(&mut self, path: &Path, bytes: &[u8]) -> Result<Insert> {
        let mut candidate = self.clone();
        let result = candidate.ingest(bytes)?;
        candidate.persist(path)?;
        *self = candidate;
        Ok(result)
    }
}

fn check_page(ids: &[Hash]) -> Result<()> {
    if ids.len() > MAX_BATCH {
        return Err(Error::Limit);
    }
    if ids.windows(2).any(|p| p[0] >= p[1]) {
        return Err(Error::Format);
    }
    Ok(())
}

fn atomic_write(path: &Path, bytes: &[u8]) -> Result<()> {
    let parent = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    let name = path.file_name().ok_or(Error::Format)?;
    let mut temp = name.to_os_string();
    temp.push(".a09-tmp");
    let temp = parent.join(temp);
    let mut f = File::create(&temp)?;
    f.write_all(bytes)?;
    f.sync_all()?;
    drop(f);
    fs::rename(&temp, path)?;
    File::open(parent)?.sync_all()?;
    Ok(())
}

/// Native reference outbox: bounded signed evidence, never stores secret keys.
/// Keep frames after send until a trusted durable receipt, then explicitly remove.
/// Browser adapter must transactionally persist signing counter/prev separately.
pub struct Outbox {
    queue: Replica,
}

impl Outbox {
    pub fn from_manifest(manifest: &Manifest, region: RegionKey) -> Result<Self> {
        Self::new(
            manifest.world_id().bytes(),
            [region.rx, region.rz],
            manifest,
        )
    }

    pub fn new(world: Hash, region: Region, manifest: &Manifest) -> Result<Self> {
        Ok(Self {
            queue: Replica::new(world, region, manifest)?,
        })
    }

    pub fn load(path: &Path, world: Hash, region: Region, manifest: &Manifest) -> Result<Self> {
        Ok(Self {
            queue: Replica::load(path, world, region, manifest)?,
        })
    }

    pub fn enqueue(&mut self, path: &Path, frame: &[u8]) -> Result<Insert> {
        self.queue.durable_ingest(path, frame)
    }

    pub fn batch(&self) -> Vec<Vec<u8>> {
        self.queue
            .events
            .values()
            .take(MAX_BATCH)
            .map(|e| e.frame.clone())
            .collect()
    }

    /// Caller must authenticate the operator and verify durable evidence receipt.
    /// No implicit trust in receipt bytes or transport delivery.
    pub fn acknowledge_durable(&mut self, path: &Path, id: Hash) -> Result<bool> {
        let mut candidate = self.queue.clone();
        let Some(e) = candidate.events.remove(&id) else {
            return Ok(false);
        };
        if let Some(n) = candidate.authors.get_mut(&e.author) {
            *n -= 1;
            if *n == 0 {
                candidate.authors.remove(&e.author);
            }
        }
        candidate.persist(path)?;
        self.queue = candidate;
        Ok(true)
    }
}

#[cfg(target_arch = "wasm32")]
mod browser;
