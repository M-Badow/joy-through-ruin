# v0.9.14 Phase 1 (single player): class-switch equipment checks and presets, boss loot rolls and collections,
# dungeon-specific quest objectives, Artisan, healing/overkill XP, jewellery enhancement, item comparisons,
# one server-controlled game day, Rimeheart logout, Normal/Heroic ids, quest audit and quest reward delivery.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
URL='http://127.0.0.1:8766/tests/_t.html'
async def load(pg,sv):
    await pg.goto(URL);await pg.wait_for_timeout(600)
    await pg.evaluate("s=>{localStorage.clear();localStorage.setItem('emberfall-save-v1',s)}",sv);await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(3800)
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'mage')
    # ---- 1.4 class switching
    await ev(pg,"S.cx.mage=XPT[60];S.cx.necromancer=0;S.inv.rime_staff=1;equip('rime_staff');P.combatT=99")
    check(R,'a level 60 Mage can wield the Rimeheart Staff',await ev(pg,"S.eq.weapon==='rime_staff'"))
    await ev(pg,"switchClass('necromancer')")
    st=json.loads(await ev(pg,"JSON.stringify({w:S.eq.weapon,bag:have('rime_staff'),bank:S.bank.rime_staff||0,log:LOGH.slice(-3).join('|')})"))
    check(R,'switching to a level 1 Necromancer takes the staff off',st['w']!='rime_staff',st)
    check(R,'...and puts it in the bag or bank, not lost',st['bag']+st['bank']==1,st)
    check(R,'...and says so',"Rimeheart Staff" in st['log'],st['log'])
    await ev(pg,"P.combatT=99;switchClass('mage')")
    check(R,'switching back to Mage brings back the Mage\'s saved set (preset)',await ev(pg,"S.eq.weapon==='rime_staff'&&haveAll('rime_staff')===0"))
    await ev(pg,"S.cx.necromancer=XPT[60];P.combatT=99;switchClass('necromancer');if(S.eq.weapon!=='rime_staff')equip('rime_staff')")
    check(R,'a level 60 Necromancer can wield the staff (allowed class and level)',await ev(pg,"S.eq.weapon==='rime_staff'"))
    await ev(pg,"P.absorb=50;P.wall=3;P.combatT=99;switchClass('warrior')")
    check(R,'class-only effects end when the class changes',await ev(pg,"P.absorb===0&&P.wall===0"))
    hp=await ev(pg,"P.hp===maxHP()")
    check(R,'health is recalculated for the new class',hp)
    # an old save that already wears gear it cannot use is fixed when it loads
    await b.close();b,ctx,pg=await page(p,1366,768)
    old={"name":"Odd","cls":"necromancer","cx":{"necromancer":0,"mage":3000000},"sx":{},"gold":5,"inv":{},"bank":{},"eq":{"weapon":"rime_staff","ring":"rimeheart_band"},"tools":{},"q":{},"flags":{},"qv":2,"tut":"done","pos":{"x":0,"z":9,"f":0},"v":11}
    await load(pg,json.dumps(old))
    st=json.loads(await ev(pg,"JSON.stringify({eq:S.eq,inv:S.inv,bank:S.bank})"))
    check(R,'loading a save with unusable gear moves it off the character',st['eq'].get('weapon')!='rime_staff' and not st['eq'].get('ring'),st)
    check(R,'...without losing it',(st['inv'].get('rime_staff',0)+st['bank'].get('rime_staff',0))==1 and (st['inv'].get('rimeheart_band',0)+st['bank'].get('rimeheart_band',0))==1,st)
    await b.close();b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    # ---- 1.5 loot rolls
    sim=json.loads(await ev(pg,"""(()=>{const m=mons.find(x=>x.type==='rimeheart'),out={};const keep=S.cls;
      for(const c of Object.keys(CLASSES)){S.cls=c;const seen={};for(let i=0;i<3000;i++)for(const id of lootRoll(m))seen[id]=(seen[id]||0)+1;out[c]=seen}S.cls=keep;return JSON.stringify(out)})()"""))
    band=all(sim[c].get('rimeheart_band',0)>0 for c in sim)
    check(R,'the Rimeheart Band can drop for every class',band,{c:sim[c].get('rimeheart_band',0) for c in sim})
    own={'warrior':'rime_blade','mage':'rime_staff','ranger':'rime_bow','priest':'rime_mace','assassin':'rime_fang','necromancer':'rime_staff'}
    check(R,'each class always gets its own Rimeheart weapon',all(sim[c].get(own[c],0)>=2900 for c in sim),{c:sim[c].get(own[c],0) for c in sim})
    allw=set(['rime_blade','rime_staff','rime_bow','rime_mace','rime_fang','rimeheart_band'])
    check(R,'one class can collect every Rimeheart relic (rare off-class weapon roll)',allw<=set(sim['warrior'].keys()),sorted(sim['warrior'].keys()))
    rates=json.loads(await ev(pg,"""(()=>{const out={};for(const t of ['brann','ysolde','nyx','rimeheart']){const m=mons.find(x=>x.type===t);if(!m){out[t]=null;continue}const seen=new Set();
      for(const c of Object.keys(CLASSES)){const k=S.cls;S.cls=c;for(let i=0;i<2000;i++)lootRoll(m).forEach(x=>seen.add(x));S.cls=k}out[t]=[m.d.loot.every(x=>seen.has(x)),m.d.loot.filter(x=>!seen.has(x))]}return JSON.stringify(out)})()"""))
    check(R,'every item in every boss loot table can drop',all(v is None or v[0] for v in rates.values()),rates)
    coll=json.loads(await ev(pg,"(()=>{buildSources();const bad=[];for(const c of COLL)for(const i of c[2])if(!(ISRC[i]&&ISRC[i].length)&&!Object.values(MON).some(d=>(d.loot||[]).includes(i)))bad.push(c[0]+':'+i);return JSON.stringify(bad)})()"))
    check(R,'every collection item has a legitimate source',not coll,coll)
    # ---- 1.6 dungeon objectives
    await ev(pg,"S.q.q5={st:'active',step:6,p:0};S.flags.hollow=1;travel(1200,6)");await pg.wait_for_timeout(600);await ev(pg,"checkGoto()")
    check(R,'entering the Rimeheart Caves does NOT count as entering the Cinder Hollow',await ev(pg,"S.q.q5.step")==6)
    await ev(pg,"travel(800,6)");await pg.wait_for_timeout(400);await ev(pg,"checkGoto()")
    check(R,'nor does Frostforge Halls',await ev(pg,"S.q.q5.step")==6)
    await ev(pg,"travel(600,8)");await pg.wait_for_timeout(400);await ev(pg,"checkGoto()")
    check(R,'entering the Cinder Hollow does',await ev(pg,"S.q.q5.step")==7)
    await ev(pg,"S.q.q6={st:'active',step:2,p:0};S.q.q7={st:'active',step:1,p:0};travel(1200,6)");await pg.wait_for_timeout(400);await ev(pg,"checkGoto()")
    check(R,'Brood of the Hollow and The Ashen Warden check the right dungeon too',await ev(pg,"S.q.q6.step===2&&S.q.q7.step===1"))
    await ev(pg,"travel(600,8)");await pg.wait_for_timeout(400);await ev(pg,"checkGoto()")
    check(R,'...and advance inside the Hollow',await ev(pg,"S.q.q6.step>=3&&S.q.q7.step>=2"),await ev(pg,"JSON.stringify([S.q.q6,S.q.q7,P.x,P.z])"))
    await ev(pg,"delete S.q.q5;delete S.q.q6;delete S.q.q7;travel(0,6)")
    # quest audit: every step points at things that exist and can be reached
    aud=json.loads(await ev(pg,"""(()=>{buildSources();const bad=[];const npcIds=new Set(Object.values(npcs).map(n=>n.id).concat(Object.keys(npcs)));
      const fl0=S.flags;S.flags=Object.assign({},fl0);for(const u of Object.keys(UNLOCKS))S.flags[u]=1;if(typeof unlockApply==='function')unlockApply();
      for(const q of QUESTS){if(!q.hid&&!npcIds.has(q.npc))bad.push(q.id+' giver '+q.npc);
       q.steps.forEach((st,i)=>{const w=q.id+'#'+i+' ';
        if(st.npc&&!npcIds.has(st.npc))bad.push(w+'npc '+st.npc);
        if(st.t==='kill'&&!MON[st.mon]&&!(typeof QMON!=='undefined'&&QMON[st.mon]))bad.push(w+'monster '+st.mon);
        if(st.t==='kill'&&MON[st.mon]&&MON[st.mon].lvl>LVCAP)bad.push(w+'above cap '+st.mon);
        if(st.t==='inspect'&&!QOBJ[st.obj])bad.push(w+'object '+st.obj);
        if((st.t==='bring'||st.t==='get')&&!ITEMS[st.item])bad.push(w+'item '+st.item);
        if((st.t==='bring'||st.t==='get')&&ITEMS[st.item]&&!(ISRC[st.item]&&ISRC[st.item].length)&&!q.steps.slice(0,i).some(x=>(x.give||[]).some(g=>g[0]===st.item)))bad.push(w+'no source '+st.item);
        if(st.t==='goto'&&!st.dungeon){let ok=false;for(let a=0;a<24&&!ok;a++)for(const rr of[0,st.r*.3,st.r*.6,st.r*.9])if(walkable(st.x+Math.cos(a*.26)*rr,st.z+Math.sin(a*.26)*rr,.3))ok=true;if(!ok)bad.push(w+'unreachable goto '+st.x+','+st.z)}
        if(st.t==='goto'&&st.dungeon&&!DUNS.some(d=>dnorm(d.n)===dnorm(st.dun)))bad.push(w+'unknown dungeon '+st.dun);
        if(st.t==='craft'&&!RECIPES.some(r=>r.id===st.item))bad.push(w+'no recipe '+st.item);});
       for(const r of [].concat(q.req&&q.req.q||[]))if(!qById[r])bad.push(q.id+' prereq '+r)}
      S.flags=fl0;const seen={};for(const q of QUESTS)for(const[i]of(q.rw.it||[]))(seen[i]=seen[i]||[]).push(q.id);
      for(const[i,l]of Object.entries(seen))if(l.length>1)bad.push('reward in two quests: '+i+' '+l);
      return JSON.stringify(bad)})()"""))
    check(R,'quest audit: every quest points at existing NPCs, monsters, objects, items, places and dungeons',not aud,aud)
    # all 13 quests can be completed in order by a fresh character, and rewards arrive even with bag and bank full
    done=[]
    for q in ['q1','q2','q3','q4','q5','q6','q7','q8','q9','q10','q11','q12','q13']:
        await ev(pg,"for(const k in S.cx)S.cx[k]=XPT[60];for(const k in S.sx)S.sx[k]=XPT[60]")
        try: r=await asyncio.wait_for(run_quest(pg,q),300)   # a slow software renderer can need minutes per quest
        except asyncio.TimeoutError: r='timeout at step '+str(await ev(pg,f"JSON.stringify(S.q['{q}'])"))
        done.append(q if r and '"done"' in r else q+':'+str(r));print('quest',q,r,flush=True)
    check(R,'every quest can be finished from start to end',all(':' not in d for d in done),done)
    rw=json.loads(await ev(pg,"""(()=>{const miss=[];for(const q of QUESTS.filter(q=>qDoneId(q.id))){const it=(q.rw.it||[]).map(x=>x[0]).concat(q.rw.cls?[q.rw.cls[S.cls]]:[]);for(const i of it)if(!(haveAll(i)||Object.values(S.eq).includes(i)||Object.values(S.tools||{}).includes(i)))miss.push(q.id+':'+i)}return JSON.stringify(miss)})()"""))
    check(R,'every reward of the 13 story quests (including the 24 restored ones) was delivered',not rw,rw)
    full=json.loads(await ev(pg,"""(()=>{const ks=Object.keys(ITEMS).filter(k=>!stacks(k)&&ITEMS[k].t==='junk'||ITEMS[k].t==='mat');S.inv={};let j=0;while(bagFree()>0&&j<ks.length)S.inv[ks[j++]]=1;
      const b0=Object.keys(S.bank).length;let k=0;while(Object.keys(S.bank).length<bankSlots())S.bank['x_'+(k++)]=1;
      delete S.bank.ashford_signet;delete S.inv.ashford_signet;S.ibxL=[];S.q.q1={st:'turn'};const g=S.gold;claim('q1');const ok=(S.bank.ashford_signet||0)+(S.inv.ashford_signet||0)+S.ibxL.filter(e=>e.items.ashford_signet&&e.src==='Quest reward').length;S.ibxL=[];
      for(const k2 of Object.keys(S.bank))if(k2.startsWith('x_'))delete S.bank[k2];return JSON.stringify([ok,S.gold>g])})()"""))
    check(R,'a quest reward still arrives when bag and bank are full (in the reward inbox since v0.11.2)',full==[1,True],full)
    # ---- 1.7 the remaining logic issues
    a=json.loads(await ev(pg,"(()=>{for(const k in S.sx)S.sx[k]=0;S.sx.attack=XPT[60];const c=maxSk();S.sx.mining=XPT[60];return JSON.stringify([c,maxSk()])})()"))
    check(R,'Artisan ignores combat skills',a[0]<60 and a[1]==60,a)
    xp=json.loads(await ev(pg,"""(()=>{const m=mons.find(x=>!x.d.boss&&!x.off&&!x.dead&&!isSync(x));m.hp=10;const before=Object.values(S.sx).reduce((a,b)=>a+b,0);dealDmg(m,1000,false,{attack:1});
      const got=Object.values(S.sx).reduce((a,b)=>a+b,0)-before;const m2=mons.find(x=>x!==m&&!x.d.boss&&!x.off&&!x.dead&&!isSync(x));m2.hp=1e6;const b2=Object.values(S.sx).reduce((a,b)=>a+b,0);dealDmg(m2,10,false,{attack:1});return JSON.stringify([got,Object.values(S.sx).reduce((a,b)=>a+b,0)-b2])})()"""))
    check(R,'combat XP counts only damage up to the monster\'s remaining health',abs(xp[0]-xp[1])<0.01,xp)
    hx=json.loads(await ev(pg,"""(()=>{S.cls='priest';S.cx.priest=XPT[60];P.hp=maxHP()-1;PARTY={id:'p',leader:myId(),m:[{id:'x'}]};MPL.x={id:'x',x:P.x+1,z:P.z,hp:95,mh:100,dead:false};
      const f0=S.sx.faith||0;ABIL.priest.find(a=>a.n==='Heal').fn();const got=(S.sx.faith||0)-f0;delete MPL.x;PARTY={id:null,leader:null,m:[]};return JSON.stringify(got)})()"""))
    check(R,'healing XP counts the healing that lands (5 missing health, not the full heal)',0<hx<=5*.5*1.3,hx)
    j=json.loads(await ev(pg,"(()=>{S.cls='warrior';S.eq.ring='rimeheart_band';const a=wPow();S.eq.ring=imake('rimeheart_band',{e:5});const b=wPow();S.eq.ring='rimeheart_band';return JSON.stringify([a,b])})()"))
    check(R,'enhancing a ring raises its power like any other item',j[1]>j[0],j)
    tip=await ev(pg,"(()=>{S.eq.weapon='copper_sword';const id=imake('iron_sword',{e:3});S.inv[id]=1;const t=itemTip(id);delete S.inv[id];return t})()")
    check(R,'item tooltips show enhanced stats and compare with what is equipped','base ' in tip and 'Compared with your' in tip,tip[:400])
    d=json.loads(await ev(pg,"(()=>{SRVDT=0;const a=gameDay();SRVDT=864e5;const b=gameDay();SRVDT=0;S.comm={day:a-1,o:[{item:'copper_bar',n:1,gold:5,done:true}]};commRoll();const kept=S.comm.o[0]&&S.comm.o[0].done;return JSON.stringify([b-a,kept,S.comm.v])})()"))
    check(R,'daily activities follow the world server\'s day',d[0]==1,d)
    check(R,'commissions from the old device-clock day are kept once (no surprise reset)',d[1]==True and d[2]==2,d)
    hid=json.loads(await ev(pg,"(()=>{const m=mons.find(x=>HOLLOW(x)&&!x.off);const n=wsid(m);m.hx=1.7;const h=wsid(m);const r=[n,h,msid(h)===m,msid(n)===null];m.hx=1;r.push(msid(n)===m,msid(h)===null);return JSON.stringify(r)})()"))
    check(R,'Normal and Heroic Hollow monsters use separate ids on the world server',hid[1]==hid[0]+50000 and all(hid[2:]),hid)
    await ev(pg,"travel(1200,6)");await pg.wait_for_timeout(800);await ev(pg,"save()")
    sv=await ev(pg,"localStorage.getItem('emberfall-save-v1')")
    await b.close();b,ctx,pg=await page(p,1366,768);await load(pg,sv)
    check(R,'logging out inside the Rimeheart Caves brings you back there, not to Ashford',await ev(pg,"P.x>1100"),await ev(pg,"[P.x,P.z]"))
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
