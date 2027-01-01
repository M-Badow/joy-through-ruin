# v0.12.6 Phase 6 part 7: world bosses and the guild boss, offline. The schedule (asleep, the 10-minute warning, awake), the
# banner, boss mechanics (only this player is targeted, nothing is relayed), loot once a day, the next window, achievements;
# the Guild Proving Grounds entrance and Grimhorn's mechanics and weekly loot.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    at="(b,ms)=>{SRVDT=wbStart(b,wbCycle(b))+ms-Date.now()}"   # put the clock ms after the start of this boss's current window
    w=json.loads(await ev(pg,f"""(()=>{{const at={at};S.cx.warrior=XPT[30];LOGH.length=0;WBOSS.thornmaw.soon=null;at('thornmaw',WB_EVERY-5*60000);wbTick();const soon={{dead:WBM.thornmaw.dead,bar:$('#wbbar').textContent,said:LOGH.some(l=>/Thornmaw the Ancient awakens in 5 minutes/.test(l))}};
      WBOSS.thornmaw.ann=null;at('thornmaw',60000);wbTick();const q=WBM.thornmaw;const up={{dead:q.dead,vis:q.g.visible,hp:q.hp,bar:$('#wbbar').textContent,said:LOGH.some(l=>/Thornmaw the Ancient has awoken in the meadow north of Ashford/.test(l))}};
      at('thornmaw',WB_UP+60000);wbTick();const after=WBM.thornmaw.dead;return JSON.stringify({{soon,up,after}})}})()"""))
    check(R,'ten minutes before its window the world boss is asleep, with a warning in chat and the banner',w['soon']['dead'] and 'awakens in 5 min' in w['soon']['bar'] and w['soon']['said'],w)
    check(R,'in its window Thornmaw is awake, at full health, announced and shown in the banner',not w['up']['dead'] and w['up']['vis'] and w['up']['hp']==40000 and 'is awake in the meadow north of Ashford · 100%' in w['up']['bar'] and w['up']['said'],w)
    check(R,'after 40 minutes the world boss goes back to sleep',w['after'],w)
    await ev(pg,"window.__bmLog=[]")
    m=json.loads(await ev(pg,f"""(()=>{{const at={at};at('thornmaw',60000);wbTick();const q=WBM.thornmaw;P.x=q.x;P.z=q.z+6;MPL.fake={{g:{{}},dead:false,x:q.x+2,z:q.z+2}};const T=bossTargets(q).length;delete MPL.fake;
      __bmLog.length=0;q.cast=2;q.mech=0;bossMech(q,.1);const big=__bmLog.filter(x=>x[4]===9).length;const n0=mons.filter(a=>a.add&&!a.dead).length;q.hp=q.max*.45;q.cast=0;q.mech=0;bossMech(q,.1);const adds=mons.filter(a=>a.add&&!a.dead).length-n0;
      q.hp=q.max;q.addsDone=0;mons.filter(a=>a.add).forEach(a=>a.dead=true);
      at('vaelzhar',60000);wbTick();const v=WBM.vaelzhar;__bmLog.length=0;v.cast=2;v.mech=0;bossMech(v,.1);const clap=__bmLog.filter(x=>x[4]===11).length;__bmLog.length=0;v.cast=3;v.mech=0;bossMech(v,.1);const sp=__bmLog.filter(x=>x[4]===6).length;
      return JSON.stringify({{T,big,adds,clap,sp,vup:!v.dead,vhp:v.max}})}})()"""))
    check(R,'a world boss in each game targets only that game\'s player',m['T']==1,m)
    check(R,'Thornmaw: root slam every third cast and three saplings below half health',m['big']==1 and m['adds']==3,m)
    check(R,'Vael\'zhar (Outlands, an hour later): Thunderclap and a Static Charge mark',m['vup'] and m['vhp']==150000 and m['clap']==1 and m['sp']==1,m)
    # start this check at 06:00 UTC, so the next window (two hours on) is still the same day whatever the real time is
    k=json.loads(await ev(pg,f"""(()=>{{const at={at};SRVDT=Math.floor(Date.now()/864e5)*864e5+6*36e5-Date.now();at('thornmaw',60000);wbTick();S.inv={{}};S.bank={{}};S.ibxL=[];S.wbd={{}};S.wbk={{}};const q=WBM.thornmaw;P.x=q.x;P.z=q.z+6;killMon(q);const bark=haveAll('ancient_bark');wbTick();const stay=q.dead;
      at('thornmaw',WB_EVERY+60000);wbTick();const next=!q.dead;LOGH.length=0;killMon(q);const bark2=haveAll('ancient_bark');const said=LOGH.some(l=>/once a day/.test(l));S.inv.heartseed=1;achCheck();
      return JSON.stringify({{bark,stay,next,bark2,said,ach:[!!S.ach.wb_thornmaw,!!S.ach.wb_seed],title:(ACH.find(a=>a[0]==='wb_seed')||[])[4]}})}})()"""))
    check(R,'killing Thornmaw gives its loot and it stays down for the rest of the window',k['bark']>=4 and k['stay'],k)
    check(R,'it wakes again in the next window; a second kill the same day gives no loot',k['next'] and k['bark2']==k['bark'] and k['said'],k)
    check(R,'world boss achievements, one with the title the Treesinger',k['ach']==[True,True] and k['title']=='the Treesinger',k)
    g=json.loads(await ev(pg,"""(()=>{const st=inter.find(e=>e.id==='gpg');S.cx.warrior=XPT[39];st.act();const a=P.x;S.cx.warrior=XPT[45];st.act();const D=dunAt(2600);
      return JSON.stringify({a,b:P.x,n:D.n,door:walkable(...GUILD_DOOR,.6)&&walkable(...GUILD_EXIT,.6),boss:mons.filter(m=>m.x>2500&&m.x<2700&&m.d.boss).map(m=>[m.type,m.max,!!m.d.gboss])})})()"""))
    check(R,'the Guild Proving Grounds open at level 40 from west Ashford',g['n']=='Guild Proving Grounds' and abs(g['a']-2600)>100 and g['b']==2600 and g['door'],g)
    check(R,'Grimhorn the Trial-Beast is the guild boss',g['boss']==[['grimhorn',36000,True]],g)
    gm=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.type==='grimhorn');P.x=2600;P.z=-60;__bmLog.length=0;m.cast=2;m.mech=0;bossMech(m,.1);const st=__bmLog.filter(x=>x[4]===9).length;__bmLog.length=0;m.cast=3;m.mech=0;bossMech(m,.1);const sk=__bmLog.filter(x=>x[1]==='soak').length;
      m.hp=m.max*.2;m.cast=0;m.mech=0;bossMech(m,.1);const enr=!!m.enr;m.hp=m.max;m.enr=false;m.addsDone=0;mons.filter(a=>a.add).forEach(a=>a.dead=true);
      S.inv={};S.gbw=0;bossDown(m);const t1=haveAll('trial_token');LOGH.length=0;bossDown(m);const t2=haveAll('trial_token');const said=LOGH.some(l=>/already taken this week/.test(l));S.bk.grimhorn=1;achCheck();
      return JSON.stringify({st,sk,enr,t1,t2,said,ach:!!S.ach.gb_kill,rec:['bark_salve','rune_storm','guild_tabard'].every(k=>RECIPES.find(r=>r.id===k)),
        gear:['thornmaw_crown','heartwood_charm','storm_mantle','storm_signet','grimhorn_helm','trial_band'].every(k=>ITEMS[k]&&!HIDE.has(k))})})()"""))
    check(R,'Grimhorn: Stampede, a gold soak circle and an enrage below 25%',gm['st']==1 and gm['sk']==1 and gm['enr'],gm)
    check(R,'Grimhorn\'s loot once a week per player',gm['t1']==5 and gm['t2']==5 and gm['said'],gm)
    check(R,'guild-boss achievement, new recipes and gear',gm['ach'] and gm['rec'] and gm['gear'],gm)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
