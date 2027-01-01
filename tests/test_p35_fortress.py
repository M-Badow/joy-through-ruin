# v0.12.3 Phase 6 part 4: Emberfall Fortress (level 58-60). Entrance level, three group bosses (Molten Slam, the
# interruptible Cinderstorm, the one glowing ward, eruption in the middle, adds, enrage), gear and materials,
# checkpoints, completion rewards, the rare crown and achievements.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    d=json.loads(await ev(pg,"""JSON.stringify({dun:dunAt(2000).n,lfg:LFGD.find(x=>x[0]==='Emberfall Fortress'),st:!!inter.find(e=>e.id==='dun8'),
      all:[600,800,1000,1200,1400,1600,1800,2000,2200].map(x=>dunAt(x).dx),boss:mons.filter(m=>m.x>1900&&m.x<2100&&m.d.boss).map(m=>[m.type,!!m.d.group]),kinds:[...new Set(mons.filter(m=>m.x>1900&&m.x<2100&&!m.d.boss).map(m=>m.type))].length,
      gear:['ruin_blade','ruin_staff','ruin_bow','ruin_mace','ruin_fang','ruin_helm','ruin_signet'].every(k=>ITEMS[k]&&!HIDE.has(k)),rec:!!RECIPES.find(r=>r.id==='rune_cinder'&&r.lvl===60),
      door:walkable(...EMBER_DOOR,.6)&&walkable(...EMBER_EXIT,.6),inner:[[2000,6],[2000,-56],[2000,-120],[2000,-176],[1985,-174]].every(([x,z])=>walkable(x,z,.6))})"""))
    check(R,'Emberfall Fortress is the eighth dungeon, in the finder at level 58, with a reachable gate in the Outlands',d['dun']=='Emberfall Fortress' and d['lfg'][1]==58 and d['st'] and d['door'] and d['inner'],d)
    check(R,'every dungeon is still found by its position',d["all"]==[600,800,1000,1200,1400,1600,1800,2000,2200],d)
    check(R,'three group bosses and three kinds of enemy',d['boss']==[['kael',True],['seraphine',True],['ignar',True]] and d['kinds']==3,d)
    check(R,'dungeon gear for every class and a cinder-rune recipe',d['gear'] and d['rec'],d)
    e=json.loads(await ev(pg,"(()=>{const st=inter.find(e=>e.id==='dun8');S.cx.warrior=XPT[50];st.act();const a=P.x;S.cx.warrior=XPT[60];st.act();return JSON.stringify({a,b:P.x})})()"))
    check(R,'level 58 is needed to enter',abs(e['a']-2000)>100 and abs(e['b']-2000)<1,e)
    await ev(pg,"window.__bmLog=[]")
    t=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='kael');__bmLog.length=0;m.cast=2;groupMech(m);const whirl=__bmLog.filter(x=>x[4]===9).length;
      const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.45;m.cast=0;groupMech(m);const adds=mons.filter(a=>a.add&&!a.dead).length-n0;m.hp=m.max;mons.filter(a=>a.add).forEach(a=>a.dead=true);return JSON.stringify({whirl,adds})})()"""))
    check(R,'Kael: a Molten Slam every third cast and three ember imps below half health',t=={'whirl':1,'adds':3},t)
    g=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='seraphine');__bmLog.length=0;m.cast=2;groupMech(m);const ch=m.chan;m.stun=1;bossMech(m,.1);const after=m.chan;m.stun=0;
      m.cast=2;m.mech=0;groupMech(m);for(let i=0;i<4;i++)bossMech(m,1);return JSON.stringify({ch,after,howl:__bmLog.filter(x=>x[4]===30).length})})()"""))
    check(R,'Seraphine: a stun interrupts the Cinderstorm; otherwise it hits the whole hall',g=={'ch':3.5,'after':0,'howl':1},g)
    w=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='ignar');__bmLog.length=0;m.cast=3;groupMech(m);const safe=__bmLog.filter(x=>x[1]==='safe');__bmLog.length=0;m.hp=m.max*.4;m.cast=1;groupMech(m);
      const roots=__bmLog.filter(x=>x[4]===9.5).length;m.hp=m.max*.2;m.cast=0;groupMech(m);const enr=!!m.enr;m.hp=m.max;m.enr=false;return JSON.stringify({safe,roots,enr,gl:EMBER_WARDS.map(([x,z])=>[2000+x,z])})})()"""))
    check(R,'Ignar: Firefall leaves one glowing ward safe',len(w['safe'])==1 and [w['safe'][0][2],w['safe'][0][3]] in w['gl'],w)
    check(R,'the middle erupts below half health; enrage below 30%',w['roots']==1 and w['enr'],w)
    k=json.loads(await ev(pg,"""(()=>{S.inv={};S.bank={};S.ibxL=[];const m=mons.find(q=>q.type==='kael');P.x=2000;P.z=-60;bossDown(m);const cp=DCP&&[DCP.x,DCP.z];P.z=-90;wakeAfterDeath();
      const w=[Math.round(P.x),Math.round(P.z)];S.wk=null;S.gold=0;dunComplete(dunAt(2000),3,0);const g=S.gold;S.bk.ignar=1;S.inv.crown_of_cinders=1;achCheck();
      return JSON.stringify({resin:haveAll('ember_heartstone'),cp,w,g,ach:['ef_clear','ef_party','ef_crown'].map(a=>!!S.ach[a])})})()"""))
    check(R,'Kael drops heartstones; a checkpoint is set and used',k['resin']>=3 and k['cp']==[2000,-56] and k['w']==[2000,-56],k)
    check(R,'first weekly clear pays 900 + 1,800 gold',k['g']==2700,k)
    check(R,'three achievements (one for a group clear, one with the title the Ruinbreaker)',k['ach']==[True,True,True],k)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
