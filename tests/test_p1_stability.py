import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
OLD_SAVE={"name":"Oldtimer","cls":"ranger","cx":{"ranger":20000},"sx":{},"gold":777,"inv":{},"bank":{},"eq":{},"q":{"m1":{"st":"done","step":3,"p":0},"m2":{"st":"active","step":1,"p":0},"w1":{"st":"done"}},"flags":{"iron":1,"legend":1,"pellbonus":1},"pos":{"x":820,"z":-40,"f":0}}
async def main():
  build();serve()
  async with async_playwright() as p:
    # 1. fresh save: all five quests end to end
    b,ctx,pg=await page(p);await start(pg,'warrior')
    await ev(pg,"for(const k in S.sx)S.sx[k]=XPT[30];for(const c in S.cx)S.cx[c]=XPT[16];S.cls='warrior'")
    for q in ['q1','q2','q3','q4','q5']:
      r=json.loads(await run_quest(pg,q));check(R,f'fresh save completes {q}',r and r['st']=='done',r)
    check(R,'9 quest points',await ev(pg,"qPoints()")==9)
    check(R,'unlock flags set',await ev(pg,"['iron','island','grove','hollow'].every(f=>flag(f))"))
    check(R,'Ashwood thorns hidden after Thornbound',await ev(pg,"!thorns.visible"))
    # claims cannot repeat: re-run claim & count gold
    g0=await ev(pg,"S.gold");await ev(pg,"claim('q5');claim('q1')");check(R,'quest reward cannot be claimed twice',await ev(pg,"S.gold")==g0)
    # class XP reward lands on the class active at claim time
    check(R,'q5 class XP went to the warrior',await ev(pg,"S.cx.warrior>XPT[16]+5000"))
    await pg.evaluate("()=>localStorage.clear()")
    check(R,'no page errors (fresh run)',not pg.errs,pg.errs[:3]);await b.close()
    # 2. migrated old save
    b,ctx,pg=await page(p);await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.wait_for_timeout(800)
    inv={k:1 for k in await pg.evaluate("()=>Object.keys(window.__ev('ITEMS')).filter(k=>window.__ev('ITEMS')[k].t==='mat').slice(0,35)")}
    inv['varro_orders']=1;sv=dict(OLD_SAVE,inv=inv)
    await pg.evaluate("s=>localStorage.setItem('emberfall-save-v1',s)",json.dumps(sv));await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(400)
    if await pg.is_visible('#cont'):await pg.click('#cont')
    await pg.wait_for_timeout(1800)
    check(R,'old save loads (no crash)',await ev(pg,"state")=='play',pg.errs[:2])
    check(R,'old quest progress reset to the new system',await ev(pg,"JSON.stringify(S.q)")=='{}' and await ev(pg,"S.qv")==2)
    check(R,'earned unlocks and gold kept',await ev(pg,"flag('iron')&&flag('legend')&&S.gold===777"))
    tot=await ev(pg,"Object.values(S.inv).reduce((a,b)=>a+b,0)+Object.values(S.bank).reduce((a,b)=>a+b,0)")
    check(R,'all 36 items kept across bag and bank',tot==36,tot)
    check(R,'quest item never pushed to the bank by the 28-slot limit',await ev(pg,"(S.inv.varro_orders||0)===1"))
    check(R,'player saved inside sealed Frostforge Halls is moved out',await ev(pg,"P.x<700"),await ev(pg,"[P.x,P.z]"))
    check(R,'no page errors (migrated save)',not pg.errs,pg.errs[:3]);await b.close()
    # 3. full bag, reload mid-quest, skip and class change
    b,ctx,pg=await page(p);await start(pg,'mage')
    await ev(pg,"for(const k in S.sx)S.sx[k]=XPT[30];S.q.q1={st:'done',step:8,p:0};const m=Object.keys(ITEMS).filter(k=>ITEMS[k].t==='mat');for(let i=0;i<28;i++)S.inv[m[i]]=1")
    check(R,'bag is full (28 slots)',await ev(pg,"bagUsed()")>=28)
    r=await run_quest(pg,'q4',stop_at=3);check(R,'Thornbound reached the ward stones with a full bag',json.loads(r)['step']==3,r)
    check(R,'ward salve went into the full bag (not the bank)',await ev(pg,"have('ward_salve')")==2)
    await ev(pg,"save()");await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(400)
    if await pg.is_visible('#cont'):await pg.click('#cont')
    await pg.wait_for_timeout(1800)
    check(R,'quest step survives a reload',await ev(pg,"S.q.q4&&S.q.q4.step")==3)
    await ev(pg,"S.cls='priest'")
    r=json.loads(await run_quest(pg,'q4'));check(R,'Thornbound completes after reload and class change',r['st']=='done',r)
    # gather steps count carried items
    await ev(pg,"S.inv.raw_trout=5;S.sx.fishing=XPT[20];S.sx.cooking=XPT[20]")
    await ev(pg,"talkTo('wren')");await flush(pg)
    check(R,'catch-3-trout step completes at once when you already carry trout',await ev(pg,"S.q.q3&&S.q.q3.step")>=1)
    check(R,'trout step has a map/waypoint target',await ev(pg,"S.q.q3.step=0,!!qLoc()"))
    # sealed content
    check(R,'Frostforge Halls sealed',await ev(pg,"(()=>{const e=inter.find(e=>e.id==='dun2');S.cx[S.cls]=XPT[70];e.act();return P.x<700})()"))
    check(R,'Void Throne sealed',await ev(pg,"(()=>{const e=inter.find(e=>e.id==='raid');e.act();return P.x<700})()"))
    check(R,'Voidmarch barrier stops movement',await ev(pg,"(()=>{P.x=-1000;P.z=40;for(let i=0;i<30;i++)tryMove(P,0,.5,.5);return P.z<=44})()"))
    check(R,'no recipe above level 60',await ev(pg,"RECIPES.every(r=>r.lvl<=LVCAP)"))
    check(R,'no gathering above level 60',await ev(pg,"nodes.every(n=>n.def.req<=LVCAP)"))
    check(R,'no live monster above level 60',await ev(pg,"mons.every(m=>m.off||m.lvl<=LVCAP)"))
    check(R,'Hrimnir and lava hounds live',await ev(pg,"mons.some(m=>m.type==='hrimnir'&&!m.off)&&mons.some(m=>m.type==='lava_hound'&&!m.off)"))
    check(R,'market never stocks hidden items',await ev(pg,"(()=>{for(let i=0;i<20;i++)restock();return MK.stock.every(s=>!HIDE.has(s.id))})()"))
    check(R,'no quest reward above level 60',await ev(pg,"QUESTS.every(q=>(q.rw.it||[]).every(([i])=>!(ITEMS[i].req>LVCAP)))"))
    src=await ev(pg,"buildSources(),JSON.stringify(ISRC)")
    check(R,'tooltips no longer mention removed enemies',not any(n in src for n in ['Grimfang','Skrag','Mirrormaw','Rotbloom','Matriarch','Wren’s quest']))
    check(R,'hidden items say not available yet',json.loads(src).get('void_sword',[''])[0].startswith('Not available'))
    check(R,'no page errors (bag/reload/sealed)',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
