# v0.14.0 Phase 8 part 1: customisable HUD, movable/resizable panels, accessibility options, buff/debuff indicators,
# combat feedback and clearer quest objectives.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    await ev(pg,"S.tut='done';tutEl.hidden=true")
    # ---- HUD layout editor ----
    await ev(pg,"openPanel('settings')")
    has=await ev(pg,"$('#pc').innerHTML.includes('Edit HUD layout')&&$('#pc').innerHTML.includes('Accessibility')")
    await pg.click('[data-act="hudedit"]');await pg.wait_for_timeout(300)
    h=json.loads(await ev(pg,"JSON.stringify({lay:!$('#hudlay').hidden,ids:[...document.querySelectorAll('.hudh')].map(e=>e.dataset.id),panel:!!panelKind})"))
    check(R,'Settings has HUD layout and accessibility sections; Edit HUD layout shows a handle on each HUD block',has and h['lay'] and set(['pf','mm','bar','leftcol','chatp','tracker'])<=set(h['ids']) and not h['panel'],h)
    r0=json.loads(await ev(pg,"JSON.stringify($('#mm').getBoundingClientRect())"))
    hb=json.loads(await ev(pg,"JSON.stringify(document.querySelector('.hudh[data-id=mm]').getBoundingClientRect())"))
    await pg.mouse.move(hb['x']+30,hb['y']+60);await pg.mouse.down();await pg.mouse.move(hb['x']-270,hb['y']+260,steps=8);await pg.mouse.up()
    r1=json.loads(await ev(pg,"JSON.stringify($('#mm').getBoundingClientRect())"))
    check(R,'dragging the minimap handle moves the minimap',abs((r1['x']-r0['x'])+300)<6 and abs((r1['y']-r0['y'])-200)<6,[r0,r1])
    await ev(pg,"document.querySelector('.hudh[data-id=mm] [data-z=\"1\"]').click();document.querySelector('.hudh[data-id=mm] [data-z=\"1\"]').click()")
    r2=json.loads(await ev(pg,"JSON.stringify($('#mm').getBoundingClientRect())"))
    check(R,'the + button enlarges it (two steps: 110%)',abs(r2['width']/r1['width']-1.1)<.02,[r1['width'],r2['width']])
    await pg.click('#hudok');await pg.wait_for_timeout(200)
    sv=json.loads(await ev(pg,"JSON.stringify({lay:$('#hudlay').hidden,saved:JSON.parse(localStorage.getItem('jtr-opts')).lay.mm})"))
    check(R,'Done closes the editor and saves the layout',sv['lay'] and abs(sv['saved']['s']-1.1)<1e-6,sv)
    await ev(pg,"hudApply();innerWidth")
    await pg.set_viewport_size({'width':1100,'height':700});await pg.wait_for_timeout(400)
    rr=json.loads(await ev(pg,"(()=>{const r=$('#mm').getBoundingClientRect();return JSON.stringify({r,W:innerWidth,H:innerHeight})})()"))
    check(R,'after the window is resized the moved minimap stays on screen',rr['r']['right']<=rr['W']+1 and rr['r']['bottom']<=rr['H']+1 and rr['r']['x']>=0,rr)
    await pg.set_viewport_size({'width':1366,'height':768});await pg.wait_for_timeout(300)
    await ev(pg,"openPanel('settings')");await pg.click('[data-act="hudreset"]');await pg.wait_for_timeout(200)
    r3=json.loads(await ev(pg,"JSON.stringify({r:$('#mm').getBoundingClientRect(),lay:OPT.lay})"))
    check(R,'Reset HUD layout puts the minimap back',abs(r3['r']['x']-r0['x'])<2 and abs(r3['r']['y']-r0['y'])<2 and r3['lay']=={},r3)
    # ---- movable, resizable panel ----
    t=json.loads(await ev(pg,"JSON.stringify($('#ptitle').getBoundingClientRect())"));p0=json.loads(await ev(pg,"JSON.stringify($('#panel').getBoundingClientRect())"))
    await pg.mouse.move(t['x']+20,t['y']+10);await pg.mouse.down();await pg.mouse.move(t['x']-480,t['y']+40,steps=8);await pg.mouse.up()
    p1=json.loads(await ev(pg,"JSON.stringify($('#panel').getBoundingClientRect())"))
    z=json.loads(await ev(pg,"JSON.stringify($('#presz').getBoundingClientRect())"))
    await pg.mouse.move(z['x']+8,z['y']+8);await pg.mouse.down();await pg.mouse.move(z['x']+88,z['y']-192,steps=8);await pg.mouse.up()
    p2=json.loads(await ev(pg,"JSON.stringify({r:$('#panel').getBoundingClientRect(),o:JSON.parse(localStorage.getItem('jtr-opts')).pan})"))
    check(R,'the panel can be dragged by its title',abs(p1['x']-(p0['x']-500))<3 and abs(p1['y']-min(p0['y']+30,768-p0['height']))<3,[p0,p1])
    check(R,'the panel can be resized from its corner, and its place is saved',abs(p2['r']['width']-(p1['width']+80))<3 and abs(p2['r']['height']-(p1['height']-200))<3 and p2['o'] and p2['o']['w']>0,p2)
    await pg.dblclick('#ptitle');await pg.wait_for_timeout(200)
    p3=json.loads(await ev(pg,"JSON.stringify({r:$('#panel').getBoundingClientRect(),o:OPT.pan})"))
    check(R,'double-clicking the title puts the panel back',abs(p3['r']['x']-p0['x'])<2 and abs(p3['r']['width']-p0['width'])<2 and not p3['o'],p3)
    # ---- accessibility ----
    for k in ['hc','cb','rm','rf']: await pg.click(f'[data-opt="{k}"]')
    await ev(pg,"const i=document.querySelector('[data-opt=fs]');i.value='1.2';i.dispatchEvent(new Event('input'))")
    a=json.loads(await ev(pg,"JSON.stringify({cls:['hc','cb','rm','rf'].map(c=>document.body.classList.contains(c)),fs:getComputedStyle(document.documentElement).getPropertyValue('--fs').trim(),saved:JSON.parse(localStorage.getItem('jtr-opts')),font:getComputedStyle(document.body).fontFamily,good:getComputedStyle(document.body).getPropertyValue('--good').trim(),easy:qDiff({lvl:clsLvl()-4})[1]})"))
    check(R,'high contrast, colour-blind colours, reduced motion and easy-reading font switch on and are saved',all(a['cls']) and all(a['saved'].get(k) for k in ['hc','cb','rm','rf']) and 'Verdana' in a['font'],a)
    check(R,'text size is applied and saved (120%)',a['fs']=='1.2' and a['saved']['fs']==1.2,a)
    check(R,'colour-blind mode swaps green for blue (status colour and quest difficulty)',a['good']=='#4aa3ff' and a['easy']=='#4aa3ff',a)
    for k in ['hc','cb','rm','rf']: await pg.click(f'[data-opt="{k}"]')
    await ev(pg,"closePanel()")
    # ---- buffs and debuffs ----
    bf=json.loads(await ev(pg,"(()=>{P.might=30;P.stone=3;const k=Object.keys(DEBN)[0];P.deb={[k]:{t:12}};$('#buffs').dataset.k='';buffsUI();const e=$('#buffs');return JSON.stringify({n:e.querySelectorAll('.bf').length,deb:e.querySelectorAll('.bf.deb').length,low:e.querySelectorAll('.bf.low').length,last:e.lastElementChild.className,sep:!!e.querySelector('.sep'),tip:e.querySelector('.bf.deb').title})})()"))
    check(R,'debuffs are grouped after buffs, marked in red and named as debuffs; effects about to end pulse',bf['n']==3 and bf['deb']==1 and 'deb' in bf['last'] and bf['sep'] and bf['low']==1 and bf['tip'].startswith('Debuff:'),bf)
    await ev(pg,"P.might=0;P.stone=0;P.deb={}")
    # ---- combat feedback ----
    c=json.loads(await ev(pg,"""(()=>{P.hp=P.maxHp||9999;hurtPlayer(1);const a=$('#pf').classList.contains('hit');const m=mons.find(x=>!x.dead&&!x.d.boss);P.target=m;dealDmg(m,1,true);const t=$('#tf').classList.contains('hit');const ft=[...document.querySelectorAll('.ft.crit')].pop();return JSON.stringify({a,t,crit:ft&&ft.textContent,fs:ft&&getComputedStyle(ft).fontSize})})()"""))
    check(R,'the player frame flashes when you are hit and the target frame when you hit it; critical hits are larger',c['a'] and c['t'] and c['crit'] and c['crit'].endswith('!') and c['fs']=='26px',c)
    # ---- clearer quest objectives ----
    await ev(pg,"acceptQuest('q1');S.trk='q1';tracker()");await pg.wait_for_timeout(800)
    q=json.loads(await ev(pg,"JSON.stringify({dot:!!document.querySelector('#tracker .trk .qdot'),dist:(document.querySelector('#tracker .trk .tdist')||{}).textContent||'',arrow:!!document.querySelector('#tracker .trk .tdist i')})"))
    check(R,'the tracked quest shows its difficulty and a live distance and direction to the objective',q['dot'] and ' m · ' in q['dist'] and q['arrow'],q)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
