# v0.12.4 Phase 6 part 5: Heroic Cinder Hollow as a level 40-45 dungeon. Level gate, per-monster stats, group mechanics
# on the three bosses (Rockfall, the interruptible Venom Nova, the one glowing rune, collapse in the middle, adds, enrage),
# heroic gear, separate weekly and completion rewards, the rare mask and achievements. Normal mode is unchanged.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    n=json.loads(await ev(pg,"""(()=>{const w=mons.find(m=>m.type==='warden');const r={max:w.max,lvl:w.lvl,hx:w.hx||1};S.flags.heroic=1;S.cx.warrior=XPT[30];travel(0,6);heroicSet(true);
      r.low=!!S.heroic;S.heroic=true;r.want=wantHx();S.heroic=false;r.why=LFGD[0][6];return JSON.stringify(r)})()"""))
    check(R,'normal Cinder Hollow is unchanged (Ashen Warden level 30, 3,000 health)',n['max']==3000 and n['lvl']==30 and n['hx']==1,n)
    check(R,'Heroic needs level 40: refused at level 30, and an old Heroic setting is ignored below 40',not n['low'] and not n['want'],n)
    t=await ev(pg,"(()=>{const f=LFGF;LFGF={ds:{'Cinder Hollow':true},hx:1,roles:{dps:true}};LOGH.length=0;lfgJoin();LFGF=f;return LOGH.some(l=>/level 40 and up/.test(l))})()")
    check(R,'the dungeon finder refuses Heroic below level 40',t)
    h=json.loads(await ev(pg,"""(()=>{S.cx.warrior=XPT[45];heroicSet(true);const g=t=>mons.find(m=>m.type===t&&HOLLOW(m));
      return JSON.stringify({on:!!S.heroic,want:wantHx(),runes:HX_RUNES.visible,st:['bat','skeleton','wraith','gravelmaw','widow','warden'].map(k=>{const m=g(k);return[m.lvl,m.max,Math.round(m.d.dmg*m.hx)]}),
        out:mons.filter(m=>m.x<400).every(m=>(m.hx||1)===1)})})()"""))
    check(R,'Heroic at level 45: monsters are level 40 to 45 with their own health and damage',h['on'] and h['want'] and h['st']==[[40,520,40],[41,600,42],[42,640,44],[41,5200,44],[43,6400,47],[45,8800,52]],h)
    check(R,'the four ward runes appear only on Heroic, and overworld monsters are untouched',h['runes'] and h['out'],h)
    await ev(pg,"window.__bmLog=[]")
    gm=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='gravelmaw'&&HOLLOW(q));__bmLog.length=0;m.cast=2;m.mech=0;bossMech(m,.1);const fall=__bmLog.filter(x=>x[4]===8.5).length;
      const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.45;m.cast=0;m.mech=0;bossMech(m,.1);const ad=mons.filter(a=>a.add&&!a.dead);const adds=ad.length-n0,dm=ad.length?Math.round(ad[ad.length-1].d.dmg*ad[ad.length-1].hx):0;m.hp=m.max;mons.filter(a=>a.add).forEach(a=>a.dead=true);return JSON.stringify({fall,adds,dm})})()"""))
    check(R,'Heroic Gravelmaw: a Rockfall every third cast and three level 40 skeletons below half health',gm=={'fall':1,'adds':3,'dm':42},gm)
    wd=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='widow'&&HOLLOW(q));__bmLog.length=0;m.cast=2;m.mech=0;bossMech(m,.1);const ch=m.chan;m.stun=1;bossMech(m,.1);const after=m.chan;m.stun=0;
      m.cast=2;m.mech=0;bossMech(m,.1);for(let i=0;i<4;i++)bossMech(m,1);return JSON.stringify({ch,after,nova:__bmLog.filter(x=>x[4]===30).length})})()"""))
    check(R,'Heroic Mother Widow: a stun interrupts the Venom Nova; otherwise it hits the whole hall',wd=={'ch':3.5,'after':0,'nova':1},wd)
    w=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='warden'&&HOLLOW(q));__bmLog.length=0;m.cast=3;m.mech=0;bossMech(m,.1);const safe=__bmLog.filter(x=>x[1]==='safe');__bmLog.length=0;m.hp=m.max*.4;m.cast=1;m.mech=0;bossMech(m,.1);
      const mid=__bmLog.filter(x=>x[4]===9).length;m.hp=m.max*.2;m.cast=0;m.mech=0;bossMech(m,.1);const enr=!!m.enr;m.hp=m.max;m.enr=false;mons.filter(a=>a.add).forEach(a=>a.dead=true);return JSON.stringify({safe,mid,enr,gl:HOLLOW_RUNES.map(([x,z])=>[600+x,z])})})()"""))
    check(R,'Heroic Ashen Warden: Ashfall leaves one glowing rune safe',len(w['safe'])==1 and [w['safe'][0][2],w['safe'][0][3]] in w['gl'],w)
    check(R,'the middle of the hall cracks open below half health; enrage below 30%',w['mid']==1 and w['enr'],w)
    k=json.loads(await ev(pg,"""(()=>{S.inv={};S.bank={};S.ibxL=[];const has=p=>Object.keys(S.inv).filter(k=>k.split(/[#~:]/)[0]===p||k.startsWith(p)).length;const xp0=S.cx.warrior;
      const w=mons.find(q=>q.type==='warden'&&HOLLOW(q));P.x=600;P.z=-185;bossDown(w);rewardKill(w,true);const xp=S.cx.warrior-xp0;
      return JSON.stringify({blade:has('cinderbane_blade'),other:has('cinderbane_staff')+has('cinderbane_bow')+has('cinderbane_mace')+has('cinderbane_fang'),xp,hw:(S.bk.h_warden||0)>0,ember:haveAll('emberheart')})})()"""))
    check(R,'the Heroic Ashen Warden always drops a Cinderbane weapon for your class (and none for other classes)',k['blade']>=1 and k['other']==0,k)
    check(R,'Heroic kills give experience for their level (Ashen Warden about three times its Normal experience)',k['xp']>=3000 and k['hw'],k)
    c=json.loads(await ev(pg,"""(()=>{S.wk=null;S.gold=0;const e0=haveAll('emberheart');dunComplete(dunAt(600),3,1);const g1=S.gold,e1=haveAll('emberheart')-e0;S.gold=0;dunComplete(dunAt(600),1,0);const g2=S.gold;
      S.gold=0;dunComplete(dunAt(600),3,1);const g3=S.gold;S.bk.h_gravelmaw=1;S.bk.h_widow=1;S.inv.ashen_mask=1;achCheck();
      return JSON.stringify({g1,e1,g2,g3,ach:['hh_party','hh_all','hh_mask'].map(a=>!!S.ach[a]),title:(ACH.find(a=>a[0]==='hh_mask')||[])[4]})})()"""))
    check(R,'first weekly Heroic clear pays 450 + 900 gold and an emberheart; Normal has its own weekly clear',c['g1']==1350 and c['e1']>=1 and c['g2']==450 and c['g3']==450,c)
    check(R,'three Heroic achievements (one with the title the Unburnt)',c['ach']==[True,True,True] and c['title']=='the Unburnt',c)
    o=json.loads(await ev(pg,"""(()=>{travel(0,6);heroicSet(false);const w=mons.find(m=>m.type==='warden'&&HOLLOW(m));return JSON.stringify({max:w.max,lvl:w.lvl,hx:w.hx,runes:HX_RUNES.visible,
      rec:!!RECIPES.find(r=>r.id==='cinder_tonic'),gear:['magma_helm','widowsilk_pendant','cinderbane_blade','cinderbane_staff','cinderbane_bow','cinderbane_mace','cinderbane_fang'].every(k=>ITEMS[k]&&!HIDE.has(k))})})()"""))
    check(R,'switching back to Normal restores normal stats and hides the runes',o['max']==3000 and o['lvl']==30 and o['hx']==1 and not o['runes'],o)
    check(R,'heroic gear for every class and a cinder-tonic recipe',o['rec'] and o['gear'],o)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
