"""Generate an in-memory ABI around the EXACT pinned #47 functions, no new planner.
Only the CLI shell, IO, and stdout are replaced. Its source commitment continues
to include the original hq_metro.rs bytes, not this invocation adapter."""
from pathlib import Path
import sys, hashlib
root=Path(sys.argv[1])
ex=root/'crates/strata-terrain/examples'
src=(ex/'hq_metro.rs').read_text()
assert hashlib.sha256(src.encode()).hexdigest()=='3f7a7e656d22ee08a8e8e08bb27691bfe45e61af45823c4e8870f626f850b384'
def repl(l,r,new):
    global src
    assert src.count(l)==1 and src.count(r)==1,(l,r)
    i,j=src.index(l),src.index(r)
    assert i<j
    src=src[:i]+new+src[j:]
repl('fn main()->Result<(),String>{','    let tile=nature.map(','''fn memory_region(rx:i32,rz:i32,reverse:bool)->Result<Vec<u8>,String>{
    let stress=false;
    let nature=Nature::new(SEED);
''')
assert src.count('args[4]')==1
src=src.replace('args[4]','"economy"')
repl('    fs::write(out.join("metro.tsv")','#[cfg(test)]','''    Ok(tsv.into_bytes())
}
''') if '#[cfg(test)]' in src else None
if 'fs::write(out.join("metro.tsv")' in src:
    src=src[:src.index('    fs::write(out.join("metro.tsv")')]+'''    Ok(tsv.into_bytes())
}
'''
src=src.replace('use std::{env, fs, path::Path};','use std::cell::RefCell;')
src+='\n'+(Path(__file__).parent/'abi.rs').read_text()
(ex/'rhp1.rs').write_text(src)
cargo=ex.parent/'Cargo.toml'
if 'name = "rhp1"' not in cargo.read_text():
    with cargo.open('a') as f:f.write('\n[[example]]\nname = "rhp1"\ncrate-type = ["cdylib"]\n')
