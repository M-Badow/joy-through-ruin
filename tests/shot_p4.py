import asyncio
from playwright.async_api import async_playwright
from harness import *
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow()")
    await ev(pg,"P.x=0;P.z=16;P.face=Math.PI;cam.yaw=0;cam.dist=22;cam.pitch=.5");await pg.wait_for_timeout(1500);await pg.screenshot(path='p4_ashford_before.png')
    await ev(pg,"S.q.q1={st:'done',step:8,p:0};storyWorld()");await pg.wait_for_timeout(800);await pg.screenshot(path='p4_ashford_lit.png')
    await ev(pg,"P.x=18;P.z=2;cam.yaw=Math.PI*.6;cam.dist=16");await pg.wait_for_timeout(1200);await pg.screenshot(path='p4_bank_stable.png')
    await ev(pg,"P.x=0;P.z=-116;cam.yaw=Math.PI;cam.dist=14");await pg.wait_for_timeout(1200);await pg.screenshot(path='p4_hollow_seal.png')
    print(pg.errs);await b.close()
asyncio.run(main())
