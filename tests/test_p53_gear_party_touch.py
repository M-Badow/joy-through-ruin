# v0.14.4 Phase 8 part 4b: the equipment screen (paper doll, slot clicks, drag onto a slot, upgrade arrows, gear score),
# party frames (class colours, health colours and text, levels) and touch controls (floating joystick, pinch zoom,
# Target and Auto-run buttons, vibration on heavy hits).
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    # ================= desktop =================
    b,ctx,pg=await page(p,1366,900);await start(pg,'warrior')
    await ev(pg,"S.tut='done';tutEl.hidden=true;S.cx.warrior=3e6")
    g=json.loads(await ev(pg,"""(()=>{const lv=clsLvl(),ok=k=>{const it=ITEMS[k];return it&&SLOT[it.t]==='weapon'&&usableBy(it)&&(it.req||0)<=lv};
      const ws=Object.keys(ITEMS).filter(ok).sort((a,b)=>gsOf(a)-gsOf(b));const lo=ws[0],hi=ws[ws.length-1];
      const rg=Object.keys(ITEMS).filter(k=>{const it=ITEMS[k];return it&&SLOT[it.t]==='ring'&&usableBy(it)&&(it.req||0)<=lv})[0];
      for(const sl in S.eq)if(S.eq[sl]&&sl!=='weapon')S.eq[sl]=null;S.eq.weapon=lo;invAdd(hi,1);if(rg)invAdd(rg,1);updateLook();
      return JSON.stringify({lo,hi,rg,glo:gsOf(lo),ghi:gsOf(hi)})})()"""))
    await ev(pg,"openPanel('hero')");await pg.wait_for_timeout(700)
    d=json.loads(await ev(pg,"JSON.stringify({slots:[...document.querySelectorAll('#pc .doll .dslot')].map(e=>e.dataset.slot),cv:!!document.querySelector('#pc .doll #hpv'),gs:[...document.querySelectorAll('#pc .stats div')].map(e=>e.textContent).find(t=>t.includes('Gear score')),gear:gearScore()})"))
    check(R,'the equipment screen is a paper doll: six slots around your character',sorted(d['slots'])==sorted(['head','neck','body','weapon','off','ring']) and d['cv'],d)
    check(R,'the stats show your gear score',d['gs'] is not None and d['gs'].startswith(str(d['gear'])),d)
    up=json.loads(await ev(pg,f"JSON.stringify({{hi:!!document.querySelector('#pc .it[data-item=\"{g['hi']}\"] .upg'),isu:isUpg('{g['hi']}'),lo:isUpg('{g['lo']}')}})"))
    check(R,'a better item in your bag carries a green upgrade arrow',g['ghi']>g['glo'] and up['hi'] and up['isu'] and not up['lo'],[g,up])
    if g['rg']:
      await pg.click('#pc .dslot[data-slot="ring"]');await pg.wait_for_timeout(400)
      f=json.loads(await ev(pg,f"JSON.stringify({{fit:EQFIT,hl:!!document.querySelector('#pc .it.fit[data-item=\"{g['rg']}\"]'),glow:!!document.querySelector('#pc .dslot.fitq[data-slot=\"ring\"]')}})"))
      check(R,'clicking an empty slot highlights the bag items that fit it',f['fit']=='ring' and f['hl'] and f['glow'],f)
      await pg.click(f'#pc .it[data-item="{g["rg"]}"]');await pg.wait_for_timeout(300)
      tg=await ev(pg,"!!document.querySelector('#pc .dslot.tgt[data-slot=\"ring\"]')")
      await pg.click('#pc .dslot[data-slot="ring"]');await pg.wait_for_timeout(400)
      check(R,'selecting an item makes its slot glow; clicking the slot puts it on',tg and await ev(pg,f"S.eq.ring==='{g['rg']}'"),[tg,await ev(pg,"S.eq.ring")])
    else:
      check(R,'clicking an empty slot highlights the bag items that fit it',False,'no ring item usable at this level')
      check(R,'selecting an item makes its slot glow; clicking the slot puts it on',False,'no ring item')
    await pg.click('#pc .dslot[data-slot="weapon"]');await pg.wait_for_timeout(400)
    det=await ev(pg,"(()=>{const b=[...document.querySelectorAll('#pc button[data-act=\"uneq\"]')];return JSON.stringify({sel:EQSEL,rem:b.map(x=>x.dataset.id)})})()")
    det=json.loads(det)
    check(R,'clicking a worn item shows it with a Remove button',det['sel']=='weapon' and det['rem']==['weapon'],det)
    await pg.click('#pc button[data-act="uneq"][data-id="weapon"]');await pg.wait_for_timeout(400)
    check(R,'Remove takes it off and back into the bag',await ev(pg,f"!S.eq.weapon&&have('{g['lo']}')>=1"))
    wr=json.loads(await ev(pg,f"JSON.stringify([dropEquip('{g['hi']}','head'),S.eq.head||null])"))
    check(R,'dropping an item on the wrong slot does nothing',wr==[False,None],wr)
    # the browser's own drag events, fired from script (Playwright's drag waits for a still page, which this slow machine never gives it)
    await ev(pg,f"""(()=>{{const src=document.querySelector('#pc .it[data-item="{g['hi']}"]'),dst=document.querySelector('#pc .dslot[data-slot="weapon"]'),dt=new DataTransfer();
      src.dispatchEvent(new DragEvent('dragstart',{{bubbles:true,dataTransfer:dt}}));dst.dispatchEvent(new DragEvent('dragover',{{bubbles:true,cancelable:true,dataTransfer:dt}}));dst.dispatchEvent(new DragEvent('drop',{{bubbles:true,cancelable:true,dataTransfer:dt}}))}})()""");await pg.wait_for_timeout(600)
    dg=await ev(pg,f"!!document.querySelector('#pc .it[data-item=\"{g['lo']}\"]')&&document.querySelector('#pc .it[data-item=\"{g['lo']}\"]').draggable")
    dd=await ev(pg,"S.eq.weapon")
    check(R,'dragging a bag item onto its slot puts it on (bag gear can be dragged)',dd==g['hi'] and dg,[dd,dg])
    await ev(pg,"closePanel()")
    # ---------------- party frames ----------------
    pf=json.loads(await ev(pg,"""(()=>{PARTY.m=[{id:myId(),n:S.name},{id:'x1',n:'Bob'}];PARTY.leader=myId();MPL.x1={hp:200,mh:1000,cls:'mage',lvl:30,x:P.x+2,z:P.z,dead:false};OPT.pfn='pct';const el=$('#party');el.dataset.k='';partyUI();
      const bob=el.querySelector('[data-pf="x1"]'),me=el.querySelector('[data-pf="me"]'),bi=bob.querySelector('.pfb i');
      const r={cc:bob.style.getPropertyValue('--cc'),w:bi.style.width,bg:bi.style.background,low:bob.querySelector('.pfb').classList.contains('low'),t:bob.querySelector('.hpt').textContent,me:me.querySelector('.fn span').textContent};
      OPT.pfn='num';el.dataset.k='';partyUI();r.num=el.querySelector('[data-pf="x1"] .hpt').textContent;
      OPT.pfn='off';el.dataset.k='';partyUI();r.off=!el.querySelector('[data-pf="x1"] .hpt');
      OPT.pfn='pct';MPL.x1.hp=900;el.dataset.k='';partyUI();const b2=el.querySelector('[data-pf="x1"] .pfb i');r.hi=[b2.style.background,el.querySelector('[data-pf="x1"] .pfb').classList.contains('low')];
      MPL.x1.dead=true;el.dataset.k='';partyUI();r.dead=el.querySelector('[data-pf="x1"] .hpt').textContent;return JSON.stringify(r)})()"""))
    check(R,'party frames are coloured by class and show each level, including yours',pf['cc']=='#3fc7eb' and 'Warrior' in pf['me'],pf)
    check(R,'a badly hurt member shows a red, pulsing bar with the health percent',pf['w']=='20%' and 'rgb(224, 70, 59)' in pf['bg'] and pf['low'] and pf['t']=='20%',pf)
    check(R,'health text can show numbers or be turned off; healthy is green; dead says Dead',pf['num']=='200 / 1000' and pf['off'] and 'rgb(63, 191, 79)' in pf['hi'][0] and not pf['hi'][1] and pf['dead']=='Dead',pf)
    await pg.screenshot(path='p53_party.png',clip={'x':0,'y':0,'width':420,'height':500})
    await ev(pg,"PARTY.m=[];delete MPL.x1;partyUI()")
    await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(500)
    st=await ev(pg,"(()=>{const s=$('#pfnsel');if(!s)return 'none';s.value='num';s.dispatchEvent(new Event('change'));return OPT.pfn+'|'+JSON.parse(localStorage.getItem('jtr-opts')||'{}').pfn+'|'+!!$('#joyfchk')})()")
    check(R,'Settings chooses the party health text and remembers it (touch switches only on touch screens)',st.startswith('num|num|false'),st)
    await ev(pg,"closePanel();OPT.pfn='pct'")
    await ev(pg,"openPanel('hero')");await pg.wait_for_timeout(600);await pg.screenshot(path='p53_doll.png');await ev(pg,"closePanel()")
    check(R,'no page errors on desktop',not pg.errs,pg.errs[:3])
    await b.close()
    # ================= phone (landscape) =================
    b,ctx,pg=await page(p,896,414,mobile=True);await start(pg,'warrior')
    await ev(pg,"S.tut='done';tutEl.hidden=true")
    t=json.loads(await ev(pg,"JSON.stringify({touch:TOUCH,tg:getComputedStyle($('#tgtb')).display,ar:getComputedStyle($('#autob')).display})"))
    check(R,'on a touch screen there are Target and Auto-run buttons',t['touch'] and t['tg']=='block' and t['ar']=='block',t)
    cdp=await ctx.new_cdp_session(pg)
    async def touch(kind,pts): await cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
    await ev(pg,"travel(-40,60)");await pg.wait_for_timeout(500)
    await touch('touchStart',[(250,230)]);await pg.wait_for_timeout(400);await touch('touchMove',[(290,230)]);await pg.wait_for_timeout(500)
    js=json.loads(await ev(pg,"(()=>{const r=joy.getBoundingClientRect();return JSON.stringify({id:JS.id!==null,x:JS.x,fl:joy.classList.contains('float'),cx:r.left+r.width/2,cy:r.top+r.height/2})})()"))
    await touch('touchEnd',[]);await pg.wait_for_timeout(400)
    je=json.loads(await ev(pg,"JSON.stringify({id:JS.id,fl:joy.classList.contains('float'),left:joy.style.left})"))
    check(R,'touching the left of the screen brings the joystick to your thumb, and it springs back when you let go',js['id'] and js['fl'] and abs(js['cx']-250)<6 and abs(js['cy']-230)<6 and js['x']>.5 and je['id'] is None and not je['fl'] and je['left']=='',[js,je])
    d0=await ev(pg,"cam.dist=14,cam.dist")
    await touch('touchStart',[(500,250)]);await touch('touchStart',[(500,250),(700,250)]);await pg.wait_for_timeout(300)
    await touch('touchMove',[(450,250),(750,250)]);await pg.wait_for_timeout(500);d1=await ev(pg,"cam.dist");await touch('touchEnd',[]);await pg.wait_for_timeout(300)
    check(R,'two fingers pinch to zoom the camera',d1<d0-2,[d0,d1])
    await ev(pg,"travel(-40,60);cam.yaw=0");await pg.wait_for_timeout(500)   # open meadow ahead
    p0=json.loads(await ev(pg,"JSON.stringify([P.x,P.z])"))
    await pg.tap('#autob');await pg.wait_for_timeout(300)
    moved=await until(pg,f"Math.hypot(P.x-({p0[0]}),P.z-({p0[1]}))>2",30000)
    on=await ev(pg,"!!P.autorun&&$('#autob').classList.contains('on')")
    await touch('touchStart',[(250,230)]);await touch('touchMove',[(250,180)]);await pg.wait_for_timeout(600);await touch('touchEnd',[])
    off=await ev(pg,"!P.autorun&&!$('#autob').classList.contains('on')")
    check(R,'Auto-run keeps you running until you steer with the joystick',moved and on and off,[moved,on,off])
    tg=await ev(pg,"(()=>{const m=mons.find(q=>!q.dead&&!q.d.boss&&q.x>-400&&!inDungeon(q.x));travel(m.x+3,m.z+3);P.target=null;$('#tgtb').click();return !!P.target&&!P.target.dead})()")
    check(R,'the Target button picks the nearest enemy',tg)
    vb=json.loads(await ev(pg,"(()=>{window.__vib=0;navigator.vibrate=function(){__vib++;return true};P.target=null;const h=P.hp=maxHP();hurtPlayer(maxHP()*.05);const a=__vib;P.hp=maxHP();hurtPlayer(maxHP()*.4);const r=[a,__vib];OPT.vib=false;P.hp=maxHP();hurtPlayer(maxHP()*.4);r.push(__vib);OPT.vib=true;P.hp=maxHP();return JSON.stringify(r)})()"))
    check(R,'a heavy hit gives a short vibration (not small hits, and it can be turned off)',vb==[0,1,1],vb)
    await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(500)
    sw=await ev(pg,"!!$('#joyfchk')&&!!$('#vibchk')")
    check(R,'touch screens get Settings switches for the floating joystick and vibration',sw)
    await ev(pg,"closePanel()");await pg.screenshot(path='p53_phone.png')
    check(R,'no page errors on the phone',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
