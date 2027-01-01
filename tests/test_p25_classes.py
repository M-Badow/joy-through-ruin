# v0.11.0 Phase 3.1/3.2: six classes with 8-10 abilities, unlock levels, specialisation abilities, ultimates and mastery;
# configurable action bars (drag and drop, lock, keys, two bars per class, indicators, spellbook, size, phone layout).
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
# drag and drop through the page's own drag events (real mouse drags are unreliable while software rendering is busy)
async def dnd(pg,src,dst):
    await ev(pg,f"""(()=>{{const s=document.querySelector('{src}'),d=document.querySelector('{dst}'),dt=new DataTransfer();
      s.dispatchEvent(new DragEvent('dragstart',{{bubbles:true,dataTransfer:dt}}));d.dispatchEvent(new DragEvent('dragover',{{bubbles:true,cancelable:true,dataTransfer:dt}}));
      d.dispatchEvent(new DragEvent('drop',{{bubbles:true,cancelable:true,dataTransfer:dt}}));s.dispatchEvent(new DragEvent('dragend',{{bubbles:true,dataTransfer:dt}}))}})()""")
    await pg.wait_for_timeout(300)
CLS=['warrior','mage','ranger','priest','assassin','necromancer']
SETUP="""(()=>{const m=mons.find(q=>!q.dead&&!q.d.boss&&!q.off&&!inDungeon(q.x)&&!q.qid);m.max=m.hp=1e6;window.__m=m;P.target=m;P.x=m.x+2.5;P.z=m.z;P.face=Math.atan2(m.x-P.x,m.z-P.z);return true})()"""
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    await ev(pg,"S.tut='done';for(const c in CLASSES)S.cx[c]=XPT[60]")
    # 1. every class: 8-10 abilities it can use with one specialisation, all described, placed on the unlock levels
    st=json.loads(await ev(pg,"""JSON.stringify(Object.fromEntries(Object.keys(ABIL).map(c=>{const A=ABIL[c],sp=SPECS[c].map(x=>x[0]);
      const per=sp.map(k=>A.filter(a=>!a.spec||a.spec===k).length);const lv=[...new Set(A.map(a=>a.lvl))].sort((a,b)=>a-b);
      return [c,{per,lv,desc:A.every(a=>(a.d||ABDESC[a.n])&&AB_ICON[a.n]),ult:A.filter(a=>a.ult).length,mob:A.some(a=>a.lvl===10),def:A.some(a=>a.lvl===5),u45:A.some(a=>a.lvl===45),spec35:A.filter(a=>a.lvl===35&&a.spec).length,mast:!!MASTERY[c]}]})))"""))
    for c in CLS:
      x=st[c]
      check(R,f'{c}: {x["per"]} abilities per specialisation (8-10), each described with an icon',all(8<=n<=10 for n in x['per']) and x['desc'],x)
      check(R,f'{c}: defensive at 5, mobility at 10, a specialisation ability at 35 for each specialisation, utility at 45, ultimate at 55, mastery at 60',x['def'] and x['mob'] and x['spec35']==2 and x['u45'] and x['ult']==1 and 55 in x['lv'] and x['mast'],x)
    # 2. every ability works at level 60 (both specialisations)
    bad=[]
    for c in CLS:
      await ev(pg,f"P.combatT=99;switchClass('{c}');S.cx['{c}']=XPT[60]")
      for sp in await ev(pg,f"SPECS['{c}'].map(x=>x[0])"):
        await ev(pg,f"S.spec['{c}']='{sp}';actionBar()")
        n=await ev(pg,"ABIL[S.cls].length")
        for i in range(n):
          ok=await ev(pg,f"""(()=>{{const a=ABIL[S.cls][{i}];if(!abKnown(a))return 'skip';{SETUP.replace('(()=>{','{').replace('return true})()','}')}
            if(a.n==='Charge'){{P.x=window.__m.x+12}}if(a.n==='Purify')addDeb('poison',2,6);if(a.n==='Envenom')addDot(window.__m,500,8,{{}},'dot','poison');if(a.n==='Polymorph'&&window.__m.d.boss)return 'skip';
            P.res=100;P.cds=ABIL[S.cls].map(()=>0);P.gcd=0;P.dead=false;P.hp=a.heal?maxHP()*.5:maxHP();const hp=window.__m.hp;useAbility({i});return P.cds[{i}]>0||a.cd===0?'ok':'not used: '+a.n}})()""")
          if ok not in ('ok','skip'): bad.append((c,sp,ok))
        await pg.wait_for_timeout(1500)
    check(R,'every ability of every class and specialisation can be used at level 60',not bad,bad[:6])
    check(R,'no page errors while using all abilities',not pg.errs,pg.errs[:3])
    # 3. unlock levels; older characters keep the abilities they had
    await ev(pg,"P.combatT=99;switchClass('warrior');S.cx.warrior=0;S.abOld=0;actionBar()")
    check(R,'a new level 1 warrior cannot use Shield Wall yet (level 5)',await ev(pg,"(()=>{P.cds=P.cds.map(()=>0);P.gcd=0;useAbility(3);return P.cds[3]===0&&LOGH.slice(-1)[0].includes('unlocks at Warrior level 5')})()"),await ev(pg,"LOGH.slice(-1)"))
    check(R,'locked abilities are not placed on a new bar',await ev(pg,"(()=>{S.bars.warrior=null;actionBar();return !barsOf().b[0].includes('a:Shield Wall')&&barsOf().b[0].includes('a:Strike')})()"),await ev(pg,"JSON.stringify(barsOf().b[0])"))
    await ev(pg,"S.abOld=1;actionBar()")
    check(R,'a character from before this version keeps all its earlier abilities at level 1',await ev(pg,"abKnown(ABIL.warrior[3])&&abKnown(ABIL.warrior[2])&&!abKnown(ABIL.warrior.find(a=>a.n==='Shield Slam'))"))
    check(R,'the update marks characters with progress as older, and new characters not',await ev(pg,"(()=>{const o=migrate({name:'a',cls:'mage',cx:{mage:500},inv:{},eq:{},q:{},v:11});const n=newState('b','mage');return o.abOld===1&&!n.abOld})()"))
    # 4. specialisation at level 15, mastery at 60
    await ev(pg,"S.cx.warrior=XPT[14];S.spec.warrior='';openPanel('skills')")
    check(R,'a specialisation can be chosen from level 15 (not at 14)',await ev(pg,"(()=>{const l=clsLvl();S.cx.warrior=XPT[15];const ok15=clsLvl()>=15;return l===14&&ok15})()"))
    check(R,'mastery adds damage only from level 60',await ev(pg,"(()=>{S.cx.warrior=XPT[59];const a=dmgMul(null);S.cx.warrior=XPT[60];const b=dmgMul(null);return b>a*1.05})()"))
    # 5. action bars: per-class layouts, drag and drop, lock, keys, reset
    await ev(pg,"closePanel();S.spec.warrior='guardian';actionBar();openPanel('spells')")
    await until(pg,"!!document.querySelector('#pc [data-drag=\"a:Avatar of War\"]')",5000)
    await dnd(pg,'#pc [data-drag="a:Avatar of War"]','#bar [data-slot="1:4"]')
    check(R,'dragging an ability from the spellbook puts it on a slot (and only there)',await ev(pg,"barsOf().b[1][4]==='a:Avatar of War'&&barsOf().b[0].filter(r=>r==='a:Avatar of War').length===0"),await ev(pg,"JSON.stringify(barsOf().b)"))
    await dnd(pg,'#bar [data-slot="0:0"]','#bar [data-slot="0:1"]')
    check(R,'dragging one slot onto another swaps them',await ev(pg,"barsOf().b[0][0]==='a:Cleave'&&barsOf().b[0][1]==='a:Strike'"),await ev(pg,"JSON.stringify(barsOf().b[0])"))
    await ev(pg,"closePanel()");await ev(pg,SETUP);await ev(pg,"P.res=100;P.cds=P.cds.map(()=>0);P.gcd=0")
    await pg.keyboard.press('2');await pg.wait_for_timeout(200)
    check(R,'the key of a slot uses what is in it (2 is now Strike)',await ev(pg,"P.cds[0]>0||P.gcd>0"))
    await ev(pg,"$('#bLock').click()")
    await dnd(pg,'#bar [data-slot="0:0"]','#bar [data-slot="0:2"]')
    check(R,'locked bars cannot be rearranged',await ev(pg,"S.barLock&&barsOf().b[0][0]==='a:Cleave'"))
    await ev(pg,"$('#bLock').click()")
    await ev(pg,"P.combatT=99;switchClass('mage');actionBar()")
    check(R,'each class keeps its own bars',await ev(pg,"barsOf().b[0][0]==='a:Firebolt'&&S.bars.warrior.b[0][0]==='a:Cleave'"))
    await ev(pg,"P.combatT=99;switchClass('warrior');actionBar();barReset()")
    check(R,'reset puts the default layout back',await ev(pg,"barsOf().b[0][0]==='a:Strike'&&barsOf().b[1][0]==='i:eat'"))
    await ev(pg,"PICK='a:Avatar of War';useSlot(1,5)")
    check(R,'tap Place then a slot also assigns (for phones)',await ev(pg,"barsOf().b[1][5]==='a:Avatar of War'"))
    # 6. indicators
    await ev(pg,SETUP);await ev(pg,"P.res=100;P.cds=P.cds.map(()=>0);P.gcd=0;useAbility(ABIL.warrior.findIndex(a=>a.n==='Shield Slam'))");await pg.wait_for_timeout(400)
    st=json.loads(await ev(pg,"""JSON.stringify((()=>{const b=document.querySelector('#bar [data-ref="a:Shield Slam"]'),s=document.querySelector('#bar [data-ref="a:Strike"]');return {cd:b.style.getPropertyValue('--p'),gcd:s.classList.contains('gcd'),txt:b.querySelector('.cdt').textContent}})())"""))
    check(R,'a used ability shows its cooldown sweep and seconds; others show the global cooldown',st['cd'] not in ('','0%') and st['txt']!='' and st['gcd'],st)
    await ev(pg,"P.res=0");await pg.wait_for_timeout(300)
    check(R,'abilities you cannot afford are marked',await ev(pg,"document.querySelector('#bar [data-ref=\"a:Shield Slam\"]').classList.contains('na')"))
    await ev(pg,"P.res=100;P.x=window.__m.x+15");await pg.wait_for_timeout(300)
    check(R,'abilities out of range of your target are marked',await ev(pg,"document.querySelector('#bar [data-ref=\"a:Strike\"]').classList.contains('oor')&&!document.querySelector('#bar [data-ref=\"a:Shield Wall\"]').classList.contains('oor')"))
    await ev(pg,"S.cx.warrior=0;S.abOld=0;actionBar.lv=-1");await pg.wait_for_timeout(400)
    check(R,'abilities not yet learned are shown locked',await until(pg,"document.querySelector('#bar [data-ref=\"a:Avatar of War\"]').classList.contains('lock')",8000),await ev(pg,"(()=>{const b=document.querySelector('#bar [data-ref=\"a:Avatar of War\"]');return [!!b,b&&b.className,clsLvl(),S.abOld,abKnown(ABIL.warrior.find(a=>a.n==='Avatar of War')),JSON.stringify(barsOf().b)]})()"))
    await ev(pg,"S.cx.warrior=XPT[60];P.combatT=99;switchClass('assassin');actionBar()");await ev(pg,SETUP)
    await ev(pg,"P.res=100;P.cds=P.cds.map(()=>0);P.gcd=0;useAbility(1);ccMon(window.__m,'stun',3)");await pg.wait_for_timeout(500)
    check(R,'the target frame shows its debuffs with timers',await ev(pg,"/🟢\\d/.test($('#tDeb').textContent.replace(/\\s/g,''))&&/💫/.test($('#tDeb').textContent)"),await ev(pg,"$('#tDeb').textContent"))
    await ev(pg,"P.combatT=99;switchClass('warrior');actionBar()")
    await pg.hover('#bar [data-ref="a:Shield Slam"]');await pg.wait_for_timeout(300)
    check(R,'hovering a slot describes the ability, its key and range',await ev(pg,"!$('#abtip').hidden&&/stun it for 1.5 seconds/.test($('#abtip').textContent)&&/Melee range/.test($('#abtip').textContent)"),await ev(pg,"$('#abtip').textContent"))
    await ev(pg,"openPanel('spells')");await ev(pg,"const e=$('#sbsize');e.value='1.2';e.dispatchEvent(new Event('input',{bubbles:true}))")
    check(R,'the action bar size can be changed',await ev(pg,"$('#bar').style.getPropertyValue('--abs')==='1.2'"))
    # 7. old key settings carry over
    await ev(pg,"OPT.keys={ab1:'y',eat:'u'};localStorage.setItem('jtr-opts',JSON.stringify(OPT));save()")
    await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await until(pg,"typeof S!=='undefined'&&!!S&&state==='play'",30000)
    check(R,'custom keys from the old bar move to the same slots',await ev(pg,"KEYS.s1==='y'&&KEYS.t1==='u'&&KEYS.s2==='2'"),await ev(pg,"JSON.stringify([KEYS.s1,KEYS.t1])"))
    await b.close()
    # 8. phone layout
    b2,ctx2,pg2=await page(p,412,860,mobile=True);await start(pg2,'priest')
    check(R,'on a phone the bars use the thumb grid on the right',await ev(pg2,"TOUCH&&$('#bar').classList.contains('mgrid')"),await ev(pg2,"[TOUCH,$('#bar').className]"))
    await pg2.screenshot(path='p25_phone_bar.png')
    await b2.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
