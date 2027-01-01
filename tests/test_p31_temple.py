# v0.12.0 Phase 6 (first part): the Sunken Temple. Entrance level, three group bosses with cooperative mechanics
# (move out, interrupt, stand on the dais, adds), dungeon gear and materials, checkpoints, completion rewards,
# weekly objectives and the new achievements.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    d=json.loads(await ev(pg,"""JSON.stringify({dun:DUNS[4]&&DUNS[4].n,at:dunAt(1400).n,lfg:LFGD.find(x=>x[0]==='Sunken Temple'),st:!!inter.find(e=>e.id==='dun5'),
      boss:mons.filter(m=>m.x>1300&&m.x<1500&&m.d.boss).map(m=>[m.type,!!m.d.group]),kinds:[...new Set(mons.filter(m=>m.x>1300&&m.x<1500&&!m.d.boss).map(m=>m.type))].length,
      gear:['tide_blade','tide_staff','tide_bow','tide_mace','tide_fang','tidecaller_helm','oracle_pearl'].every(k=>ITEMS[k]&&!HIDE.has(k)),rec:!!RECIPES.find(r=>r.id==='coral_amulet'&&r.lvl===36)})"""))
    check(R,'the Sunken Temple is the fifth dungeon and in the dungeon finder at level 32',d['dun']=='The Sunken Temple' and d['at']=='The Sunken Temple' and d['lfg'][1]==32 and d['st'],d)
    check(R,'three group bosses and three kinds of enemy',d['boss']==[['coralback',True],['nerith',True],['drowned_oracle',True]] and d['kinds']==3,d)
    check(R,'dungeon gear for every class and a coral recipe',d['gear'] and d['rec'],d)
    e=json.loads(await ev(pg,"(()=>{const st=inter.find(e=>e.id==='dun5');S.cx.warrior=XPT[20];st.act();const a=P.x;S.cx.warrior=XPT[40];st.act();return JSON.stringify({a,b:P.x,z:P.z})})()"))
    check(R,'level 32 is needed to enter; then the portal takes you in',abs(e['a']-1400)>100 and abs(e['b']-1400)<1,e)
    await ev(pg,"window.__bmLog=[]")
    # Coralback
    c=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='coralback');__bmLog.length=0;m.cast=2;groupMech(m);const slam=__bmLog.filter(x=>x[4]===8.5).length;
      const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.45;m.cast=0;groupMech(m);const adds=mons.filter(a=>a.add&&!a.dead).length-n0;m.hp=m.max;
      mons.filter(a=>a.add).forEach(a=>{a.dead=true});return JSON.stringify({slam,adds})})()"""))
    check(R,'Coralback: a Reef Slam around himself every third cast, and tide-crab adds below half health',c=={'slam':1,'adds':3},c)
    # Nerith: interruptible hymn
    n=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='nerith');__bmLog.length=0;m.cast=2;groupMech(m);const ch=m.chan;m.stun=1;bossMech(m,.1);const after=m.chan,b1=__bmLog.filter(x=>x[4]===30).length;m.stun=0;
      m.cast=2;m.mech=0;groupMech(m);for(let i=0;i<4;i++)bossMech(m,1);const b2=__bmLog.filter(x=>x[4]===30).length;return JSON.stringify({ch,after,b1,b2})})()"""))
    check(R,'Nerith: the Drowning Hymn is a 3.5 s cast; a stun interrupts it',n['ch']==3.5 and n['after']==0 and n['b1']==0,n)
    check(R,'an uninterrupted hymn crashes over the whole hall',n['b2']==1,n)
    # the Drowned Oracle
    o=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='drowned_oracle');__bmLog.length=0;m.cast=3;groupMech(m);const safe=__bmLog.filter(x=>x[1]==='safe');
      __bmLog.length=0;m.hp=m.max*.4;m.cast=1;groupMech(m);const eye=__bmLog.filter(x=>x[4]===9).length;m.hp=m.max*.25;m.cast=0;groupMech(m);const enr=!!m.enr;m.hp=m.max;m.enr=false;
      return JSON.stringify({safe,eye,enr,dais:TEMPLE_DAIS.map(([x,z])=>[1400+x,z])})})()"""))
    check(R,'the Oracle: Tidal Surge puts the only safe circle on one of the four daises',len(o['safe'])==1 and [o['safe'][0][2],o['safe'][0][3]] in o['dais'],o)
    check(R,'below half health the Eye of the Deep fills the centre; below 30% it enrages',o['eye']==1 and o['enr'],o)
    # loot, checkpoint, death
    k=json.loads(await ev(pg,"""(()=>{S.inv={};S.bank={};const m=mons.find(q=>q.type==='coralback');P.x=1400;P.z=-60;bossDown(m);const cp=DCP&&[DCP.x,DCP.z];P.x=1400;P.z=-100;wakeAfterDeath();const w=[Math.round(P.x),Math.round(P.z)];
      return JSON.stringify({coral:haveAll('coral_shard'),cp,w})})()"""))
    check(R,'Coralback drops coral shards for crafting',k['coral']>=3,k)
    check(R,'a checkpoint is set after a boss; dying wakes you there, not in Ashford',k['cp']==[1400,-56] and k['w']==[1400,-56],k)
    check(R,'outside a dungeon you still wake at the Ember Shrine',await ev(pg,"(()=>{travel(0,6);P.x=5;P.z=5;wakeAfterDeath();return Math.hypot(P.x,P.z-6)<2&&DCP===null})()"))
    # completion, weekly objective, group achievement
    w=json.loads(await ev(pg,"""(()=>{S.wk=null;S.wkN=0;S.gold=0;dunComplete(DUNS[4],3,0);const a=S.gold,wk=S.wk.done['The Sunken Temple'];dunComplete(DUNS[4],1,0);const b=S.gold-a;
      S.bk=S.bk||{};S.bk.drowned_oracle=1;achCheck();return JSON.stringify({a,b,wk,n:S.wkN,ach:[!!S.ach.st_clear,!!S.ach.st_party],coral:haveAll('coral_shard')})})()"""))
    check(R,'first clear this week: 350 completion gold plus a 700-gold weekly bonus',w['a']==1050 and w['wk']==1 and w['n']==1,w)
    check(R,'later clears that week pay the completion reward only',w['b']==350,w)
    check(R,'clearing with three or more players earns the group achievement',w['ach']==[True,True],w)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
