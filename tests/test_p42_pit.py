# v0.12.7 Phase 6 part 8: the Ember Pit (wave survival) and working together, offline. Entrance, starting the trial, wave
# sizes and strength, clearing a wave (rewards, the next wave), the champion every fifth wave, falling ends the run, the
# best-wave record and achievements; the gathering and crafting bonuses beside a party member.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    e=json.loads(await ev(pg,"""(()=>{const st=inter.find(x=>x.id==='pit');S.cx.warrior=XPT[9];st.act();const a=P.x;S.cx.warrior=XPT[20];st.act();const D=dunAt(2800);
      return JSON.stringify({a,b:P.x,n:D.n,door:walkable(...PIT_DOOR,.6)&&walkable(...PIT_EXIT,.6),go:!!inter.find(x=>x.id==='pit_go')})})()"""))
    check(R,'the Ember Pit opens at level 10 from west Ashford, with a brazier to start the trial',e['n']=='The Ember Pit' and abs(e['a']-2800)>100 and e['b']==2800 and e['door'] and e['go'],e)
    w=json.loads(await ev(pg,"""(()=>{P.x=2800;P.z=-6;S.wvb=0;inter.find(x=>x.id==='pit_go').act();const ms=mons.filter(m=>m.wv&&!m.dead);
      return JSON.stringify({live:!!(WV&&WV.live),w:WV.w,n:ms.length,lvl:ms.map(m=>m.lvl),hp:ms.map(m=>m.max),bar:$('#wbbar').textContent})})()"""))
    check(R,'the brazier starts wave 1: four enemies at your level',w['live'] and w['w']==1 and w['n']==4 and set(w['lvl'])=={20},w)
    k=json.loads(await ev(pg,"""(async()=>{const g0=S.gold;for(const m of mons.filter(m=>m.wv&&!m.dead))killMon(m);await new Promise(r=>setTimeout(r,1500));const g1=S.gold-g0,best=S.wvb;
      WV.next=performance.now()-1;await new Promise(r=>setTimeout(r,1500));const ms=mons.filter(m=>m.wv&&!m.dead);return JSON.stringify({g1,best,w:WV.w,n:ms.length,hp:ms.length?Math.max(...ms.map(m=>m.max)):0})})()"""))
    check(R,'clearing a wave pays gold and sets the record; the next wave has one more enemy',k['g1']==25 and k['best']==1 and k['w']==2 and k['n']==5,k)
    c=json.loads(await ev(pg,"""(()=>{wvStart(5,20);const ms=mons.filter(m=>m.wv&&!m.dead);const ch=ms.filter(m=>m.type==='pit_champion');return JSON.stringify({n:ms.length,ch:ch.length,chhp:ch.length?ch[0].max:0,lvl:ch.length?ch[0].lvl:0})})()"""))
    check(R,'every fifth wave brings a pit champion (level +2, six times the health)',c['ch']==1 and c['lvl']==22 and c['chhp']>2000,c)
    d=json.loads(await ev(pg,"""(async()=>{WV.clr=4;S.wvb=4;LOGH.length=0;P.dead=true;await new Promise(r=>setTimeout(r,1500));const r={live:!!(WV&&WV.live),left:mons.filter(m=>m.wv).length,said:LOGH.some(l=>/You fell after clearing 4 waves/.test(l))};P.dead=false;P.hp=maxHP();
      S.wvb=30;achCheck();r.ach=['wv_10','wv_20','wv_30'].map(a=>!!S.ach[a]);r.title=(ACH.find(a=>a[0]==='wv_30')||[])[4];return JSON.stringify(r)})()"""))
    check(R,'falling ends the run and clears the pit',not d['live'] and d['left']==0 and d['said'],d)
    check(R,'Ember Pit achievements, one with the title the Undying',d['ach']==[True,True,True] and d['title']=='the Undying',d)
    t=json.loads(await ev(pg,"""(()=>{PARTY={id:'p1',leader:myId(),m:[{id:myId(),n:S.name},{id:'u2',n:'Friend'}],roles:{},hx:0,raid:0,rc:null};travel(10,10);
      const far=coopNear('g');COOP.u2={k:'g',x:P.x+3,z:P.z,t:performance.now()};const near=coopNear('g'),other=coopNear('c');COOP.u2.x=P.x+30;const tooFar=coopNear('g');
      COOP.u2={k:'c',x:P.x+2,z:P.z,t:performance.now()};S.tools.mortar='mortar';S.sx.alchemy=XPT[30];S.inv.ancient_bark=20;const x0=S.sx.alchemy;craft('bark_salve',5);const gain=S.sx.alchemy-x0;
      COOP.u2.t=performance.now()-10000;const x1=S.sx.alchemy;craft('bark_salve',5);const gain2=S.sx.alchemy-x1;achCheck();
      PARTY={id:null,leader:null,m:[],roles:{},hx:0,raid:0,rc:null};return JSON.stringify({far,near,other,tooFar,gain,gain2,ach:!!S.ach.coop_c})})()"""))
    check(R,'working together counts only a party member doing the same work within 12 m',not t['far'] and t['near'] and not t['other'] and not t['tooFar'],t)
    check(R,'crafting beside a party member gives 25% more crafting xp',t['gain']>t['gain2']*1.2 and t['ach'],t)
    src=json.loads(await ev(pg,"(buildSources(),JSON.stringify(['ruin_blade','kingsbane_bow','heartseed','cinderbane_staff','pit_token','crown_of_cinders','grimhorn_helm'].map(k=>(ISRC[k]||[''])[0])))"))
    check(R,'dungeon, raid, world-boss and guild-boss loot shows where it comes from (not "no longer obtainable")',all(x and 'no longer' not in x for x in src) and 'Ignar' in src[0] and 'Shattered King' in src[1],src)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
