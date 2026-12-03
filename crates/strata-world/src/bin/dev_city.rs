//! Non-release tooling; does not invoke s1_manifest or approve a world.
use std::{env, fs, path::Path};
use strata_core::{commitment, hex, Manifest};
use strata_world::fixture_development;
use strata_world::records::development::DevelopmentContext;
use strata_world::records::BuildingPlan;

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().skip(1).collect();
    let read = |p: &str| fs::read(p).map_err(|e| e.to_string());
    match args.as_slice() {
        [cmd] if cmd == "vectors" => print!("{}", fixture_development::vector_text()),
        [cmd, source, city, grammar, out] if cmd == "context" => {
            let source = Manifest::decode(&read(source)?).map_err(|e| format!("{e:?}"))?;
            let city = read(city)?;
            let grammar = read(grammar)?;
            let context = DevelopmentContext::new(&source, commitment(&city), commitment(&grammar))
                .map_err(|e| format!("{e:?}"))?;
            let path = Path::new(out);
            fs::create_dir(path).map_err(|e| e.to_string())?;
            fs::write(path.join("context.bin"), context.encode()).map_err(|e| e.to_string())?;
            fs::write(path.join("dev-manifest.bin"), context.manifest().encode())
                .map_err(|e| e.to_string())?;
            fs::write(
                path.join("development.json"),
                format!(
                    "{{\n  \"canonical_world\": false,\n  \"schema\": \"strata-city-development-v1\",\n  \"context_id\": \"{}\",\n  \"source_world\": \"{}\",\n  \"source_city_sha256\": \"{}\",\n  \"grammar_receipt_sha256\": \"{}\"\n}}\n",
                    hex(&context.context_id()),
                    hex(&context.source_world()),
                    hex(&context.city_digest()),
                    hex(&context.grammar_digest())
                ),
            ).map_err(|e| e.to_string())?;
        }
        [cmd, manifest, plan] if cmd == "verify-c1" => {
            let m = Manifest::decode(&read(manifest)?).map_err(|e| format!("{e:?}"))?;
            let bytes = read(plan)?;
            let p = BuildingPlan::decode(&bytes, &m).map_err(|e| format!("{e:?}"))?;
            if p.encode(&m).map_err(|e| format!("{e:?}"))? != bytes {
                return Err("C1 roundtrip mismatch".into());
            }
            println!("{}", hex(&p.hash(&m).map_err(|e| format!("{e:?}"))?));
        }
        _ => return Err(
            "usage: dev_city vectors | context SOURCE CITY GRAMMAR OUT | verify-c1 MANIFEST PLAN"
                .into(),
        ),
    }
    Ok(())
}

fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
