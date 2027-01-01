# v0.13.1 Phase 7 part 2: six class quests (one per class, listed only for that class) and three profession quests
# (smithing, fishing, alchemy) whose rewards are lasting +10% experience bonuses.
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
DONE="(id=>{S.q[id]={st:'done',step:99,p:0}})"
CLS="(c=>{S.cls=c;S.cx[c]=XPT[15]})"
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    await ev(pg,CLS+"('warrior');"+DONE+"('q1');"+DONE+"('q2')")
    a=json.loads(await ev(pg,"""(()=>{openPanel('quests');const h=$('#pc').innerHTML;closePanel();const own={};for(const c in CLASSES){S.cls=c;own[c]=QUESTS.filter(q=>q.cat==='class'&&qVis(q)).map(q=>q.id)}S.cls='warrior';
      return JSON.stringify({n:QUESTS.length,cls:QUESTS.filter(q=>q.cat==='class').length,prof:QUESTS.filter(q=>q.cat==='profession').length,own,shield:h.includes('The Warden’s Shield'),ward:h.includes('The Unfinished Ward'),
       items:['wardens_aegis','runewright_staff','stag_bow','vigil_mace','quiet_dagger','barrow_staff'].map(i=>ITEMS[i]&&ITEMS[i].cls),gift:['wardens_aegis','stag_bow','barrow_staff'].every(giftOnly)})})()"""))
    check(R,'at least 28 quests: six class quests and three profession quests added',a['n']>=28 and a['cls']==6 and a['prof']==3,a)
    check(R,'each class sees exactly its own class quest',all(len(v)==1 for v in a['own'].values()) and len(set(x[0] for x in a['own'].values()))==6,a['own'])
    check(R,'the warrior’s journal lists The Warden’s Shield but not the mage’s quest',a['shield'] and not a['ward'],a)
    check(R,'each class quest rewards a quest-only item for that class',a['items']==['warrior','mage','ranger','priest','assassin','necromancer'] and a['gift'],a)
    k=json.loads(await ev(pg,"""(()=>{const r={mk:npcMark('pell')};talkTo('pell');r.opts=DLG&&DLG.lines.length?(DLG.lines[DLG.i||0].opt||[]).map(o=>o[0]):[];closeDlg();
      S.cls='assassin';S.cx.assassin=XPT[15];r.amk=npcMark('pell');talkTo('pell');r.offer=!!DLG&&DLG.lines.some(l=>/standing in shadows/.test(l[1]||l.t||''));closeDlg();S.cls='warrior';return JSON.stringify(r)})()"""))
    check(R,'Pell’s market is still offered to a warrior, and the assassin quest does not mark him for other classes',k['mk']=='s!' and 'Let me see what you are selling.' in k['opts'] and 'Do you need help with anything?' in k['opts'],k)
    check(R,'an assassin is offered A Quiet Word by Pell',k['amk']=='g!' and k['offer'],k)
    STEP="(id=>{const q=qById[id],st=qStep(q);inspectObj(QOBJ[st.obj])})"
    # warrior
    await ev(pg,"acceptQuest('q20')");await ev(pg,STEP+"('q20')");await flush(pg)
    await ev(pg,"addItem('iron_bar',3,true);talkTo('torvald')");await flush(pg)
    g0=await ev(pg,"S.gold");await ev(pg,"talkTo('ilsa')");await choose(pg,1)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q20.st,dg:S.gold-{g0},it:have('wardens_aegis'),bars:have('iron_bar'),gr:qcGreet('ilsa')}})"))
    check(R,'The Warden’s Shield: find the shield, Torvald mends it with 3 iron bars, carrying it pays gold and the aegis',x['st']=='done' and x['dg']==650 and x['it']==1 and x['bars']==0 and 'still carrying' in (x['gr'] or ''),x)
    # mage: ordered runes
    await ev(pg,CLS+"('mage');acceptQuest('q21')")
    m=json.loads(await ev(pg,"(()=>{inspectObj(QOBJ.rune_frost);const t=DLG&&DLG.lines.map(l=>l[1]).join(' ');closeDlg();return JSON.stringify({t,lit:(S.q.q21.lit||[]).length})})()"))
    check(R,'The Unfinished Ward: starting with the wrong rune fails with the ward’s own words',m['lit']==0 and 'does not start there' in (m['t'] or '') and 'Fire wakes it' in (m['t'] or ''),m)
    for k in ['rune_ember','rune_frost','rune_stone']: await ev(pg,f"inspectObj(QOBJ.{k})");await flush(pg)
    await ev(pg,"talkTo('maren')");await flush(pg)
    x=json.loads(await ev(pg,"JSON.stringify({st:S.q.q21.st,it:have('runewright_staff')})"))
    check(R,'waking the runes in order and reporting to Maren gives the Runewright staff',x['st']=='done' and x['it']==1,x)
    # ranger: tracks, the stag, a choice
    await ev(pg,CLS+"('ranger');acceptQuest('q22')")
    for k in ['track_a','track_b','track_c']: await ev(pg,f"inspectObj(QOBJ.{k})");await flush(pg)
    v=await ev(pg,"anim.forEach(f=>{try{f(0)}catch(e){}}),qobjNeeded('white_stag')&&scene.children.some(o=>o.isGroup&&o.visible&&Math.abs(o.position.x-(-116.5))<.1)")
    await ev(pg,STEP+"('q22')");await flush(pg)
    h0=await ev(pg,"S.sx.hunting");await ev(pg,"talkTo('wren')");await choose(pg,0)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q22.st,it:have('stag_bow'),dh:S.sx.hunting-{h0},gr:qcGreet('wren')}})"))
    check(R,'The White Stag: the stag appears at the end of the trail',v,v)
    check(R,'sparing the stag gives the White stag bow and Hunting experience, and Wren remembers',x['st']=='done' and x['it']==1 and x['dh']>=1200 and 'let it go' in (x['gr'] or ''),x)
    # priest: gather, vigil, three graves
    await ev(pg,CLS+"('priest');acceptQuest('q23');addItem('sunleaf',5,true);qCarry()")
    await ev(pg,STEP+"('q23')");await flush(pg)
    await ev(pg,"for(const p of qStep(qById.q23).pts){P.x=p.x;P.z=p.z;checkGoto()}travel(0,6);talkTo('aldous')");await flush(pg)
    x=json.loads(await ev(pg,"JSON.stringify({st:S.q.q23.st,it:have('vigil_mace')})"))
    check(R,'The Ember Vigil: sunleaf, the vigil and the three graves give the Vigil mace',x['st']=='done' and x['it']==1,x)
    # assassin
    await ev(pg,CLS+"('assassin');acceptQuest('q24')")
    for _ in range(2): await ev(pg,STEP+"('q24')");await flush(pg)
    a0=await ev(pg,"S.sx.assassination");await ev(pg,"talkTo('pell')");await choose(pg,1)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q24.st,it:have('quiet_dagger'),da:S.sx.assassination-{a0},gr:qcGreet('pell')}})"))
    check(R,'A Quiet Word: warning the apprentice gives the Quiet dagger and Assassination experience',x['st']=='done' and x['it']==1 and x['da']>=1500 and 'crates came back' in (x['gr'] or ''),x)
    # necromancer
    await ev(pg,CLS+"('necromancer');acceptQuest('q25');addItem('old_bone',3,true);qCarry()")
    await ev(pg,STEP+"('q25')");await flush(pg)
    s0=await ev(pg,"S.sx.summoning");await ev(pg,"talkTo('sela')");await choose(pg,1)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q25.st,it:have('barrow_staff'),ds:S.sx.summoning-{s0}}})"))
    check(R,'What the Dead Remember: binding the spirit gives the Barrow staff and Summoning experience',x['st']=='done' and x['it']==1 and x['ds']>=1500,x)
    # professions
    await ev(pg,CLS+"('warrior')")
    l=json.loads(await ev(pg,"JSON.stringify({ok:reqsMet(qById.q26),req:reqList(qById.q26).map(r=>r[0]).join('|')})"))
    check(R,'Torvald’s Masterwork needs Smithing 15',not l['ok'] and 'Smithing' in l['req'],l)
    await ev(pg,"S.sx.smithing=XPT[16];S.sx.fishing=XPT[16];S.sx.alchemy=XPT[16];acceptQuest('q26');qEvent('craft','iron_sword',1);addItem('iron_sword',1,true);talkTo('torvald')")
    await flush(pg)
    f=json.loads(await ev(pg,"""(()=>{const r={st:S.q.q26.st,flag:flag('forgemark'),sw:have('iron_sword')};const t=(sk)=>{const a=S.sx[sk];addXP('s',sk,100,true);return S.sx[sk]-a};
      r.on=t('smithing');S.flags.forgemark=0;r.off=t('smithing');S.flags.forgemark=1;return JSON.stringify(r)})()"""))
    check(R,'forging a sword for Torvald earns his mark: +10% Smithing experience for good',f['st']=='done' and f['flag'] and f['sw']==0 and abs(f['on']/f['off']-1.1)<1e-6,f)
    await ev(pg,"acceptQuest('q27');addItem('raw_trout',5,true);qCarry()");await ev(pg,STEP+"('q27')");await flush(pg)
    g0=await ev(pg,"S.gold");await ev(pg,"talkTo('pell')");await choose(pg,1)
    x=json.loads(await ev(pg,f"JSON.stringify({{st:S.q.q27.st,dg:S.gold-{g0},flag:flag('lakeking'),gr:qcGreet('pell')}})"))
    check(R,'letting the Old King go earns the Lake’s favour (+10% Fishing) instead of the 900 gold',x['st']=='done' and x['dg']==250 and x['flag'] and 'fortune' in (x['gr'] or ''),x)
    await ev(pg,"acceptQuest('q28');qEvent('craft','healing_draught',3);addItem('healing_draught',3,true);talkTo('maren')");await flush(pg)
    x=json.loads(await ev(pg,"JSON.stringify({st:S.q.q28.st,flag:flag('selawit'),hd:have('healing_draught')})"))
    check(R,'Fever in the Mill: three draughts to Maren earn Sela’s notes (+10% Alchemy)',x['st']=='done' and x['flag'] and x['hd']==0,x)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
