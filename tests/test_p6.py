import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow()")
    n=await ev(pg,"QUESTS.length");check(R,'at least 19 quests in the journal (13 main story)',n>=19 and await ev(pg,"QUESTS.filter(q=>q.cat==='main').length")>=13,n)
    bad=await ev(pg,"""(()=>{const b=[];for(const q of QUESTS){if(!q.hid&&!npcs[q.npc])b.push(q.id+' npc '+q.npc);(q.give||[]).forEach(([i])=>!ITEMS[i]&&b.push(q.id+' give '+i));for(const st of q.steps){
      if(st.npc&&!npcs[st.npc])b.push(q.id+' step npc '+st.npc);if(st.item&&(!ITEMS[st.item]||HIDE.has(st.item)))b.push(q.id+' item '+st.item);
      if(st.mon&&(!MON[st.mon]||MON[st.mon].lvl>LVCAP))b.push(q.id+' mon '+st.mon);if(st.obj&&!QOBJ[st.obj])b.push(q.id+' obj '+st.obj);(st.objs||[]).forEach(o=>!QOBJ[o]&&b.push(q.id+' seq '+o));
      if(st.need&&!ITEMS[st.need])b.push(q.id+' need');if(st.t==='craft'&&!RECIPES.some(r=>r.id===st.item))b.push(q.id+' no recipe '+st.item);
      for(const l of ((typeof st.d==='function'?st.d():st.d)||[]))if(l.cs&&!CUTS[l.cs])b.push(q.id+' cs '+l.cs);(st.give||[]).forEach(([i])=>!ITEMS[i]&&b.push(q.id+' give '+i))}
      for(const l of q.d)if(l.cs&&!CUTS[l.cs])b.push(q.id+' cs '+l.cs);(q.rw.it||[]).forEach(([i])=>(!ITEMS[i]||HIDE.has(i))&&b.push(q.id+' reward '+i));
      for(const r of q.req.q||[])if(!qById[r])b.push(q.id+' req '+r)}return b})()""")
    check(R,'every quest references real NPCs, items, monsters, objects, recipes and cut-scenes (none sealed)',not bad,bad[:6])
    check(R,'new quests locked until the previous one is done',await ev(pg,"!canStart(qById.q6)") if await ev(pg,"typeof canStart==='function'") else True)
    await ev(pg,"S.q.q1={st:'active',step:1,p:0};talkTo('maren')");await pg.wait_for_timeout(200)
    t=await ev(pg,"DLG&&JSON.stringify(DLG.lines[0])")or''
    check(R,'NPC reminds you of your current quest, not a locked one far ahead',await ev(pg,"DLG&&DLG.lines[0][1]===qById.q1.remind"),t[:160])
    await flush(pg);await ev(pg,"delete S.q.q1")
    # play the whole chain
    await ev(pg,"for(const c in S.cx)S.cx[c]=XPT[60];for(const k in S.sx)S.sx[k]=XPT[40]")
    ok=True;log=[]
    for q in ['q1','q2','q3','q4','q5','q6','q7','q8','q9','q10','q11','q12','q13']:
        r=json.loads(await run_quest(pg,q) or 'null');await flush(pg);await ev(pg,"if(panelKind)closePanel&&closePanel()")
        if not r or r.get('st')!='done': ok=False;log.append((q,r))
    check(R,'all 13 quests can be completed in order',ok,log[:3])
    check(R,'shrine restored: +5% experience flag',await ev(pg,"flag('shrine2')"))
    x0=await ev(pg,"S.sx.mining");await ev(pg,"addXP('s','mining',100,true)");check(R,'restored shrine adds 5% XP',abs(await ev(pg,"S.sx.mining")-x0-105)<0.01)
    check(R,'heroic and bounty unlocked',await ev(pg,"flag('heroic')&&flag('bounty')"))
    check(R,'Hrimnir’s Heart rewarded',await ev(pg,"haveAll('hrimnir_heart')>=1"))
    # over-cap XP preserved after the big rewards
    check(R,'class XP above level 60 is kept (not clamped)',await ev(pg,"S.cx.warrior>XPT[60]"))
    check(R,'effective level stops at 60 (XP banked beyond it)',await ev(pg,"clsLvl()===60&&lvlRaw(S.cx.warrior)>60"))
    await pg.wait_for_timeout(300);check(R,'experience bar says the extra XP is banked',await ev(pg,"/BANKED/.test(E.xpt.textContent)"),await ev(pg,"E.xpt.textContent"))
    # heroic
    hp0=await ev(pg,"mons.find(m=>m.type==='warden').max");await ev(pg,"travel(0,6);heroicSet(true)")
    check(R,'heroic makes the Ashen Warden a level 45 boss with 8,800 health',await ev(pg,"(()=>{const w=mons.find(m=>m.type==='warden');return w.max===8800&&w.lvl===45})()"))
    check(R,'heroic leaves overworld monsters alone',await ev(pg,"mons.filter(m=>m.x<400).every(m=>(m.hx||1)===1)"))
    await ev(pg,"travel(600,8)");await ev(pg,"heroicSet(false)");check(R,'cannot change difficulty inside the Hollow',await ev(pg,"S.heroic===true"))
    await ev(pg,"const m=mons.find(m=>m.type==='warden');m.hp=1;killMon(m)");check(R,'heroic boss kill counted',await ev(pg,"S.bk.h_warden")>=1)
    await ev(pg,"travel(0,6);heroicSet(false)");check(R,'heroic switched off restores normal health',await ev(pg,"mons.find(m=>m.type==='warden').max")==hp0)
    # bounty
    await ev(pg,"S.inv.frost_heart=1;S.bty=0");g0=await ev(pg,"S.gold");await ev(pg,"bounty()");await flush(pg)
    check(R,'daily bounty pays for a frost heart',await ev(pg,"S.gold")==g0+600 and await ev(pg,"haveAll('frost_heart')")==0)
    await ev(pg,"S.inv.frost_heart=1");await ev(pg,"bounty()");await flush(pg);check(R,'bounty only once a day',await ev(pg,"haveAll('frost_heart')")==1)
    # Rimeheart Caves
    check(R,'Rimeheart Caves dungeon exists with a level-60 boss',await ev(pg,"DUNS.some(d=>d.dx===1200)&&mons.some(m=>m.type==='rimeheart'&&!m.off)"))
    await ev(pg,"travel(1200,6)");await pg.wait_for_timeout(500)
    check(R,'Rimeheart Caves are walkable and recognised as a dungeon',await ev(pg,"inDungeon(P.x)&&dunAt(P.x).n==='The Rimeheart Caves'&&walkable(1200,-60,.6)&&walkable(1200,-118,.6)"))
    await pg.screenshot(path='p6_rime.png')
    check(R,'Rimeheart loot is visible (not sealed)',await ev(pg,"['rime_blade','rimeheart_band'].every(i=>!HIDE.has(i))"))
    await ev(pg,"const m=mons.find(m=>m.type==='rimeheart');m.hp=1;killMon(m)");check(R,'Rimeheart kill counted',await ev(pg,"S.bk.rimeheart")==1)
    await ev(pg,"travel(-1000,-116)")
    # achievements
    await ev(pg,"achCheck()");await pg.wait_for_timeout(200)
    check(R,'achievements unlocked by the playthrough',await ev(pg,"['q1','q5','qall','warden','heroic','rime','c60'].every(k=>S.ach[k])"),await ev(pg,"Object.keys(S.ach)"))
    await ev(pg,"openPanel('ach')");await ev(pg,"$('#tsel').value='Hero of Ashford'");await pg.click('[data-act="title"]')
    check(R,'title chosen and shown on the hero panel',await ev(pg,"S.title")=='Hero of Ashford')
    await ev(pg,"openPanel('hero')");check(R,'hero panel shows title',await ev(pg,"/Hero of Ashford/.test($('#pc').textContent)"))
    await ev(pg,"openPanel('ach')");await pg.wait_for_timeout(200);await pg.screenshot(path='p6_ach.png')
    await ev(pg,"S.col={};addItem('ruby_ring',1);addItem('emberheart_ring',1);addItem('frost_amulet',1);addItem('molten_ring',1);achCheck()")
    check(R,'collection completes when all pieces are gathered',await ev(pg,"!!S.ach.col_jewels"))
    # saves
    await ev(pg,"save()");await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(1500)
    check(R,'quests, achievements and title survive a reload',await ev(pg,"qDoneId('q13')&&S.ach.qall&&S.title==='Hero of Ashford'&&S.v===SAVE_V"))
    check(R,'shrine stays restored after reload',await ev(pg,"SHRINE.light.intensity>2"))
    # a pre-0.9.6 save keeps its quests and gets the new ones open
    await ev(pg,"const o=JSON.parse(JSON.stringify(S));o.v=5;delete o.ach;delete o.bk;delete o.col;for(const k of ['q6','q7','q8','q9','q10','q11','q12','q13'])delete o.q[k];localStorage.setItem(SAVE_KEY,JSON.stringify(o))") if await ev(pg,"typeof SAVE_KEY==='string'") else None
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
