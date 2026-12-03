use std::{env, fmt::Write as _, fs, io, path::PathBuf};
use strata_a06_decay_experiment::{
    atlas, atmosphere, weathering, Atlas, Exposure, GUTTER, HEIGHT, MATERIALS, SCENARIOS, STRIDE,
    TILE, WIDTH,
};

fn hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut out, "{b:02x}").expect("String writes cannot fail");
    }
    out
}

fn preview(a: &Atlas, seed: u64, inputs: [Exposure; 3]) -> String {
    let mut html = String::from(
        r#"<!doctype html><html lang="en"><meta charset="utf-8">
<title>STRATA A06 / Surface archive</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#252827;color:#e0e0d9;font:15px system-ui}
main{max-width:1100px;margin:auto;padding:28px}h1{font-size:28px;margin:0}p{color:#bfc3bd}
canvas{image-rendering:pixelated;display:block;width:100%;height:auto;background:#a0a39d}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
figure{margin:0}figcaption{padding:8px 0;font-weight:600}small{color:#bfc3bd}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:6px;border-bottom:1px solid #525754}
@media(max-width:620px){.grid{grid-template-columns:1fr}}
</style><main><h1>STRATA / A06 surface archive</h1>
<p>Procedural pixel materials. Same seed and façade layout, different exposure histories. Flat material fixture, not a 3D renderer.</p>
<div class="grid"><figure><canvas id="b0" width="192" height="160"></canvas><figcaption>01 / New</figcaption></figure>
<figure><canvas id="b1" width="192" height="160"></canvas><figcaption>02 / Old</figcaption></figure>
<figure><canvas id="b2" width="192" height="160"></canvas><figcaption>03 / Abandoned</figcaption></figure></div>
<h2>Albedo atlas</h2><p>Concrete · panel joints · asphalt · steel · glass · paint. Rows: new, old, abandoned. Two-pixel periodic gutters.</p>
<canvas id="atlas"></canvas><h2>Roughness atlas (black = smooth)</h2><canvas id="rough"></canvas>
<h2>Weathering inputs and output</h2><table><thead><tr><th>Scenario / material</th><th>Wear (0–1000)</th><th>Wetness (0–1000)</th></tr></thead><tbody>"#,
    );
    for (row, input) in inputs.into_iter().enumerate() {
        for m in MATERIALS {
            let w = weathering(m, input).expect("fixed fixture");
            write!(
                &mut html,
                "<tr><td>{} / {:?}</td><td>{}</td><td>{}</td></tr>",
                row + 1,
                m,
                w.wear,
                w.wetness
            )
            .unwrap();
        }
    }
    write!(&mut html, "</tbody></table><p>Seed: {seed}; no network, external textures, or collision changes.</p></main><script>const W={WIDTH},H={HEIGHT},T={TILE},S={STRIDE},G={GUTTER};const rgba='{}',rough='{}';",hex(&a.rgba),hex(&a.roughness)).unwrap();
    html.push_str(r#"
function decode(s){const out=new Uint8ClampedArray(s.length/2);for(let i=0;i<out.length;i++)out[i]=parseInt(s.slice(i*2,i*2+2),16);return out;}
const src=document.getElementById('atlas');src.width=W;src.height=H;
src.getContext('2d').putImageData(new ImageData(decode(rgba),W,H),0,0);
const rv=decode(rough),rp=new Uint8ClampedArray(W*H*4);
for(let i=0;i<rv.length;i++){rp[i*4]=rp[i*4+1]=rp[i*4+2]=rv[i];rp[i*4+3]=255;}
const rc=document.getElementById('rough');rc.width=W;rc.height=H;rc.getContext('2d').putImageData(new ImageData(rp,W,H),0,0);
for(let row=0;row<3;row++){
 const c=document.getElementById('b'+row),g=c.getContext('2d');g.imageSmoothingEnabled=false;
 const draw=(m,x,y,w,h)=>g.drawImage(src,m*S+G,row*S+G,T,T,x,y,w,h);
 g.fillStyle='#a5aaa7';g.fillRect(0,0,192,160);
 for(let y=136;y<160;y+=12)for(let x=0;x<192;x+=32)draw(2,x,y,32,12);
 for(let floor=0;floor<4;floor++)for(let bay=0;bay<5;bay++){
  let x=16+bay*32,y=20+floor*28;draw(1,x,y,32,28);
  draw(3,x+5,y+5,22,17);draw(4,x+7,y+7,18,13);
  g.fillStyle='#69706c';g.fillRect(x+15,y+7,1,13);draw(0,x+3,y+22,26,3);
 }
 draw(0,14,16,164,5);draw(5,16,132,160,4);
 draw(3,80,113,22,23);draw(4,84,117,6,9);draw(4,92,117,6,9);
}
document.documentElement.dataset.ready='true';
</script></html>"#);
    html
}
fn parse_exposure(value: &str) -> Result<Exposure, io::Error> {
    let bad = || {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "expected five bounded u16 values",
        )
    };
    let values = value
        .split(',')
        .map(str::parse::<u16>)
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| bad())?;
    let [age_years, moisture, exposure, maintenance, abandoned] = values.as_slice() else {
        return Err(bad());
    };
    if *abandoned > 1 {
        return Err(bad());
    }
    let input = Exposure {
        age_years: *age_years,
        moisture: *moisture,
        exposure: *exposure,
        maintenance: *maintenance,
        abandoned: *abandoned == 1,
    };
    input.validate().map_err(|_| bad())?;
    Ok(input)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args().skip(1);
    let out = PathBuf::from(args.next().unwrap_or_else(|| "out".into()));
    let seed: u64 = args.next().map(|s| s.parse()).transpose()?.unwrap_or(42);
    let inputs = match args.next() {
        None => SCENARIOS,
        Some(first) => {
            let missing = || io::Error::new(io::ErrorKind::InvalidInput, "expected three rows");
            let second = args.next().ok_or_else(missing)?;
            let third = args.next().ok_or_else(missing)?;
            if args.next().is_some() {
                return Err(missing().into());
            }
            [
                parse_exposure(&first)?,
                parse_exposure(&second)?,
                parse_exposure(&third)?,
            ]
        }
    };
    let a = atlas(seed, inputs)
        .map_err(|e| io::Error::new(io::ErrorKind::InvalidInput, format!("{e:?}")))?;
    fs::create_dir_all(&out)?;
    let mut ppm = format!("P6\n{WIDTH} {HEIGHT}\n255\n").into_bytes();
    for (i, &channel) in a.rgba.iter().enumerate() {
        if i % 4 != 3 {
            ppm.push(channel);
        }
    }
    let mut pgm = format!("P5\n{WIDTH} {HEIGHT}\n255\n").into_bytes();
    pgm.extend_from_slice(&a.roughness);
    fs::write(out.join("albedo.ppm"), ppm)?;
    fs::write(out.join("roughness.pgm"), pgm)?;
    fs::write(out.join("albedo.rgba"), &a.rgba)?;
    fs::write(out.join("roughness.r8"), &a.roughness)?;
    fs::write(out.join("preview.html"), preview(&a, seed, inputs))?;
    let mut environment = String::new();
    for input in inputs {
        let a = atmosphere(input).expect("validated input");
        writeln!(
            &mut environment,
            "{},{},{},{}",
            a.vegetation, a.cloud, a.fog, a.rain
        )?;
    }
    fs::write(out.join("environment.csv"), environment)?;
    println!(
        "Generated {WIDTH}x{HEIGHT} atlas and preview in {}",
        out.display()
    );
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn parses_history_input_without_silent_defaults() {
        assert_eq!(parse_exposure("1,300,600,950,0").unwrap(), SCENARIOS[0]);
        for bad in ["", "1,2", "1,2,3,4,2", "301,2,3,4,0", "1,1001,3,4,0"] {
            assert!(parse_exposure(bad).is_err());
        }
    }
    #[test]
    fn preview_embeds_actual_rust_buffers() {
        let a = atlas(42, SCENARIOS).unwrap();
        let html = preview(&a, 42, SCENARIOS);
        assert!(html.contains(&hex(&a.rgba)));
        assert!(html.contains(&hex(&a.roughness)));
        assert!(html.contains("03 / Abandoned"));
        assert_eq!(html, preview(&atlas(42, SCENARIOS).unwrap(), 42, SCENARIOS));
    }
}
