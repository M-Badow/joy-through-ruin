# Screenshots for the v0.9.7 Ashford report: every building interior on one sheet, plus key views.
import asyncio,sys,json,os
from playwright.async_api import async_playwright
from harness import *
from PIL import Image,ImageDraw,ImageFont
OUT='/home/claude/dev/jtr/tests/p8shots';os.makedirs(OUT,exist_ok=True)
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,960,600);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow();S.house=4;updateHouse();$('#hud').hidden=true")
    ids=await ev(pg,"BLD.map(b=>b.id)");names=await ev(pg,"BLD.map(b=>b.n)")
    for bid in ids:
      await ev(pg,f"(()=>{{const b=BLDI['{bid}'];P.x=b.door.x-b.f[0]*1.6;P.z=b.door.z-b.f[1]*1.6;cam.yaw=Math.atan2(b.f[0],b.f[1]);cam.pitch=.9;cam.dist=9}})()")
      await pg.wait_for_timeout(700);await pg.screenshot(path=f'{OUT}/{bid}.png')
    W,H_=320,200;cols=5;rows=7;sheet=Image.new('RGB',(cols*W,rows*(H_+22)),(28,36,48));d=ImageDraw.Draw(sheet)
    try: f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
    except: f=None
    for i,(bid,n) in enumerate(zip(ids,names)):
      im=Image.open(f'{OUT}/{bid}.png').resize((W,H_));x=(i%cols)*W;y=(i//cols)*(H_+22);sheet.paste(im,(x,y+22));d.text((x+6,y+3),f'{bid} {n}',fill=(255,233,176),font=f)
    sheet.save(f'{OUT}/all_35_interiors.png')
    await ev(pg,"$('#hud').hidden=false")
    for nm,js in [('town_overview',"P.x=0;P.z=8;cam.yaw=0;cam.pitch=1.05;cam.dist=30"),('river_market_bridge',"P.x=24;P.z=0;cam.yaw=-1.2;cam.pitch=.6;cam.dist=18"),('ferry_jetty',"P.x=10;P.z=48;cam.yaw=Math.PI;cam.pitch=.55;cam.dist=16")]:
      await ev(pg,js);await pg.wait_for_timeout(900);await pg.screenshot(path=f'{OUT}/{nm}.png')
    for st in range(5):
      await ev(pg,f"S.house={st};updateHouse();(()=>{{const b=BLDI.H07;P.x=b.door.x+b.f[0]*3;P.z=b.door.z+b.f[1]*3;cam.yaw=Math.atan2(b.f[0],b.f[1])+Math.PI*.8;cam.pitch=.7;cam.dist=12}})()");await pg.wait_for_timeout(700);await pg.screenshot(path=f'{OUT}/house_stage{st}.png')
    print('errors',pg.errs[:3]);await b.close()
asyncio.run(main())
