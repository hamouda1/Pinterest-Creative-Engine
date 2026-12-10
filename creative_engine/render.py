"""Offline Playwright rendering with escaped content and no remote requests."""
import base64, html, io
from pathlib import Path
from PIL import Image
from .layout import validate, WIDTH, HEIGHT, FONT_STACKS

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
            layers.append(f'<img alt="" style="{css}object-fit:{e["fit"]};object-position:{e.get("focus_x",50)}% {e.get("focus_y",50)}%;border-radius:{e.get("radius",0)}px" src="data:image/png;base64,{src}">')
        elif e["type"]=="rect":
            layers.append(f'<div style="{css}background:{e["color"]};opacity:{e.get("opacity",1)};border-radius:{e.get("radius",0)}px"></div>')
        elif e["type"]=="gradient":
            def rgba(c,a):return "rgba("+",".join(str(int(c[i:i+2],16)) for i in (1,3,5))+","+str(a)+")"
            start=rgba(e["color"],e.get("opacity",1));end=rgba(e["end_color"],e.get("end_opacity",0))
            layers.append(f'<div style="{css}background:linear-gradient({e["angle"]}deg,{start},{end});border-radius:{e.get("radius",0)}px"></div>')
        else:
            css+=f'font-family:{FONT_STACKS[e["font"]]};font-size:{e["size"]}px;font-weight:{e.get("weight",400)};color:{e["color"]};text-align:{e["align"]};line-height:{e.get("leading",1.12)};letter-spacing:{e.get("tracking",0)}px;font-style:{"italic" if e.get("italic",False) else "normal"};white-space:pre-wrap;overflow-wrap:break-word;display:flex;flex-direction:column;justify-content:{dict(top="flex-start",middle="center",bottom="flex-end")[e.get("valign","top")]};'
            layers.append(f'<div class="text" style="{css}"><span>{html.escape(e["text"])}</span></div>')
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
            if page.locator(".text").evaluate_all("(els)=>els.some(x=>x.scrollHeight>x.clientHeight+1||x.scrollWidth>x.clientWidth+1||x.firstElementChild.getBoundingClientRect().height>x.clientHeight+1||x.firstElementChild.getBoundingClientRect().top<x.getBoundingClientRect().top-1)"):
                raise ValueError("Text overflow")
            page.screenshot(path=str(output),type="png")
        finally:
            browser.close()
    return output
