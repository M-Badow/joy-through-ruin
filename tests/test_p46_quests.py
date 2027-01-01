# v0.13.0 Phase 7 part 1: the quest framework (categories, recommended level and difficulty colours, recommended next quest,
# hidden quests, ordered puzzles, several-place exploration, decisions with consequences, group bonus) and quests q14-q19.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def choose(pg,i):
  """Read through the dialogue and pick option i at the first choice; then read to the end."""
  for _ in range(60):
    st=await ev(pg,"[!!DLG,DLG&&!!DLG.opts]")
    if not st[0]: return
    if st[1]: await ev(pg,f"dPick({i})");await flush(pg);return
    await ev(pg,"dNext(),dNext()");await pg.wait_for_timeout(20)
DONE="(id=>{S.q[id]={st:'done',step:99,p:0}})"
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    a=json.loads(await ev(pg,"""(()=>{openPanel('quests');const h=$('#pc').innerHTML;closePanel();return JSON.stringify({n:QUESTS.length,meta:QUESTS.every(q=>QCAT[q.cat]&&q.lvl>=1&&q.lvl<=60),
      cats:[...new Set(QUESTS.map(q=>q.cat))].sort(),bell:h.includes('The Seventh Bell'),types:h.includes('Every type')&&h.includes('Puzzle')&&h.includes('Investigation'),rec:(qRec()||{}).id,recBox:h.includes('Recommended next'),
      allRw:QUESTS.filter(q=>+q.id.slice(1)>=14).every(q=>(q.rw.g||0)>0&&Object.keys(q.rw.xp||{}).length>0)})})()"""))
    check(R,'at least 19 quests, each with a type and a recommended level',a['n']>=19 and a['meta'],a)
    check(R,'new quest types: puzzle, investigation, exploration, dungeon, side, hidden',set(['puzzle','investigation','exploration','dungeon','side','hidden','main'])<=set(a['cats']),a)
    check(R,'the journal has a type filter and a recommended next quest (Cold Hearths for a new character)',a['types'] and a['recBox'] and a['rec']=='q1',a)
    check(R,'a hidden quest is not listed before you find it',not a['bell'],a)
    check(R,'every new quest pays gold and experience',a['allRw'],a)
    d=json.loads(await ev(pg,"""(()=>{S.cx.warrior=XPT[10];const r=['q1','q15','q14','q17','q13'].map(id=>qDiff(qById[id])[0]);S.cx.warrior=XPT[20];r.push(qDiff(qById.q1)[0],qDiff(qById.q19)[0]);S.cx.warrior=XPT[10];return JSON.stringify(r)})()"""))
    check(R,'difficulty is shown against your level (trivial, easy, fair, very hard)',d==['Easy','Fair','Easy','Fair','Very hard','Trivial','Fair'],d)
    # ---- q14: ordered puzzle ----
    await ev(pg,DONE+"('q1')")
    await ev(pg,"travel(0,6);talkTo('aldous')");await flush(pg)
    s=json.loads(await ev(pg,"""(async()=>{const r={act:!!S.q.q14&&S.q.q14.st==='active'};checkGoto();const t0=Date.now();while(Date.now()-t0<40000&&qmarks.filter(m=>m.id.startsWith('lamp_')&&m.g.visible).length<4)await new Promise(x=>setTimeout(x,300));r.marks=['lamp_forge','lamp_loom','lamp_dock','lamp_shrine'].every(qobjNeeded);r.vis=qmarks.filter(m=>m.id.startsWith('lamp_')&&m.g.visible).length;
      r.txt=stepText(qById.q14,qStep(qById.q14));return JSON.stringify(r)})()"""))
    check(R,'Brother Aldous offers the Lamplighter’s Riddle after Cold Hearths; all four lamps are marked',s['act'] and s['marks'] and s['vis']==4 and '(0/4)' in s['txt'],s)
    w=json.loads(await ev(pg,"""(()=>{inspectObj(QOBJ.lamp_loom);const t=DLG&&DLG.lines.map(l=>l[1]).join(' ');closeDlg();const lit0=(S.q.q14.lit||[]).length;
      inspectObj(QOBJ.lamp_forge);closeDlg();inspectObj(QOBJ.lamp_loom);closeDlg();const lit2=S.q.q14.lit.length;anim.forEach(f=>{try{f(0)}catch(e){}});const fl=QLAMPS.filter(x=>x[1].visible).length;inspectObj(QOBJ.lamp_shrine);const t2=DLG&&DLG.lines.map(l=>l[1]).join(' ');closeDlg();
      return JSON.stringify({t,lit0,lit2,fl,t2,after:(S.q.q14.lit||[]).length,step:S.q.q14.step})})()"""))
    await ev(pg,"anim.forEach(f=>{try{f(0)}catch(e){}})")
    check(R,'lighting a lamp out of order fails and repeats the verse',w['lit0']==0 and 'not where the verse begins' in (w['t'] or '') and 'iron sings' in (w['t'] or ''),w)
    check(R,'two lamps in the right order stay lit (and show their flames); a wrong third puts them all out',w['lit2']==2 and w['fl']==2 and w['after']==0 and 'goes dark' in (w['t2'] or '') and w['step']==0,w)
    for k in ['lamp_forge','lamp_loom','lamp_dock','lamp_shrine']:
      await ev(pg,f"inspectObj(QOBJ.{k})");await flush(pg)
    await pg.wait_for_timeout(200);await ev(pg,"if(CS)csEnd(true)")   # the lamps cut-scene (v0.13.2)
    await ev(pg,"talkTo('aldous')");await flush(pg)
    q=json.loads(await ev(pg,"anim.forEach(f=>{try{f(0)}catch(e){}}),JSON.stringify({st:S.q.q14.st,ring:have('lamplighter_ring'),gift:giftOnly('lamplighter_ring'),fl:QLAMPS.filter(x=>x[1].visible).length})"))
    check(R,'lighting the lamps in order finishes the riddle: the Lamplighter’s ring (quest-only), lamps stay lit',q['st']=='done' and q['ring']==1 and q['gift'] and q['fl']==4,q)
    # ---- q15: investigation with a wrong accusation ----
    STEP="(id=>{const q=qById[id],st=qStep(q);inspectObj(QOBJ[st.obj])})"
    await ev(pg,"acceptQuest('q15')")
    for _ in range(3): await ev(pg,STEP+"('q15')");await flush(pg)
    m=json.loads(await ev(pg,"JSON.stringify({step:S.q.q15.step,mark:npcMark('maren'),g:S.gold})"))
    check(R,'three clues lead back to Maren, who asks who took the ledger',m['step']==3 and m['mark']=='g?',m)
    await ev(pg,"talkTo('maren')");await choose(pg,0)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q15.st,qc:S.qc.q15,dg:S.gold-{m['g']},brooch:have('maren_brooch'),gr:qcGreet('torvald')}})"))
    check(R,'accusing Torvald (wrong) ends the quest with a smaller reward and no brooch',x['st']=='done' and x['qc']=='torvald' and x['dg']==120 and x['brooch']==0,x)
    check(R,'Torvald remembers the accusation when you speak to him',x['gr'] and 'ledger' in x['gr'],x)
    await ev(pg,"delete S.q.q15;delete S.qc.q15;acceptQuest('q15')")
    for _ in range(3): await ev(pg,STEP+"('q15')");await flush(pg)
    g0=await ev(pg,"S.gold");await ev(pg,"talkTo('maren')");await choose(pg,2)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q15.st,dg:S.gold-{g0},brooch:have('maren_brooch'),gr:qcGreet('wren'),tg:qcGreet('torvald')}})"))
    check(R,'naming Old Wren (right) gives the full reward and Maren’s brooch; Wren is grateful, Torvald is not offended',x['st']=='done' and x['dg']==400 and x['brooch']==1 and 'kind' in (x['gr'] or '') and not x['tg'],x)
    # ---- q16: exploration and a decision ----
    await ev(pg,"S.cx.warrior=XPT[12];acceptQuest('q16')")
    v=json.loads(await ev(pg,"""(()=>{const r={a:stepText(qById.q16,qStep(qById.q16))};travel(-100,-60);const l=qLoc();r.loc=l&&l.n;const pts=qStep(qById.q16).pts;P.x=pts[0].x;P.z=pts[0].z;checkGoto();r.b=stepText(qById.q16,qStep(qById.q16));
      for(const p of pts.slice(1)){P.x=p.x;P.z=p.z;checkGoto()}r.step=S.q.q16.step;r.mark=npcMark('aldous');r.said=LOGH.some(l=>/Redcap waystone/.test(l));return JSON.stringify(r)})()"""))
    check(R,'Old Roads: the map points to the nearest waystone and counts them as you find them',v['a'].endswith('(0/4)') and v['loc']=='Wolf Run waystone' and v['b'].endswith('(1/4)'),v)
    check(R,'finding all four waystones (any order) sends you back to Aldous with the map',v['step']==1 and v['mark']=='g?' and v['said'],v)
    await ev(pg,"travel(0,6);talkTo('aldous')");await choose(pg,1)
    x=json.loads(await ev(pg,"JSON.stringify({st:S.q.q16.st,qc:S.qc.q16,ring:have('wayfarer_ring'),gift:giftOnly('wayfarer_ring'),gr:qcGreet('aldous'),rl:rewardList(qById.q16).join('|')})"))
    check(R,'keeping the map gives the Wayfarer’s ring (quest-only) and changes Aldous’s greeting',x['st']=='done' and x['qc']=='keep' and x['ring']==1 and x['gift'] and 'Maps are for using' in (x['gr'] or '') and 'Wayfarer' in x['rl'],x)
    # ---- q17: dungeon quest with a group bonus ----
    await ev(pg,DONE+"('q2');S.cx.warrior=XPT[12];acceptQuest('q17')")
    g=json.loads(await ev(pg,"""(()=>{travel(10,10);const l=qLoc();const r={loc:l&&l.n,at:l&&[Math.round(l.x),Math.round(l.z)]};const D=inter.find(e=>/^dun\\d+$/.test(e.id)&&e.name==='Goblin Underground');r.dun=D&&[Math.round(D.x),Math.round(D.z)];
      travel(2200,6);checkGoto();r.s1=S.q.q17.step;PARTY={id:'p1',leader:myId(),m:[{id:myId(),n:S.name},{id:'u2',n:'A'},{id:'u3',n:'B'}],roles:{},hx:0,raid:0,rc:null};noteParticipants({type:'gutrot',d:{boss:1},x:2200},[myId(),'u2']);r.g2=!!S.q.q17.groupKill;noteParticipants({type:'gutrot',d:{boss:1},x:2200},[myId(),'u2','u3']);r.g3=!!S.q.q17.groupKill;PARTY={id:null,leader:null,m:[],roles:{},hx:0,raid:0,rc:null};qEvent('kill','gutrot',1);r.s2=S.q.q17.step;travel(0,6);return JSON.stringify(r)})()"""))
    check(R,'Down the Goblin Hole points the map at the Goblin Underground gate, then counts entering and defeating Gutrot',g['dun'] and g['at']==g['dun'] and g['s1']==1 and g['s2']==2,g)
    check(R,'the group bonus needs three party members credited for the kill (v0.16.5)',not g['g2'] and g['g3'],g)
    g0=await ev(pg,"S.gold");c0=await ev(pg,"S.cx.warrior")
    await ev(pg,"PARTY={id:'p1',leader:myId(),m:[{id:myId(),n:S.name},{id:'u2',n:'A'},{id:'u3',n:'B'}],roles:{},hx:0,raid:0,rc:null};LOGH.length=0;talkTo('ilsa')");await flush(pg)
    x=json.loads(await ev(pg,f"(()=>{{const r={{st:S.q.q17.st,dg:S.gold-{g0},dx:S.cx.warrior-{c0},said:LOGH.some(l=>/Group bonus/.test(l))}};PARTY={{id:null,leader:null,m:[],roles:{{}},hx:0,raid:0,rc:null}};return JSON.stringify(r)}})()"))
    check(R,'finishing with a party of three adds the group bonus (+400 gold, +1,500 combat xp)',x['st']=='done' and x['dg']==1000 and x['dx']>=5500 and x['said'],x)
    # ---- q18: side quest with a consequence ----
    await ev(pg,"acceptQuest('q18')")
    y=json.loads(await ev(pg,"JSON.stringify({l:have('sela_letter'),mark:npcMark('wren'),q:qById.q18.steps[0].txt})"))
    check(R,'Sela hands you the letter when you accept, and Old Wren is marked',y['l']==1 and y['mark']=='g?',y)
    await ev(pg,"talkTo('wren')");await choose(pg,1)
    g0=await ev(pg,"S.gold")
    y=json.loads(await ev(pg,"(()=>{const r={l:have('sela_letter'),qc:S.qc.q18,step:S.q.q18.step};talkTo('sela');r.read=!!DLG&&DLG.lines.some(l=>/You read it/.test(l[1]||''));return JSON.stringify(r)})()"))
    await flush(pg)
    z=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q18.st,dg:S.gold-{g0},gs:qcGreet('sela'),gw:qcGreet('wren')}})"))
    check(R,'reading the letter first: Wren notices, the letter is delivered, and Sela knows',y['l']==0 and y['qc']=='read' and y['step']==1 and y['read'],y)
    check(R,'the read-letter ending pays less, and both remember it in their greetings',z['st']=='done' and z['dg']==150 and 'pair of eyes' in (z['gs'] or '') and 'Sela' in (z['gw'] or ''),z)
    # ---- q19: hidden quest ----
    h=json.loads(await ev(pg,"""(()=>{S.cx.warrior=XPT[12];const e=inter.find(x=>x.id==='bell_hid');const r={e:!!e,cond:e&&e.cond()};e.act();r.low=!!DLG&&DLG.lines.some(l=>/class level 18/.test(l[1]||''));closeDlg();r.act0=!!S.q.q19;S.cx.warrior=XPT[20];e.act();return JSON.stringify(r)})()"""))
    await flush(pg)
    h2=json.loads(await ev(pg,"(()=>{openPanel('quests');const r={act:!!S.q.q19&&S.q.q19.st==='active',listed:$('#pc').innerHTML.includes('The Seventh Bell'),cond:inter.find(x=>x.id==='bell_hid').cond()};closePanel();return JSON.stringify(r)})()"))
    check(R,'the cracked bell on the North Road starts a hidden quest (only once you are level 18)',h['e'] and h['cond'] and h['low'] and not h['act0'] and h2['act'] and not h2['cond'],[h,h2])
    check(R,'the hidden quest appears in the journal once found',h2['listed'],h2)
    for x_,z_ in [(110,-110),(84,-40),(-60,110)]:
      await ev(pg,f"P.x={x_};P.z={z_};checkGoto()")
    await ev(pg,"travel(-6,-60);inspectObj(QOBJ.bell_crack)");await flush(pg);await pg.wait_for_timeout(200);await ev(pg,"if(CS)csEnd(true)")
    f=json.loads(await ev(pg,"achCheck(),JSON.stringify({st:S.q.q19.st,p:have('bellringer_pendant'),bell:!!S.ach.bell,lore:!!S.ach.lore,ti:(ACH.find(a=>a[0]==='bell')||[])[4]})"))
    check(R,'ringing the bell after finding the three posts finishes it: Bellringer’s pendant and the Bellringer title',f['st']=='done' and f['p']==1 and f['bell'] and f['ti']=='the Bellringer',f)
    check(R,'the Loremaster achievement for a puzzle, an investigation and an exploration quest',f['lore'],f)
    c=json.loads(await ev(pg,"(()=>{QC='puzzle';openPanel('quests');const h=$('#pc').innerHTML;QC='all';closePanel();return JSON.stringify({lamp:h.includes('Lamplighter'),cold:h.includes('Cold Hearths'),lvl:/Level 6/.test(h)})})()"))
    check(R,'the type filter shows only that type of quest, with its level and difficulty',c['lamp'] and not c['cold'] and c['lvl'],c)
    sv=json.loads(await ev(pg,"(()=>{save();const o=JSON.parse(localStorage.getItem(KEY)||'{}');return JSON.stringify({qc:o.qc||null})})()"))
    check(R,'quest choices are kept in the save',sv['qc'] and sv['qc'].get('q15')=='wren' and sv['qc'].get('q18')=='read',sv)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
