"""Actual Chromium screenshots; fails on browser errors or a blank WebGL view."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    p = argparse.ArgumentParser()
    p.add_argument("index", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 1200, "height": 950})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(a.index.resolve().as_uri())
        page.wait_for_selector("html[data-ready=true]")
        # Check the real framebuffer, not just a DOM ready marker.
        assert page.evaluate("""() => {
          const c=document.getElementById('scene'),g=c.getContext('webgl2');
          const pixels=new Uint8Array(c.width*c.height*4);
          g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,pixels);
          for(let row=0;row<3;row++){
            const colors=new Set();
            for(let y=0;y<c.height;y+=4)for(let x=row*300;x<(row+1)*300;x+=4){
              const i=(y*c.width+x)*4;colors.add(pixels[i]*65536+pixels[i+1]*256+pixels[i+2]);
            }if(colors.size<15)return false;
          }return true;
        }""")
        page.screenshot(path=str(a.out/"comparison.png"), full_page=True)
        page.locator("#weather").uncheck()
        page.locator("#plants").uncheck()
        page.screenshot(path=str(a.out/"neutral.png"), full_page=True)
        page.locator("#yaw").fill("-55")
        page.screenshot(path=str(a.out/"reverse-angle.png"), full_page=True)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
