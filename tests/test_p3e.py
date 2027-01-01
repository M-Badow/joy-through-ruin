import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,800);await start(pg,'warrior')
    await ev(pg,"S.tut='done';tutShow();S.inv.copper_ore=10;S.inv.iron_sword=1;S.inv.trout=5;S.inv.copper_helm=1;S.cx.warrior=XPT[15]")
    await ev(pg,"openPanel('hero')");await pg.wait_for_timeout(500)
    check(R,'bag shows 28 slots (7 x 4)',await ev(pg,"document.querySelectorAll('.bag7 > *').length")==28)
    await pg.click('.bag7 [data-id="iron_sword"]');await pg.wait_for_timeout(200)
    t=await pg.text_content('#det');check(R,'compare shows the power change against the equipped weapon',('Power' in t and '→' in t),t[:200])
    await pg.click('[data-act="lock"][data-id="iron_sword"]');check(R,'item can be locked',await ev(pg,"isLocked('iron_sword')"))
    await ev(pg,"sell('iron_sword',1)");check(R,'locked item cannot be sold',await ev(pg,"have('iron_sword')")==1)
    await pg.click('[data-act="bsort"]');order=await ev(pg,"S.bo.slice(0,6)");check(R,'sort puts weapons first',order[0] in ('iron_sword',),order)
    await ev(pg,"(()=>{const e=BANKE,b=BLDI.S02;const dx=b.x-e.x,dz=b.z-e.z,l=Math.hypot(dx,dz);P.x=e.x+dx/l*1.6;P.z=e.z+dz/l*1.6})()");await ev(pg,"invSel='copper_ore';refreshPanel()");await pg.wait_for_timeout(200)
    await pg.fill('#splitn','4');await pg.click('[data-act="split"]')
    check(R,'part of a stack can be put in the bank',await ev(pg,"have('copper_ore')===6&&S.bank.copper_ore===4"))
    await ev(pg,"openPanel('bank')");await pg.fill('#bq','cop');await pg.wait_for_timeout(200)
    check(R,'bank search filters items',await ev(pg,"[...document.querySelectorAll('#pc .trow .nm')].every(e=>/cop/i.test(e.textContent))"))
    await pg.fill('#bq','');await pg.click('[data-act="bdepall"]')
    check(R,'deposit all keeps locked items in the bag',await ev(pg,"have('iron_sword')===1&&!have('trout')"))
    await ev(pg,"openPanel('hero')");await pg.wait_for_timeout(500);await pg.screenshot(path='p3_bag.png')
    check(R,'character preview drawn',await ev(pg,"(()=>{const c=document.getElementById('hpv').getContext('2d').getImageData(60,60,30,60).data;let n=0;for(let i=3;i<c.length;i+=4)if(c[i]>0)n++;return n})()")>50)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
