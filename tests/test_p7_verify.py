# Phase 7: upgraded and fresh saves, desktop and phone screenshots, area performance figures.
import asyncio,sys,json,os
from playwright.async_api import async_playwright
from harness import *
R=[];OUT='shots7';os.makedirs(OUT,exist_ok=True)
async def shot(pg,name): await pg.wait_for_timeout(400);await pg.screenshot(path=f'{OUT}/{name}.png')
async def load_save(pg,sv):
    await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.wait_for_timeout(600)
    await pg.evaluate("s=>{localStorage.clear();localStorage.setItem('emberfall-save-v1',s)}",json.dumps(sv));await pg.reload();await pg.wait_for_timeout(1000)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(1800)
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768)
    XPT=None
    # --- upgraded save: v0.9.5 player who finished all five quests, over the level cap, full bag, items in the bank
    await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.wait_for_timeout(800)
    XP70=await ev(pg,"XPT[70]+1234");XP62=await ev(pg,"XPT[62]")
    mats=await ev(pg,"Object.keys(ITEMS).filter(k=>ITEMS[k].t==='mat'&&!HIDE.has(k)).slice(0,28)")
    inv={k:i+1 for i,k in enumerate(mats)};bank={"iron_bar":40,"emberite_bar":12,"gravel_heart":1}
    q={f"q{i}":{"st":"done","step":9,"p":0} for i in range(1,6)}
    sv={"name":"Veteran","cls":"warrior","cx":{"warrior":XP70,"mage":XP62},"sx":{"smithing":XP62,"construction":XP62,"mining":5000},"gold":4321,"inv":inv,"bank":bank,"eq":{"weapon":"emberfall_blade"},"q":q,"flags":{"iron":1,"grove":1,"hollow":1,"island":1},"qv":2,"look":"10203"}
    await load_save(pg,sv)
    check(R,'upgraded save: schema moved to the current version',await ev(pg,"S.v===SAVE_V"),await ev(pg,"S.v"))
    check(R,'upgraded save: class and skill XP kept exactly (incl. above level 60)',await ev(pg,f"S.cx.warrior==={XP70}&&S.cx.mage==={XP62}&&S.sx.smithing==={XP62}"))
    check(R,'upgraded save: level shown as 60, XP banked',await ev(pg,"clsLvl()===60&&skLvl('smithing')===60"))
    check(R,'upgraded save: finished quests kept, gold kept',await ev(pg,"['q1','q2','q3','q4','q5'].every(qDoneId)&&S.gold===4321"))
    check(R,'upgraded save: every bag and bank item kept',await ev(pg,f"(()=>{{const inv={json.dumps(inv)},bank={json.dumps(bank)};return Object.entries(inv).every(([k,n])=>haveAll(k)===n+(bank[k]||0))&&Object.entries(bank).every(([k,n])=>haveAll(k)>=n)}})()"))
    check(R,'upgraded save: the next story quest is open',await ev(pg,"(()=>{const q=qById.q6;return reqList?!/✗|not met/i.test(reqList(q)):true})()") and await ev(pg,"!S.q.q6"))
    check(R,'upgraded save: sealed content stays sealed at level 60',await ev(pg,"!mons.some(m=>!m.off&&m.d.lvl>LVCAP)&&!RECIPES.some(r=>r.lvl>LVCAP)"))
    await ev(pg,"S.tut='done';tutShow()");await shot(pg,'desk_upgraded_hud')
    await ev(pg,"openPanel('quests')");await shot(pg,'desk_journal_13')
    await ev(pg,"openPanel('hero')");await shot(pg,'desk_hero')
    await ev(pg,"closePanel&&closePanel();travel(-1000,-110)");await pg.wait_for_timeout(1200);await shot(pg,'desk_outlands_kaela')
    await ev(pg,"openPanel('map')");await shot(pg,'desk_map_outlands')
    await ev(pg,"closePanel&&closePanel();travel(1200,6)");await pg.wait_for_timeout(1200);await shot(pg,'desk_rimeheart')
    await ev(pg,"travel(0,6);openPanel('market');mkTab='pl';refreshPanel()");await shot(pg,'desk_market_players_offline')
    await ev(pg,"closePanel&&closePanel();talkTo('ilsa')");await pg.wait_for_timeout(600);await shot(pg,'desk_dialogue')
    await flush(pg)
    check(R,'no errors with the upgraded save',not pg.errs,pg.errs[:3])
    # --- pre-0.9.5 save (old quest system): quests reset once, everything else kept
    old={"name":"Oldie","cls":"ranger","cx":{"ranger":20000},"sx":{"fishing":9000},"gold":900,"inv":{"raw_trout":5},"bank":{},"eq":{},"q":{"old_quest":{"st":"done"}},"flags":{}}
    pg.errs.clear();await load_save(pg,old)
    check(R,'pre-0.9.5 save: XP, gold and items kept',await ev(pg,"S.cx.ranger===20000&&S.sx.fishing===9000&&S.gold===900&&have('raw_trout')+(S.bank.raw_trout||0)===5"))
    check(R,'pre-0.9.5 save: old quest entries cleared once (as agreed for v0.9.5)',await ev(pg,"!S.q.old_quest"))
    check(R,'no errors with the old save',not pg.errs,pg.errs[:3])
    # --- fresh character: creator and tutorial
    pg.errs.clear();await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.evaluate("localStorage.clear()");await pg.reload();await pg.wait_for_timeout(1000)
    await pg.click('#loff');await pg.wait_for_timeout(500);await shot(pg,'desk_title')
    await ev(pg,"(document.querySelector('#nbtn')||document.querySelector('[data-new]')||{click(){}}).click()");await pg.wait_for_timeout(600);await shot(pg,'desk_creator')
    await b.close()
    # --- phones
    for nm,w,h in [('phone_portrait',390,844),('phone_landscape',844,390)]:
      b,ctx,pg=await page(p,w,h,mobile=True);await start(pg,'mage');await ev(pg,"S.tut='done';tutShow();S.q.q1={st:'active',step:1,p:0};tracker()")
      await shot(pg,nm+'_hud');await ev(pg,"openPanel('quests')");await shot(pg,nm+'_journal');await ev(pg,"closePanel&&closePanel();talkTo('maren')");await pg.wait_for_timeout(600);await shot(pg,nm+'_dialogue')
      await flush(pg);await ev(pg,"openPanel('map')");await shot(pg,nm+'_map')
      check(R,f'{nm}: no errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
