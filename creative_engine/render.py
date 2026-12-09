"""Offline Playwright rendering with escaped content and no remote requests."""
import base64, html, io
from pathlib import Path
from PIL import Image
from .layout import validate, WIDTH, HEIGHT

def raster(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>8_000_000:
        raise ValueError("Missing or oversized asset")
    with Image.open(p) as im:
        if im.format not in ("PNG","JPEG","WEBP") or im.width*im.height>20_000_000:
            raise ValueError("Unsupported raster asset")
        im.load()
        buf=io.BytesIO()
        im.convert("RGBA").save(buf,format="PNG")
    return buf.getvalue()

def html_document(plan,assets):
    validate(plan,assets)
    layers=[]
    for e in plan["elements"]:
        css="position:absolute;box-sizing:border-box;overflow:hidden;"+";".join(f"{k}:{e[k]}px" for k in ("width","height"))+f";left:{e['x']}px;top:{e['y']}px;"
        if e["type"]=="image":
            src=base64.b64encode(raster(assets[e["source"]])).decode()
            layers.append(f'<img alt="" style="{css}object-fit:{e["fit"]};border-radius:{e.get("radius",0)}px" src="data:image/png;base64,{src}">')
        elif e["type"]=="rect":
            layers.append(f'<div style="{css}background:{e["color"]};border-radius:{e.get("radius",0)}px"></div>')
        else:
            css+=f'font-family:{e["font"]};font-size:{e["size"]}px;font-weight:{e.get("weight",400)};color:{e["color"]};text-align:{e["align"]};line-height:1.12;white-space:pre-wrap;overflow-wrap:break-word;'
            layers.append(f'<div class="text" style="{css}">{html.escape(e["text"])}</div>')
    return '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'"><body style="margin:0;width:1000px;height:1500px;background:'+plan["background"]+'">'+"".join(layers)+"</body>"

def render(plan, assets, output):
    from playwright.sync_api import sync_playwright
    doc=html_document(plan,assets)
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        try:
            page=browser.new_page(viewport={"width":WIDTH,"height":HEIGHT},device_scale_factor=1)
            page.route("**/*",lambda route:route.abort())
            page.set_content(doc,wait_until="load")
            page.evaluate("document.fonts.ready")
            if page.locator("img").evaluate_all("(imgs)=>imgs.some(x=>!x.complete||!x.naturalWidth)"):
                raise ValueError("Image failed to load")
            if page.locator(".text").evaluate_all("(els)=>els.some(x=>x.scrollHeight>x.clientHeight+1||x.scrollWidth>x.clientWidth+1)"):
                raise ValueError("Text overflow")
            page.screenshot(path=str(output),type="png")
        finally:
            browser.close()
    return output
