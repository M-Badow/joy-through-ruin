# v0.13.2 Phase 7 part 3: the group world-boss quest, the frozen choir puzzle, the Ashford buyer investigation, the
# Homecoming epilogue with lines that remember earlier choices, greetings that follow the story, lore notes and new cut-scenes.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def choose(pg,i):
  for _ in range(60):
    st=await ev(pg,"[!!DLG,DLG&&!!DLG.opts]")
    if not st[0]: return
    if st[1]: await ev(pg,f"dPick({i})");await flush(pg);return
    await ev(pg,"dNext(),dNext()");await pg.wait_for_timeout(20)
async def endcs(pg):
  await ev(pg,"if(CS)csEnd(true)");await pg.wait_for_timeout(100)
DONE="(id=>{S.q[id]={st:'done',step:99,p:0}})"
STEP="(id=>{const q=qById[id],st=qStep(q);inspectObj(QOBJ[st.obj])})"
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    a=json.loads(await ev(pg,"""JSON.stringify({n:QUESTS.length,cs:['q14_lamps','q19_bells','q30_choir','q32_home'].every(k=>typeof CUTS[k]==='function'),lore:LORE.length,
      reach:Object.entries(QOBJ).filter(([k])=>['scarred_oak','pillar_tall','pillar_mid','pillar_short','waygate_log','market_ledger','qm_crate'].includes(k)).map(([k,o])=>{let ok=false;for(let a=0;a<16&&!ok;a++)for(const r of [0,1,2,2.8]){const x=o.x+Math.cos(a*Math.PI/8)*r,z=o.z+Math.sin(a*Math.PI/8)*r;if(walkable(x,z,1.2)){ok=true;break}}return ok?'':k}).filter(Boolean),
      loreReach:LORE.filter(l=>{for(let a=0;a<16;a++)for(const r of [0,1,2,2.8])if(walkable(l.x+Math.cos(a*Math.PI/8)*r,l.z+Math.sin(a*Math.PI/8)*r,1.2))return false;return true}).map(l=>l.id)})"""))
    check(R,'32 quests, four new cut-scenes and six lore notes',a['n']==32 and a['cs'] and a['lore']==6,a)
    check(R,'every new quest object and lore note can be reached on foot',not a['reach'] and not a['loreReach'],a)
    # lore notes
    await ev(pg,"inter.find(e=>e.id==='lore_slate').act()");await flush(pg)
    l=json.loads(await ev(pg,"(()=>{openPanel('quests');const h=$('#pc').innerHTML;closePanel();return JSON.stringify({n:loreN(),cnt:/Lore found: <b>1<\\/b> \\/ 6/.test(h),list:h.includes('A child’s slate')&&h.includes('going to be a smith')})})()"))
    check(R,'reading a lore note records it, and the journal lists what you have found',l['n']==1 and l['cnt'] and l['list'],l)
    await ev(pg,"for(const x of LORE)loreRead(x);closeDlg();achCheck()")
    l=json.loads(await ev(pg,"JSON.stringify({n:loreN(),ach:!!S.ach.archivist})"))
    check(R,'finding all six earns the Archivist achievement',l['n']==6 and l['ach'],l)
    # greetings follow the story
    g=json.loads(await ev(pg,"(()=>{const r={a:qpGreet('maren')};"+DONE+"('q1');r.b=qpGreet('maren');"+DONE+"('q8');r.c=qpGreet('maren');talkTo('wren');r.w=DLG&&(DLG.lines[0].t||'');closeDlg();"+DONE+"('q3');talkTo('wren');r.w2=DLG&&(DLG.lines[0].t||'');closeDlg();return JSON.stringify(r)})()"))
    check(R,'greetings change as the story moves on (Maren after the hearths, then after the shrine; Wren after the lantern)',g['a'] is None and 'hearths' in g['b'] and 'shrine' in g['c'] and 'lantern' in (g['w2'] or '') and g['w']!=g['w2'],g)
    # q29: group world-boss quest
    await ev(pg,DONE+"('q4');S.cx.warrior=XPT[25];acceptQuest('q29')")
    await ev(pg,STEP+"('q29')");await flush(pg)
    w=json.loads(await ev(pg,"(()=>{const r={s1:S.q.q29.step,txt:stepText(qById.q29,qStep(qById.q29))};PARTY={id:'p1',leader:myId(),m:[{id:myId(),n:S.name},{id:'u2',n:'A'},{id:'u3',n:'B'}],roles:{},hx:0,raid:0,rc:null};noteParticipants({type:'thornmaw',d:{boss:1},x:-40},[myId(),'u2','u3']);qEvent('kill','thornmaw',1);r.s2=S.q.q29.step;return JSON.stringify(r)})()"))
    g0=await ev(pg,"S.gold")
    await ev(pg,"PARTY={id:'p1',leader:myId(),m:[{id:myId(),n:S.name},{id:'u2',n:'A'},{id:'u3',n:'B'}],roles:{},hx:0,raid:0,rc:null};travel(0,6);talkTo('aldous')");await flush(pg)
    x=json.loads(await ev(pg,f"(()=>{{const r={{st:S.q.q29.st,dg:S.gold-{g0},ring:have('heartwood_ring')}};PARTY={{id:null,leader:null,m:[],roles:{{}},hx:0,raid:0,rc:null}};return JSON.stringify(r)}})()"))
    check(R,'The Ancient in the Meadow: the oak, then Thornmaw (the world boss), counted by a kill',w['s1']==1 and 'world boss' in w['txt'] and w['s2']==2,w)
    check(R,'finishing it in a party of three pays the group bonus and the Heartwood ring',x['st']=='done' and x['dg']==1400 and x['ring']==1,x)
    # q30: the frozen choir, read from the pillar heights
    await ev(pg,DONE+"('q10');S.cx.warrior=XPT[40];acceptQuest('q30')")
    c=json.loads(await ev(pg,"(()=>{inspectObj(QOBJ.pillar_short);const t=DLG&&DLG.lines.map(l=>l[1]).join(' ');closeDlg();return JSON.stringify({t,lit:(S.q.q30.lit||[]).length})})()"))
    check(R,'The Frozen Choir: striking the youngest pillar first fails, and the hint points at the tallest',c['lit']==0 and 'does not begin there' in (c['t'] or '') and 'tallest' in (c['t'] or ''),c)
    for k in ['pillar_tall','pillar_mid','pillar_short']: await ev(pg,f"inspectObj(QOBJ.{k})");await flush(pg)
    cs=await ev(pg,"!!CS");await endcs(pg)
    await ev(pg,"talkTo('kaela')");await flush(pg)
    x=json.loads(await ev(pg,"JSON.stringify({st:S.q.q30.st,ring:have('frostsong_ring'),gr:qpGreet('kaela')})"))
    check(R,'the choir sings in a cut-scene, and Kaela gives the Frostsong ring',cs and x['st']=='done' and x['ring']==1 and 'choir' in (x['gr'] or ''),[cs,x])
    # q31: the Ashford buyer
    await ev(pg,DONE+"('q11');S.cx.warrior=XPT[46];acceptQuest('q31')")
    for _ in range(3): await ev(pg,STEP+"('q31')");await flush(pg)
    g0=await ev(pg,"S.gold");await ev(pg,"talkTo('ilsa')");await choose(pg,2)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q31.st,qc:S.qc.q31,dg:S.gold-{g0},seal:have('wardens_seal'),gr:qcGreet('ilsa')}})"))
    check(R,'The Ashford Buyer: three clues and naming Quartermaster Dunmore gives the Warden’s seal',x['st']=='done' and x['qc']=='dunmore' and x['dg']==2200 and x['seal']==1 and 'Dunmore' in (x['gr'] or ''),x)
    # q32: Homecoming remembers earlier choices
    await ev(pg,DONE+"('q13');S.cx.warrior=XPT[58];S.qc.q15='torvald';"+DONE+"('q15');acceptQuest('q32')")
    t=json.loads(await ev(pg,"(()=>{talkTo('torvald');const L=DLG.lines.map(l=>l[1]).join(' ');closeDlg();return JSON.stringify({L})})()"))
    check(R,'Homecoming: Torvald remembers being accused over the ledger',"You named me, once" in t['L'],t)
    await ev(pg,"talkTo('torvald')");await flush(pg)
    t=json.loads(await ev(pg,"(()=>{talkTo('ilsa');const L=DLG.lines.map(l=>l[1]).join(' ');closeDlg();return JSON.stringify({L})})()"))
    check(R,'Ilsa remembers that you found Dunmore',"Dunmore asked about you" in t['L'],t)
    for n in ['ilsa','wren','sela']: await ev(pg,f"talkTo('{n}')");await flush(pg)
    await ev(pg,"talkTo('maren')");await flush(pg)
    cs=await ev(pg,"!!CS");await endcs(pg);await flush(pg)
    x=json.loads(await ev(pg,"achCheck(),JSON.stringify({st:S.q.q32.st,sig:have('ember_sigil'),ach:!!S.ach.home,gr:qpGreet('maren')})"))
    check(R,'the homecoming ends at the shrine in a cut-scene: the Ember sigil and the Homecoming achievement',cs and x['st']=='done' and x['sig']==1 and x['ach'] and 'Ashford’s now' in (x['gr'] or ''),[cs,x])
    # the lamp riddle now ends in a cut-scene
    await ev(pg,"acceptQuest('q14')")
    for k in ['lamp_forge','lamp_loom','lamp_dock','lamp_shrine']: await ev(pg,f"inspectObj(QOBJ.{k})");await flush(pg)
    cs=await ev(pg,"!!CS&&CS.shots.length===2");await endcs(pg)
    check(R,'lighting the last lamp plays the lamps cut-scene',cs,cs)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
