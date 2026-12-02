"""Conformance for A03 standing-water upload through a Chromium WebGL2 context.
Requires Playwright; browser choice is explicit. No local or public scene is modified.
"""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright
from export_dev_water_layer import WaterWorld

DRAW = """async ([source, wet, empty, channelOnly]) => {
  const blob = URL.createObjectURL(new Blob([source], {type:'text/javascript'}));
  const {projectStandingWater} = await import(blob);
  URL.revokeObjectURL(blob);
  const c = document.createElement('canvas'); c.width = c.height = 512;
  const g = c.getContext('webgl2', {preserveDrawingBuffer:true, antialias:false});
  if (!g) throw Error('WebGL2 unavailable');
  const program = g.createProgram();
  for (const [kind, text] of [
    [g.VERTEX_SHADER, '#version 300 es\\nin vec3 p; void main(){ gl_Position=vec4(p.x/50.-1.,1.-p.z/50.,0.,1.); }'],
    [g.FRAGMENT_SHADER, '#version 300 es\\nprecision highp float; out vec4 color; void main(){ color=vec4(0.,0.,1.,1.); }'],
  ]) {
    const shader=g.createShader(kind); g.shaderSource(shader,text); g.compileShader(shader);
    if (!g.getShaderParameter(shader,g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(shader));
    g.attachShader(program,shader);
  }
  g.linkProgram(program);
  if (!g.getProgramParameter(program,g.LINK_STATUS)) throw Error(g.getProgramInfoLog(program));
  g.useProgram(program);
  g.viewport(0,0,c.width,c.height);
  g.enable(g.CULL_FACE);
  g.enable(g.DEPTH_TEST);
  const verts = g.createBuffer(), elems = g.createBuffer();
  const attr = g.getAttribLocation(program,'p');
  g.bindBuffer(g.ARRAY_BUFFER,verts);
  g.enableVertexAttribArray(attr); g.vertexAttribPointer(attr,3,g.FLOAT,false,0,0);
  g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,elems);
  const render = receipt => {
    const mesh=projectStandingWater(receipt);
    g.clearColor(0,0,0,1); g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
    g.bufferData(g.ARRAY_BUFFER,mesh.positionsXYZMetres,g.STATIC_DRAW);
    for(const indices of mesh.indicesByKind.values()) {
      g.bufferData(g.ELEMENT_ARRAY_BUFFER,indices,g.STATIC_DRAW);
      g.drawElements(g.TRIANGLES,indices.length,g.UNSIGNED_SHORT,0);
    }
    const pixels=new Uint8Array(c.width*c.height*4);
    g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,pixels);
    if (g.getError()!==g.NO_ERROR) throw Error('water GPU upload or draw failed');
    let area=0;
    for(let i=2;i<pixels.length;i+=4) if (pixels[i]===255) area++;
    return area;
  };
  return [render(wet),render(empty),render(channelOnly)];
}"""


def gpu(world, source, chromium):
    wet=world.chunk(8,3)
    empty=world.chunk(8,4)
    assert wet["standing_water_triangles"] and not empty["standing_water_triangles"]
    channel_only=world.chunk(0,17)
    assert channel_only["owned_channel_centerlines_xzy_width_flow_kind_flags"]
    assert not channel_only["standing_water_triangles"]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chromium, headless=True,
                                   args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
        page=browser.new_page()
        pix=page.evaluate(DRAW,[source,wet,empty,channel_only])
        browser.close()
    # Pixel coverage from independently measured exact polygon area.
    from fractions import Fraction
    prediction=float(Fraction(wet["standing_water_area_cm2"]))*512**2/10000**2
    assert pix[0]>0 and abs(pix[0]-prediction)<100, (pix,prediction)
    assert pix[1:]==[0,0], pix
    return pix, prediction


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--chromium",default=None)
    a=p.parse_args()
    print(gpu(WaterWorld(a.archive.read_bytes()),
              Path(__file__).with_name("dev-standing-water-draw.mjs").read_text(),
              a.chromium))
