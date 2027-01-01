# v0.12.2 Phase 6 part 3: Whisperpine Stronghold (level 42-48). Entrance level, three group bosses (Blade Whirl, the
# interruptible Rallying Howl, the one sunlit glade, roots in the middle, adds, enrage), gear and materials,
# checkpoints, completion rewards, the rare acorn and achievements.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    d=json.loads(await ev(pg,"""JSON.stringify({dun:dunAt(1800).n,lfg:LFGD.find(x=>x[0]==='Whisperpine Stronghold'),st:!!inter.find(e=>e.id==='dun7'),
      all:[600,800,1000,1200,1400,1600,1800].map(x=>dunAt(x).dx),boss:mons.filter(m=>m.x>1700&&m.x<1900&&m.d.boss).map(m=>[m.type,!!m.d.group]),kinds:[...new Set(mons.filter(m=>m.x>1700&&m.x<1900&&!m.d.boss).map(m=>m.type))].length,
      gear:['warden_blade','warden_staff','warden_bow','warden_mace','warden_fang','thornwood_helm','warden_band'].every(k=>ITEMS[k]&&!HIDE.has(k)),rec:!!RECIPES.find(r=>r.id==='resin_tonic'&&r.lvl===45),
      door:walkable(...WHIS_DOOR,.6)&&walkable(...WHIS_EXIT,.6),inner:[[1800,6],[1800,-56],[1800,-120],[1800,-176],[1785,-174]].every(([x,z])=>walkable(x,z,.6))})"""))
    check(R,'Whisperpine Stronghold is the seventh dungeon, in the finder at level 42, with a reachable gate in the forest',d['dun']=='Whisperpine Stronghold' and d['lfg'][1]==42 and d['st'] and d['door'] and d['inner'],d)
    check(R,'every dungeon is still found by its position',d['all']==[600,800,1000,1200,1400,1600,1800],d)
    check(R,'three group bosses and three kinds of enemy',d['boss']==[['thornwood',True],['gorrak',True],['pine_warden',True]] and d['kinds']==3,d)
    check(R,'dungeon gear for every class and a resin recipe',d['gear'] and d['rec'],d)
    e=json.loads(await ev(pg,"(()=>{const st=inter.find(e=>e.id==='dun7');S.cx.warrior=XPT[30];st.act();const a=P.x;S.cx.warrior=XPT[50];st.act();return JSON.stringify({a,b:P.x})})()"))
    check(R,'level 42 is needed to enter',abs(e['a']-1800)>100 and abs(e['b']-1800)<1,e)
    await ev(pg,"window.__bmLog=[]")
    t=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='thornwood');__bmLog.length=0;m.cast=2;groupMech(m);const whirl=__bmLog.filter(x=>x[4]===8.5).length;
      const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.45;m.cast=0;groupMech(m);const adds=mons.filter(a=>a.add&&!a.dead).length-n0;m.hp=m.max;mons.filter(a=>a.add).forEach(a=>a.dead=true);return JSON.stringify({whirl,adds})})()"""))
    check(R,'Thornwood: a Blade Whirl every third cast and three archers below half health',t=={'whirl':1,'adds':3},t)
    g=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='gorrak');__bmLog.length=0;m.cast=2;groupMech(m);const ch=m.chan;m.stun=1;bossMech(m,.1);const after=m.chan;m.stun=0;
      m.cast=2;m.mech=0;groupMech(m);for(let i=0;i<4;i++)bossMech(m,1);return JSON.stringify({ch,after,howl:__bmLog.filter(x=>x[4]===30).length})})()"""))
    check(R,'Gorrak: a stun interrupts the Rallying Howl; otherwise it hits the whole hall',g=={'ch':3.5,'after':0,'howl':1},g)
    w=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='pine_warden');__bmLog.length=0;m.cast=3;groupMech(m);const safe=__bmLog.filter(x=>x[1]==='safe');__bmLog.length=0;m.hp=m.max*.4;m.cast=1;groupMech(m);
      const roots=__bmLog.filter(x=>x[4]===9).length;m.hp=m.max*.2;m.cast=0;groupMech(m);const enr=!!m.enr;m.hp=m.max;m.enr=false;return JSON.stringify({safe,roots,enr,gl:WHIS_GLADES.map(([x,z])=>[1800+x,z])})})()"""))
    check(R,'the Pine Warden: Pinefall leaves one sunlit glade safe',len(w['safe'])==1 and [w['safe'][0][2],w['safe'][0][3]] in w['gl'],w)
    check(R,'roots burst up in the middle below half health; enrage below 30%',w['roots']==1 and w['enr'],w)
    k=json.loads(await ev(pg,"""(()=>{S.inv={};S.bank={};S.ibxL=[];const m=mons.find(q=>q.type==='thornwood');P.x=1800;P.z=-60;bossDown(m);const cp=DCP&&[DCP.x,DCP.z];P.z=-90;wakeAfterDeath();
      const w=[Math.round(P.x),Math.round(P.z)];S.wk=null;S.gold=0;dunComplete(dunAt(1800),3,0);const g=S.gold;S.bk.pine_warden=1;S.inv.warden_acorn=1;achCheck();
      return JSON.stringify({resin:haveAll('heartpine_resin'),cp,w,g,ach:['ws_clear','ws_party','ws_acorn'].map(a=>!!S.ach[a])})})()"""))
    check(R,'Thornwood drops resin; a checkpoint is set and used',k['resin']>=3 and k['cp']==[1800,-56] and k['w']==[1800,-56],k)
    check(R,'first weekly clear pays 500 + 1,000 gold',k['g']==1500,k)
    check(R,'three achievements (one for a group clear, one with the title the Pinewarden)',k['ach']==[True,True,True],k)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
