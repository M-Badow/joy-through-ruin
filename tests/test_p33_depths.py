# v0.12.1 Phase 6 part 2: Copperback Depths (level 22-28) and the shared boss-mechanic table. Entrance level, three
# group bosses (safe beam during a cave-in, interruptible Overcharge, slam, the one lit lantern, collapse, adds,
# enrage), gear and materials, checkpoints, completion rewards, the rare lantern and achievements.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    d=json.loads(await ev(pg,"""JSON.stringify({dun:dunAt(1600).n,lfg:LFGD.find(x=>x[0]==='Copperback Depths'),st:!!inter.find(e=>e.id==='dun6'),
      all:[600,800,1000,1200,1400,1600].map(x=>dunAt(x).dx),boss:mons.filter(m=>m.x>1500&&m.x<1700&&m.d.boss).map(m=>[m.type,!!m.d.group]),kinds:[...new Set(mons.filter(m=>m.x>1500&&m.x<1700&&!m.d.boss).map(m=>m.type))].length,
      gear:['delver_pick','delver_staff','delver_bow','delver_mace','delver_knife','deepdelver_helm','haldric_seal'].every(k=>ITEMS[k]&&!HIDE.has(k)),rec:!!RECIPES.find(r=>r.id==='rustcore_bomb'&&r.lvl===26),
      door:walkable(62,-90,.6)&&walkable(62,-84,.6)})"""))
    check(R,'Copperback Depths is the sixth dungeon, in the dungeon finder at level 22, with a reachable door near the mines',d['dun']=='Copperback Depths' and d['lfg'][1]==22 and d['st'] and d['door'],d)
    check(R,'every dungeon is still found by its position',d['all']==[600,800,1000,1200,1400,1600],d)
    check(R,'three group bosses and three kinds of enemy',d['boss']==[['grizzlemaw',True],['rust_golem',True],['haldric',True]] and d['kinds']==3,d)
    check(R,'dungeon gear for every class and a rust-core recipe',d['gear'] and d['rec'],d)
    e=json.loads(await ev(pg,"(()=>{const st=inter.find(e=>e.id==='dun6');S.cx.warrior=XPT[15];st.act();const a=P.x;S.cx.warrior=XPT[30];st.act();return JSON.stringify({a,b:P.x})})()"))
    check(R,'level 22 is needed to enter; then you climb down',abs(e['a']-1600)>100 and abs(e['b']-1600)<1,e)
    await ev(pg,"window.__bmLog=[]")
    g=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='grizzlemaw');__bmLog.length=0;m.cast=2;groupMech(m);const safe=__bmLog.filter(x=>x[1]==='safe');
      const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.5;m.cast=1;groupMech(m);const adds=mons.filter(a=>a.add&&!a.dead).length-n0;m.hp=m.max;mons.filter(a=>a.add).forEach(a=>a.dead=true);
      return JSON.stringify({safe,adds,beams:DEPTH_BEAMS.map(([x,z])=>[1600+x,z])})})()"""))
    check(R,'Grizzlemaw: during a cave-in the only safe spot is under one support beam',len(g['safe'])==1 and [g['safe'][0][2],g['safe'][0][3]] in g['beams'],g)
    check(R,'Grizzlemaw calls three sappers below 55% health',g['adds']==3,g)
    r=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='rust_golem');__bmLog.length=0;m.cast=2;groupMech(m);const ch=m.chan;m.stun=1;bossMech(m,.1);const after=m.chan;m.stun=0;
      m.cast=2;m.mech=0;groupMech(m);for(let i=0;i<4;i++)bossMech(m,1);const blast=__bmLog.filter(x=>x[4]===30).length;__bmLog.length=0;m.chan=0;m.cast=3;groupMech(m);const slam=__bmLog.filter(x=>x[4]===8).length;
      return JSON.stringify({ch,after,blast,slam})})()"""))
    check(R,'the Rust Golem: Overcharge is interrupted by a stun, and blasts the hall if not',r['ch']==3.5 and r['after']==0 and r['blast']==1,r)
    check(R,'the Rust Golem slams around itself every fourth cast',r['slam']==1,r)
    h=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='haldric');__bmLog.length=0;m.cast=3;groupMech(m);const safe=__bmLog.filter(x=>x[1]==='safe');__bmLog.length=0;m.hp=m.max*.4;m.cast=1;groupMech(m);
      const col=__bmLog.filter(x=>x[4]===8.5).length;m.hp=m.max*.2;m.cast=0;groupMech(m);const enr=!!m.enr,mech=m.mech;m.hp=m.max;m.enr=false;return JSON.stringify({safe,col,enr,mech,lamps:DEPTH_LAMPS.map(([x,z])=>[1600+x,z])})})()"""))
    check(R,'Haldric\'s shade: the only safe light is one of the four lanterns',len(h['safe'])==1 and [h['safe'][0][2],h['safe'][0][3]] in h['lamps'],h)
    check(R,'below half health the floor collapses in the middle; below 30% he enrages and casts faster',h['col']==1 and h['enr'] and h['mech']==4.8,h)
    t=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='drowned_oracle');__bmLog.length=0;m.cast=3;groupMech(m);const n=mons.find(q=>q.type==='coralback');n.cast=2;groupMech(n);return JSON.stringify(__bmLog.map(x=>[x[0],x[1],x[4]]))})()"""))
    check(R,'the Sunken Temple bosses work the same on the shared table',['drowned_oracle','safe',3.2] in t and ['coralback','c',8.5] in t,t)
    k=json.loads(await ev(pg,"""(()=>{S.inv={};S.bank={};S.ibxL=[];const m=mons.find(q=>q.type==='rust_golem');P.x=1600;P.z=-125;bossDown(m);const cp=DCP&&[DCP.x,DCP.z];P.z=-150;wakeAfterDeath();
      const w=[Math.round(P.x),Math.round(P.z)];S.wk=null;S.gold=0;dunComplete(dunAt(1600),3,0);const g=S.gold;S.bk.haldric=1;S.inv.haldric_lantern=1;achCheck();
      return JSON.stringify({core:haveAll('rust_core'),cp,w,g,ach:['cd_clear','cd_party','cd_lantern'].map(a=>!!S.ach[a])})})()"""))
    check(R,'the Rust Golem drops rust cores; a checkpoint is set and used',k['core']>=2 and k['cp']==[1600,-120] and k['w']==[1600,-120],k)
    check(R,'first weekly clear pays 250 + 500 gold',k['g']==750,k)
    check(R,'three achievements (one for a group clear, one with the title the Lamplighter)',k['ach']==[True,True,True],k)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
