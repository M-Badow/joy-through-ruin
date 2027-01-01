# v0.12.4 Phase 6 part 5: the Goblin Underground (level 10, 3 players). Entrance level, three group bosses (Ground Pound,
# the interruptible Hex Storm, the one glowing nook, collapse in the middle, adds, enrage), gear and materials,
# checkpoints, completion rewards, the rare crown and achievements.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    d=json.loads(await ev(pg,"""JSON.stringify({dun:dunAt(2200).n,lfg:LFGD.find(x=>x[0]==='Goblin Underground'),st:!!inter.find(e=>e.id==='dun9'),
      all:[600,800,1000,1200,1400,1600,1800,2000,2200].map(x=>dunAt(x).dx),boss:mons.filter(m=>m.x>2100&&m.x<2300&&m.d.boss).map(m=>[m.type,!!m.d.group]),kinds:[...new Set(mons.filter(m=>m.x>2100&&m.x<2300&&!m.d.boss).map(m=>m.type))].length,
      gear:['gob_cleaver','gob_staff','gob_bow','gob_mace','gob_shiv','gob_cap','hex_charm','cog_bomb'].every(k=>ITEMS[k]&&!HIDE.has(k)),rec:!!RECIPES.find(r=>r.id==='cog_bomb'&&r.lvl===10),
      door:walkable(...GOB_DOOR,.6)&&walkable(...GOB_EXIT,.6),inner:[[2200,6],[2200,-56],[2200,-120],[2200,-176],[2185,-174]].every(([x,z])=>walkable(x,z,.6))})"""))
    check(R,'the Goblin Underground is the ninth dungeon, in the finder at level 10, with a reachable gate by the goblin lookout',d['dun']=='Goblin Underground' and d['lfg'][1]==10 and d['st'] and d['door'] and d['inner'],d)
    check(R,'every dungeon is still found by its position',d["all"]==[600,800,1000,1200,1400,1600,1800,2000,2200],d)
    check(R,'three group bosses and three kinds of enemy',d['boss']==[['skrag',True],['grizzik',True],['gutrot',True]] and d['kinds']==3,d)
    check(R,'dungeon gear for every class and a cogwork-bomb recipe',d['gear'] and d['rec'],d)
    e=json.loads(await ev(pg,"(()=>{const st=inter.find(e=>e.id==='dun9');S.cx.warrior=XPT[5];st.act();const a=P.x;S.cx.warrior=XPT[10];st.act();return JSON.stringify({a,b:P.x})})()"))
    check(R,'level 8 is needed to enter',abs(e['a']-2200)>100 and abs(e['b']-2200)<1,e)
    await ev(pg,"window.__bmLog=[]")
    t=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='skrag');__bmLog.length=0;m.cast=2;groupMech(m);const whirl=__bmLog.filter(x=>x[4]===7).length;
      const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.45;m.cast=0;groupMech(m);const adds=mons.filter(a=>a.add&&!a.dead).length-n0;m.hp=m.max;mons.filter(a=>a.add).forEach(a=>a.dead=true);return JSON.stringify({whirl,adds})})()"""))
    check(R,'Grubnose: a Ground Pound every third cast and two diggers below half health',t=={'whirl':1,'adds':2},t)
    g=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='grizzik');__bmLog.length=0;m.cast=2;groupMech(m);const ch=m.chan;m.stun=1;bossMech(m,.1);const after=m.chan;m.stun=0;
      m.cast=2;m.mech=0;groupMech(m);for(let i=0;i<5;i++)bossMech(m,1);return JSON.stringify({ch,after,howl:__bmLog.filter(x=>x[4]===30).length})})()"""))
    check(R,'Grizzik: a stun interrupts the Hex Storm; otherwise it hits the whole hall',g=={'ch':4,'after':0,'howl':1},g)
    w=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='gutrot');__bmLog.length=0;m.cast=3;groupMech(m);const safe=__bmLog.filter(x=>x[1]==='safe');__bmLog.length=0;m.hp=m.max*.4;m.cast=1;groupMech(m);
      const roots=__bmLog.filter(x=>x[4]===8).length;m.hp=m.max*.2;m.cast=0;groupMech(m);const enr=!!m.enr;m.hp=m.max;m.enr=false;return JSON.stringify({safe,roots,enr,gl:GOB_NOOKS.map(([x,z])=>[2200+x,z])})})()"""))
    check(R,'Gutrot: the powder kegs leave one glowing nook safe',len(w['safe'])==1 and [w['safe'][0][2],w['safe'][0][3]] in w['gl'],w)
    check(R,'the middle erupts below half health; enrage below 30%',w['roots']==1 and w['enr'],w)
    k=json.loads(await ev(pg,"""(()=>{S.inv={};S.bank={};S.ibxL=[];const m=mons.find(q=>q.type==='skrag');P.x=2200;P.z=-60;bossDown(m);const cp=DCP&&[DCP.x,DCP.z];P.z=-90;wakeAfterDeath();
      const w=[Math.round(P.x),Math.round(P.z)];S.wk=null;S.gold=0;dunComplete(dunAt(2200),3,0);const g=S.gold;S.bk.gutrot=1;S.inv.gilded_goblin_crown=1;achCheck();
      return JSON.stringify({resin:haveAll('goblin_cog'),cp,w,g,ach:['gu_clear','gu_party','gu_crown'].map(a=>!!S.ach[a])})})()"""))
    check(R,'Grubnose drops cogwork; a checkpoint is set and used',k['resin']>=3 and k['cp']==[2200,-56] and k['w']==[2200,-56],k)
    check(R,'first weekly clear pays 90 + 180 gold',k['g']==270,k)
    check(R,'three achievements (one for a group clear, one with the title the Goblin King)',k['ach']==[True,True,True],k)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
