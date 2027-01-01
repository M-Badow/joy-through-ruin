import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow();S.sx.herbalism=XPT[8];S.q.q1={st:'done',step:8,p:0};S.q.q2={st:'active',step:1,p:0}")
    await ev(pg,"openPanel('quests')");await pg.wait_for_timeout(300)
    check(R,'journal shows status icons for every quest',await ev(pg,"document.querySelectorAll('.qrow .qi').length")==await ev(pg,"QUESTS.filter(qVis).length"))
    await pg.click('[data-act="qf"][data-id="done"]');await pg.wait_for_timeout(200)
    check(R,'filter: Complete shows only Cold Hearths',await ev(pg,"[...document.querySelectorAll('.qrow b')].map(e=>e.textContent).join()")=='Cold Hearths')
    await pg.click('[data-act="qf"][data-id="locked"]');await pg.wait_for_timeout(200)
    locked=await ev(pg,"[...document.querySelectorAll('.qrow b')].map(e=>e.textContent)");check(R,'filter: Locked lists quests you cannot start',all(n in locked for n in ['Thornbound','The Burning Seal']),locked)
    await pg.click('[data-act="qf"][data-id="all"]');await ev(pg,"openPanel('quest','q4')");await pg.wait_for_timeout(300)
    txt=await pg.text_content('#pc');check(R,'requirement shows your current level',('(you: 8)' in txt),txt[:300])
    await pg.screenshot(path='p3_journal.png')
    await ev(pg,"openPanel('quest','q5')");await pg.click('#pc a[data-id="quest"]');await pg.wait_for_timeout(300)
    check(R,'clicking a prerequisite opens that quest',await ev(pg,"panelKind==='quest'&&panelArg==='q2'"))
    await ev(pg,"openPanel('quest','q4')");await pg.click('#pc a[data-id="skill"]');await pg.wait_for_timeout(300)
    check(R,'clicking a skill requirement opens the skill guide',await ev(pg,"panelKind==='skill'&&panelArg==='herbalism'"))
    # map
    await ev(pg,"openPanel('map')");await pg.wait_for_timeout(400);await pg.screenshot(path='p3_map1.png')
    await pg.click('[data-act="mz"][data-id="1.4"]');await pg.click('[data-act="mz"][data-id="1.4"]');await pg.wait_for_timeout(200)
    check(R,'map zooms in',await ev(pg,"MAPV.z")>1.9)
    bb=await pg.locator('#bigmap').bounding_box();await pg.mouse.move(bb['x']+300,bb['y']+300);await pg.mouse.down();await pg.mouse.move(bb['x']+200,bb['y']+250,steps=5);await pg.mouse.up()
    check(R,'map pans by dragging',await ev(pg,"MAPV.cx")!=0)
    await pg.click('[data-act="mme"]');await pg.wait_for_timeout(200);await pg.screenshot(path='p3_map2.png')
    await pg.click('[data-lay="stations"]');check(R,'map layer toggles off',await ev(pg,"MAPV.lay.stations")==0);await pg.click('[data-lay="stations"]')
    await ev(pg,"closePanel();tracker()");await pg.click('#tracker [data-q="q2"]');await pg.wait_for_timeout(400)
    check(R,'tracker click opens the map centred on the task',await ev(pg,"panelKind==='map'&&MAPV.z>=2"))
    await ev(pg,"travel(-1000,-110)");await ev(pg,"openPanel('map')");await pg.wait_for_timeout(400);await pg.screenshot(path='p3_map_outlands.png')
    check(R,'Outlands map draws',await ev(pg,"panelKind")=='map')
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
