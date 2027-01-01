# v0.12.5 Phase 6 part 6: the Shattered Crown raid (level 60, 10 players). Entrance, gates between the four halls, the four
# bosses' mechanics (spread marks, soak circles, interrupts, safe pillar, collapsing floor, two waves of adds, enrage),
# the weekly loot lockout, rewards, achievements and the raid layout of the party frames.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    d=json.loads(await ev(pg,"""(()=>{const st=inter.find(e=>e.id==='dun10');S.cx.warrior=XPT[59];st.act();const a=P.x;S.cx.warrior=XPT[60];st.act();
      const D=dunAt(2400);return JSON.stringify({n:D.n,a,b:P.x,z:P.z,door:walkable(...RAID_DOOR,.6)&&walkable(...RAID_EXIT,.6),cp:D.cp,
        g1:walkable(2400,-107,.6),bosses:mons.filter(m=>m.x>2300&&m.x<2500&&m.d.boss).map(m=>[m.type,!!m.d.raid,m.max])})})()"""))
    check(R,'the Shattered Crown is the tenth dungeon; level 60 is needed to enter',d['n']=='The Shattered Crown' and abs(d['a']-2400)>100 and d['b']==2400 and d['door'],d)
    check(R,'four raid bosses: Vorn, Lady Morwen, Gorvath and the Shattered King',d['bosses']==[['vorn',True,42000],['morwen',True,46000],['gorvath',True,52000],['shattered_king',True,80000]],d)
    check(R,'the hall after Vorn is closed by a gate, and there are five checkpoints',not d['g1'] and len(d['cp'])==5,d)
    await ev(pg,"window.__bmLog=[];window.__soakLog=[]")
    v=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='vorn');P.x=2400;P.z=-60;__bmLog.length=0;m.cast=2;m.mech=0;bossMech(m,.1);const quake=__bmLog.filter(x=>x[4]===10).length;__bmLog.length=0;m.cast=3;m.mech=0;bossMech(m,.1);const burst=__bmLog.filter(x=>x[4]===6).length;
      const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.45;m.cast=0;m.mech=0;bossMech(m,.1);const adds=mons.filter(a=>a.add&&!a.dead).length-n0;m.hp=m.max;mons.filter(a=>a.add).forEach(a=>a.dead=true);
      bossDown(m);return JSON.stringify({quake,burst,adds,open:walkable(2400,-107,.6)})})()"""))
    check(R,'Vorn: a Shard Quake every third cast, a Shard Burst mark on every player, four sentinels below half health',v['quake']==1 and v['burst']==1 and v['adds']==4,v)
    check(R,'defeating Vorn opens the gate to the next hall',v['open'],v)
    mw=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='morwen');P.x=2400;P.z=-140;__bmLog.length=0;m.cast=2;m.mech=0;bossMech(m,.1);const ch=m.chan;m.stun=1;bossMech(m,.1);const after=m.chan;m.stun=0;
      __bmLog.length=0;m.cast=3;m.mech=0;bossMech(m,.1);const sk=__bmLog.filter(x=>x[1]==='soak');return JSON.stringify({ch,after,sk})})()"""))
    check(R,'Lady Morwen: a stun interrupts the Crownless Lament',mw['ch']==3.5 and mw['after']==0,mw)
    check(R,'Lady Morwen hurls a Grief Shard: a purple soak circle',len(mw['sk'])==1 and mw['sk'][0][4]==4.5,mw)
    sk=json.loads(await ev(pg,"""(async()=>{const wl=n=>new Promise(r=>{const t0=Date.now();(function w(){if(__soakLog.length>=n||Date.now()-t0>60000)r();else setTimeout(w,250)})()});__soakLog.length=0;P.dead=false;P.x=2400;P.z=-140;P.hp=maxHP();const H=[];const oh=hurtPlayer;hurtPlayer=(d,...r)=>{H.push(Math.round(d))};
      soakZone(2400,-140,4,.6,1000,1,500);await wl(1);await new Promise(r=>setTimeout(r,1500));P.hp=maxHP();P.dead=false;P.x=2400;P.z=-140;soakZone(2400,-140,4,.6,1000,3,400);await wl(2);await new Promise(r=>setTimeout(r,1500));hurtPlayer=oh;P.hp=maxHP();
      return JSON.stringify({log:__soakLog,H})})()"""))
    check(R,'a soak circle with enough players splits its damage; with too few, everyone nearby is hurt',sk['log']==[[1,1,True],[1,3,True]] and 1000 in sk['H'] and 400 in sk['H'],sk)
    g=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='gorvath');P.x=2400;P.z=-228;__bmLog.length=0;m.cast=3;m.mech=0;bossMech(m,.1);const safe=__bmLog.filter(x=>x[1]==='safe');__bmLog.length=0;m.hp=m.max*.4;m.cast=1;m.mech=0;bossMech(m,.1);
      const mid=__bmLog.filter(x=>x[4]===10).length;m.hp=m.max*.2;m.cast=0;m.mech=0;bossMech(m,.1);const enr=!!m.enr;m.hp=m.max;m.enr=false;mons.filter(a=>a.add).forEach(a=>a.dead=true);return JSON.stringify({safe,mid,enr,gl:RAID_PILLARS.map(([x,z])=>[2400+x,z])})})()"""))
    check(R,'Gorvath: the vault comes down except at one glowing pillar',len(g['safe'])==1 and [g['safe'][0][2],g['safe'][0][3]] in g['gl'],g)
    check(R,'Gorvath: the middle caves in below half health; enrage below 30%',g['mid']==1 and g['enr'],g)
    k=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='shattered_king');P.x=2400;P.z=-318;__bmLog.length=0;m.cast=2;m.mech=0;bossMech(m,.1);const fall=__bmLog.filter(x=>x[4]===10).length;m.cast=3;m.mech=0;bossMech(m,.1);const ch=m.chan;m.chan=0;
      __bmLog.length=0;m.cast=4;m.mech=0;bossMech(m,.1);const sk=__bmLog.filter(x=>x[1]==='soak').length;const n0=mons.filter(a=>a.add&&!a.dead).length;m.hp=m.max*.6;m.cast=0;m.mech=0;bossMech(m,.1);const w1=mons.filter(a=>a.add&&!a.dead).length-n0;
      m.hp=m.max*.3;m.cast=0;m.mech=0;bossMech(m,.1);const w2=mons.filter(a=>a.add&&!a.dead).length-n0-w1;m.hp=m.max*.2;m.cast=0;m.mech=0;bossMech(m,.1);const enr=!!m.enr;m.hp=m.max;m.enr=false;m.addsDone=0;m.addsDone2=0;mons.filter(a=>a.add).forEach(a=>a.dead=true);
      return JSON.stringify({fall,ch,sk,w1,w2,enr})})()"""))
    check(R,'the Shattered King: Kingsfall, an interruptible Crown of Ruin and a gold soak circle',k['fall']==1 and k['ch']==3 and k['sk']==1,k)
    check(R,'the Shattered King: two waves of adds (below 66% and 33%) and an enrage below 25%',k['w1']==4 and k['w2']==4 and k['enr'],k)
    l=json.loads(await ev(pg,"""(()=>{S.inv={};S.bank={};S.ibxL=[];S.rlk=null;const m=mons.find(q=>q.type==='shattered_king');P.x=2400;P.z=-318;bossDown(m);const a=haveAll('crown_shard');const lk=rlocked(m);
      LOGH.length=0;bossDown(m);const b=haveAll('crown_shard');const said=LOGH.some(x=>/once a week/.test(x));const old=S.rlk.w;S.rlk.w=old-1;const c=rlocked(m);S.rlk.w=old;return JSON.stringify({a,b,lk,said,c})})()"""))
    check(R,'raid loot once a week: the second kill in the same week gives no loot, and the lock ends with the week',l['a']==4 and l['b']==4 and l['lk'] and l['said'] and not l['c'],l)
    c=json.loads(await ev(pg,"""(()=>{S.wk=null;S.gold=0;const s0=haveAll('crown_shard');dunComplete(dunAt(2400),10,0);const g=S.gold,sh=haveAll('crown_shard')-s0;S.bk.shattered_king=1;S.inv.shattered_crown=1;achCheck();
      return JSON.stringify({g,sh,ach:['sc_clear','sc_raid','sc_crown'].map(a=>!!S.ach[a]),title:(ACH.find(a=>a[0]==='sc_crown')||[])[4],rec:!!RECIPES.find(r=>r.id==='rune_crown'&&r.lvl===60),
        gear:['crownshard_plate','morwen_veil','unbroken_band','kingsbane_blade','kingsbane_staff','kingsbane_bow','kingsbane_mace','kingsbane_fang','rune_crown'].every(k=>ITEMS[k]&&!HIDE.has(k))})})()"""))
    check(R,'first weekly clear pays 1,500 + 3,000 gold and crown shards',c['g']==4500 and c['sh']==3,c)
    check(R,'three raid achievements (one with the title the Kingbreaker)',c['ach']==[True,True,True] and c['title']=='the Kingbreaker',c)
    check(R,'raid gear for every class and a crown-rune recipe',c['rec'] and c['gear'],c)
    f=json.loads(await ev(pg,"""(()=>{PARTY={id:'p1',leader:myId(),m:[{id:myId(),n:S.name}].concat(Array.from({length:9},(_,i)=>({id:'u'+i,n:'Raider'+i}))),roles:{},hx:0,raid:1,rc:null};partyUI();const el=$('#party');
      const r={raid:el.classList.contains('raid'),head:el.querySelector('.ph span').textContent,n:el.querySelectorAll('.pm').length,w:Math.round(el.getBoundingClientRect().width)};PARTY={id:null,leader:null,m:[],roles:{},hx:0,raid:0,rc:null};partyUI();return JSON.stringify(r)})()"""))
    check(R,'a raid shows ten compact frames in two columns',f['raid'] and f['head'].startswith('Raid 10/10') and f['n']==10 and f['w']>=300,f)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
