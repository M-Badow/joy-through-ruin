# v0.9.12: every player's bag is emptied into their bank once, on their next load (quest items stay in the bag)
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
URL='http://127.0.0.1:8766/tests/_t.html'
async def load(pg,sv):
    await pg.goto(URL);await pg.wait_for_timeout(600)
    await pg.evaluate("s=>{localStorage.clear();localStorage.setItem('emberfall-save-v1',s)}",sv);await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(3200)
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768)
    old={"name":"Oldie","cls":"warrior","cx":{"warrior":60000},"sx":{},"gold":777,"inv":{"copper_ore":40,"trout":12,"iron_sword":1,"potato_seed":30,"nails":50,"stolen_ember":1,"healing_draught":3},"bank":{"copper_ore":5,"oak_log":9},"eq":{"weapon":"copper_sword"},"tools":{"pickaxe":"copper_pickaxe"},"q":{},"flags":{},"qv":2,"tut":"done","pos":{"x":0,"z":9,"f":0},"v":8}
    await load(pg,json.dumps(old))
    st=json.loads(await ev(pg,"JSON.stringify({inv:S.inv,bank:S.bank,eq:S.eq.weapon,tools:S.tools.pickaxe,gold:S.gold,v:S.v,log:LOGH.join('|')})"))
    check(R,'everything in the bag moved to the bank, adding to stacks already there',st['bank'].get('copper_ore')==45 and st['bank'].get('trout')==12 and st['bank'].get('iron_sword')==1 and st['bank'].get('nails')==50 and st['bank'].get('potato_seed')==30 and st['bank'].get('oak_log')==9 and st['bank'].get('healing_draught')==3,st['bank'])
    check(R,'quest items stay in the bag; nothing else is left in it',st['inv']=={'stolen_ember':1},st['inv'])
    check(R,'equipped gear, tools and gold are untouched',st['eq']=='copper_sword' and st['tools']=='copper_pickaxe' and st['gold']==777,st)
    check(R,'the player is told what happened',"moved to your bank" in st['log'],st['log'][-300:])
    await ev(pg,"S.inv.trout=2;save()");await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(2500)
    check(R,'it happens only once: items picked up afterwards stay in the bag',await ev(pg,"S.inv.trout===2"))
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
