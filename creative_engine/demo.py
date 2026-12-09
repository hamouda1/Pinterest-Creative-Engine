"""Synthetic geometry only; no AI, catalog, brands, or external images."""
from pathlib import Path
from PIL import Image, ImageDraw
from .render import render

def image(source,x,y,w,h,fit="cover"):
    return dict(type="image",source=source,x=x,y=y,width=w,height=h,fit=fit)
def text(s,x,y,w,h,size,align="left",font="serif",color="#29372E"):
    return dict(type="text",text=s,x=x,y=y,width=w,height=h,size=size,align=align,font=font,color=color)
def rect(x,y,w,h,color):
    return dict(type="rect",x=x,y=y,width=w,height=h,color=color)
def demo(output=Path("out/demo")):
    output=Path(output)
    folder=output/"assets";folder.mkdir(parents=True,exist_ok=True)
    assets={}
    for name,bg in [("scene","#D9C8AC"),("detail","#B6C5B1"),("product","#F3EEE2")]:
        im=Image.new("RGB",(1000,950),bg); d=ImageDraw.Draw(im)
        d.rectangle((0,780,1000,950),fill="#A88C69")
        for i in range(3):
            x=100+275*i;y=220+(i%2)*85
            d.rounded_rectangle((x,y,x+200,775),radius=25,fill="#EFE3C9",outline="#6C7867",width=5)
            d.rounded_rectangle((x-5,y-25,x+205,y+35),radius=12,fill="#626E5B")
        path=folder/(name+".png");im.save(path);assets[name]=path
    plans=[
        {"background":"#F5F0E7","elements":[image("scene",0,0,1000,980),text("A place for everything",55,1020,890,260,104),text("PANTRY ORGANIZATION IDEAS",58,1370,880,65,32,font="sans-serif")]},
        {"background":"#F4EFE4","elements":[text("Small pantry.\nBig ideas.",65,55,870,250,95),image("scene",65,350,870,650),image("detail",65,1030,420,350),image("product",515,1030,420,350),text("STORAGE INSPIRATION",65,1410,870,55,28,font="sans-serif")]},
        {"background":"#E3EBDE","elements":[image("product",0,0,650,1500),rect(570,165,430,1110,"#F9F5EA"),text("Make room\nfor order",610,275,350,430,82),image("detail",610,730,350,365),text("PANTRY IDEAS",610,1140,350,90,32,font="sans-serif")]}
    ]
    for i,plan in enumerate(plans,1): render(plan,assets,output/f"concept-{i}.png")
    print("Rendered 3 offline synthetic concepts.")
if __name__=="__main__": demo()
