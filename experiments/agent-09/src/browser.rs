//! Browser ABI: one synchronous call at a time; JavaScript owns IndexedDB.
use super::*;
use std::cell::RefCell;

const CAP: usize = 2048;

struct Abi {
    input: Box<[u8; CAP]>,
    output: Vec<u8>,
    manifest: Option<Manifest>,
    region: Region,
}

thread_local! {
    static ABI: RefCell<Abi> = RefCell::new(Abi {
        input: Box::new([0; CAP]),
        output: Vec::new(),
        manifest: None,
        region: [0; 2],
    });
}

#[unsafe(no_mangle)]
pub extern "C" fn a09_input_ptr() -> *mut u8 {
    ABI.with(|a| a.borrow_mut().input.as_mut_ptr())
}

#[unsafe(no_mangle)]
pub extern "C" fn a09_input_capacity() -> usize {
    CAP
}

#[unsafe(no_mangle)]
pub extern "C" fn a09_output_ptr() -> *const u8 {
    ABI.with(|a| a.borrow().output.as_ptr())
}

#[unsafe(no_mangle)]
pub extern "C" fn a09_output_len() -> usize {
    ABI.with(|a| a.borrow().output.len())
}

/// Return 0 on success; 1 format/scope, 2 resource, 3 signature/integrity.
/// op 0 init, 1 public key, 2 create, 3 verify event, 4 sign proof, 5 verify proof.
#[unsafe(no_mangle)]
pub extern "C" fn a09_call(op: u32, len: usize) -> u32 {
    ABI.with(|cell| {
        let mut a = cell.borrow_mut();
        a.output.clear();
        if len > CAP {
            a.input.fill(0);
            return 2;
        }
        let mut input = [0; CAP];
        input[..len].copy_from_slice(&a.input[..len]);
        a.input.fill(0);
        let result = run(&mut a, op, &input[..len]);
        input.fill(0);
        match result {
            Ok(bytes) => {
                a.output = bytes;
                0
            }
            Err(Error::Limit) => 2,
            Err(Error::Signature | Error::Integrity) => 3,
            Err(_) => 1,
        }
    })
}

fn run(a: &mut Abi, op: u32, input: &[u8]) -> Result<Vec<u8>> {
    let mut r = Reader(input);
    if op == 0 {
        a.manifest = None;
        let manifest = decode_manifest(r.take(160)?)?;
        let region = [r.i64()?, r.i64()?];
        if !r.0.is_empty() || !region_valid(&manifest, region) {
            return Err(Error::Scope);
        }
        let id = manifest.world_id().bytes();
        a.manifest = Some(manifest);
        a.region = region;
        return Ok(id.to_vec());
    }
    let manifest = a.manifest.as_ref().ok_or(Error::Scope)?;
    match op {
        1 => {
            let seed = r.arr()?;
            if !r.0.is_empty() {
                return Err(Error::Format);
            }
            let key = SigningKey::from_bytes(&seed);
            Ok(key.verifying_key().to_bytes().to_vec())
        }
        2 => {
            let seed = r.arr()?;
            let key = SigningKey::from_bytes(&seed);
            let counter = r.u64()?;
            let prev = r.arr()?;
            let kind = match r.byte()? {
                1 => Kind::Note,
                2 => Kind::Marker,
                _ => return Err(Error::Format),
            };
            let position = [r.i64()?, r.i64()?, r.i64()?];
            let text = std::str::from_utf8(r.0).map_err(|_| Error::Format)?;
            let world = manifest.world_id().bytes();
            let draft = Draft {
                world,
                region: a.region,
                counter,
                prev,
                kind,
                op: Op::Create,
                object: trace_id(
                    world,
                    a.region,
                    key.verifying_key().to_bytes(),
                    kind,
                    counter,
                ),
                deps: vec![],
                payload: create_payload(position, text)?,
            };
            Ok(SignedEvent::sign(draft, &key, manifest)?.frame)
        }
        3 => {
            let e = SignedEvent::decode(input, manifest)?;
            if e.draft.region != a.region {
                return Err(Error::Scope);
            }
            let mut b = Vec::with_capacity(138);
            b.extend(e.id);
            b.extend(e.author);
            b.extend(e.draft.counter.to_le_bytes());
            b.extend(e.draft.prev);
            b.extend(e.draft.object);
            b.push(e.draft.kind as u8);
            b.push(e.draft.op as u8);
            Ok(b)
        }
        4 => {
            let seed = r.arr()?;
            let key = SigningKey::from_bytes(&seed);
            Ok(sign_session_proof(manifest, &key, r.0)?.to_vec())
        }
        5 => {
            let author = r.arr()?;
            let signature = r.arr()?;
            verify_session_proof(manifest, author, r.0, signature)?;
            Ok(Vec::new())
        }
        _ => Err(Error::Format),
    }
}
