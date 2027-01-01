import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'priest')
    await ev(pg,"S.tut='done';tutShow()")
    # keys rebinding
    await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(300)
    await pg.click('[data-act="rebind"][data-id="up"]');await pg.keyboard.press('ArrowUp');await pg.wait_for_timeout(200)
    check(R,'rebinding: Move forward set to Arrow Up',await ev(pg,"KEYS.up")=='arrowup')
    await ev(pg,"closePanel()");x0=await ev(pg,"P.z+P.x")
    await pg.keyboard.down('ArrowUp');await pg.wait_for_timeout(600);await pg.keyboard.up('ArrowUp')
    check(R,'rebinding: the new key moves the player',await ev(pg,"P.z+P.x")!=x0)
    await ev(pg,"P.x=0;P.z=6");x0=await ev(pg,"P.z");await pg.keyboard.down('w');await pg.wait_for_timeout(500);await pg.keyboard.up('w')
    check(R,'rebinding: the old key no longer moves',await ev(pg,"P.z")==x0)
    await ev(pg,"openPanel('settings')");await pg.click('[data-act="rebind"][data-id="bag"]');await pg.keyboard.press('b');await ev(pg,"closePanel()")
    await pg.keyboard.press('b');await pg.wait_for_timeout(300);check(R,'rebound bag key opens the bag',await ev(pg,"!$('#bagtab').hidden"))
    await ev(pg,"closePanel()")
    # options persist across reload
    await ev(pg,"OPT.ui=1.15;OPT.plates='key';optSave();save()");await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(1500)
    check(R,'options and keys persist after reload',await ev(pg,"OPT.ui===1.15&&OPT.plates==='key'&&KEYS.up==='arrowup'&&KEYS.bag==='b'"))
    check(R,'interface size applied',await ev(pg,"getComputedStyle(document.documentElement).getPropertyValue('--ui').trim()")=='1.15')
    await ev(pg,"Object.assign(KEYS,KDEF);OPT.ui=1;OPT.plates='all';optSave()")
    # cooldown numbers and buffs
    await ev(pg,"P.cds[1]=6.2;P.might=20;P.stone=15");await pg.wait_for_timeout(400)
    check(R,'cooldown seconds shown on the slot',await ev(pg,"document.querySelector('.ab[data-ab=\"1\"] .cdt').textContent")=='7')
    check(R,'buff icons shown',await ev(pg,"document.querySelectorAll('#buffs .bf').length")>=2)
    # nameplate declutter: no two visible plates overlap
    await ev(pg,"cam.dist=26;cam.pitch=.9");await pg.wait_for_timeout(800)
    ov=await ev(pg,"(()=>{const r=[...document.querySelectorAll('#nps .np')].filter(e=>e.style.display!=='none').map(e=>e.getBoundingClientRect());let n=0;for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i],b=r[j];if(a.left<b.right-4&&b.left<a.right-4&&a.top<b.bottom-4&&b.top<a.bottom-4)n++}return n})()")
    check(R,'nameplates do not overlap',ov==0,ov)
    # graphics presets
    await ev(pg,"OPT.gfx='low';gfxApply()");check(R,'low graphics: no shadows, pixel ratio 1',await ev(pg,"!sun.castShadow&&renderer.getPixelRatio()===1"))
    await ev(pg,"OPT.gfx='auto';optSave();gfxApply()")
    # minimap legend
    await pg.click('#mmleg');check(R,'minimap legend opens',await pg.is_visible('#mmlegd'));await pg.click('#mmleg')
    await ev(pg,"cam.dist=15;cam.pitch=.55");await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(300);await pg.screenshot(path='p3_settings.png');await ev(pg,"closePanel()")
    await ev(pg,"P.cds[1]=6.2;P.might=20");await pg.wait_for_timeout(300);await pg.screenshot(path='p3_hud.png')
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
