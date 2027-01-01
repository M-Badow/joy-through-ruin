# v0.9.12: ability hover cards, minimap zoom, XP progress pop-ups
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'ranger');await ev(pg,"S.tut='done';tutShow();P.x=0;P.z=9;S.cx.ranger=XPT[10];actionBar()")
    await pg.wait_for_timeout(500)
    # 1. ability hover
    await pg.hover('#bar [data-ab="2"]');await pg.wait_for_timeout(300)
    t=await ev(pg,"$('#abtip').hidden?'':$('#abtip').innerText")
    check(R,'hovering an ability shows its name, description, cost, cooldown and key',all(x in t for x in ['Snare Trap','Roots the target','focus','cooldown']),t)
    box=await ev(pg,"JSON.stringify((()=>{const a=$('#abtip').getBoundingClientRect(),b=$('#bar [data-ab=\"2\"]').getBoundingClientRect();return [a.bottom<=b.top,a.left>=0,a.right<=innerWidth]})())")
    check(R,'the card sits just above the button, on screen',json.loads(box)==[True,True,True],box)
    await ev(pg,"P.cds[2]=6");await until(pg,"$('#abtip').innerText.includes('ready in')",8000)   # the card refreshes on the next frames; slow in a software renderer
    t2=await ev(pg,"$('#abtip').innerText")
    check(R,'while the ability cools down, the card counts down',"ready in" in t2,t2)
    await pg.screenshot(path='p13_ability_tip.png',clip={'x':330,'y':768-300,'width':700,'height':300})
    await pg.mouse.move(683,200);await pg.wait_for_timeout(200)
    check(R,'moving away hides the card',await ev(pg,"$('#abtip').hidden"))
    await pg.hover('#bar [data-ab="food"]');await pg.wait_for_timeout(250)
    check(R,'the Eat button card lists the food it would eat (or says there is none)',"Eat" in await ev(pg,"$('#abtip').innerText"))
    check(R,'no native browser tooltips doubling up on the bar',await ev(pg,"![...document.querySelectorAll('#bar [data-ab]')].some(b=>b.title)"))
    await pg.mouse.move(683,200)
    # 2. minimap zoom
    z0=await ev(pg,"OPT.mmz");await pg.click('#mmzi');await pg.click('#mmzi');z1=await ev(pg,"OPT.mmz")
    for _ in range(4):
      if not await ev(pg,"$('#mmzo').disabled"): await pg.click('#mmzo')
    z2=await ev(pg,"OPT.mmz")
    check(R,'+ and − zoom the minimap in and out, within 0.5× to 3×',z1>z0 and z2<z0 and z2>=.5,[z0,z1,z2])
    for _ in range(8):
      if not await ev(pg,"$('#mmzo').disabled"): await pg.click('#mmzo')
    check(R,'zoom stops at 0.5× and the − button greys out',await ev(pg,"OPT.mmz===.5&&$('#mmzo').disabled"))
    box=await pg.locator('#mini').bounding_box();await pg.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
    await pg.mouse.wheel(0,-200);await pg.wait_for_timeout(200);await pg.mouse.wheel(0,-200);await pg.wait_for_timeout(300)
    check(R,'the mouse wheel over the minimap zooms it',await ev(pg,"OPT.mmz")>.5,await ev(pg,"OPT.mmz"))
    check(R,'the zoom is remembered',await ev(pg,"JSON.parse(localStorage.getItem('jtr-opts')).mmz===OPT.mmz"))
    shots=[]
    for z in [.5,3]:
      await ev(pg,f"OPT.mmz={z};drawMini()");await pg.wait_for_timeout(250);await pg.screenshot(path=f'/tmp/mm{z}.png',clip={'x':1366-230,'y':0,'width':230,'height':215})
    await ev(pg,"OPT.mmz=1;optSave()")
    # 3. XP pop-up
    await ev(pg,"S.sx.mining=XPT[5]+10;addXP('s','mining',40)");await pg.wait_for_timeout(700)
    st=json.loads(await ev(pg,"JSON.stringify((()=>{const c=document.querySelector('#xpdrop .xpc');if(!c)return null;const r=c.getBoundingClientRect();return {t:c.innerText,cx:r.left+r.width/2,top:r.top,fill:c.querySelector('.xb i').style.width,gain:c.querySelector('.xb u').style.width}})())"))
    check(R,'gaining XP shows a card at the top centre with the skill, level, gain and progress to the next level',st and 'Mining' in st['t'] and '+40 xp' in st['t'] and 'to go' in st['t'] and abs(st['cx']-683)<4 and st['top']<120,st)
    check(R,'the bar fills to the new total and the part just earned is highlighted',st and float(st['fill'][:-1])>0 and float(st['gain'][:-1])>0,st)
    await ev(pg,"addXP('s','mining',25)");await pg.wait_for_timeout(300)
    check(R,'more XP in the same skill adds to the same card',await ev(pg,"document.querySelectorAll('#xpdrop .xpc').length===1&&document.querySelector('#xpdrop .xpc').innerText.includes('+65 xp')"))
    await ev(pg,"addXP('s','woodcutting',30);addXP('c','ranger',50);addXP('s','fishing',20)");await pg.wait_for_timeout(500)
    check(R,'at most three skills show at once, newest on top',await ev(pg,"(()=>{const c=document.querySelectorAll('#xpdrop .xpc');return c.length===3&&c[0].innerText.includes('Fishing')})()"))
    await pg.screenshot(path='p13_xp_cards.png',clip={'x':683-220,'y':40,'width':440,'height':200})
    await ev(pg,"S.sx.cooking=XPT[10]-5;addXP('s','cooking',20)");await pg.wait_for_timeout(400)
    check(R,'a level-up shows on the card',await ev(pg,"[...document.querySelectorAll('#xpdrop .xpc')].some(c=>c.classList.contains('lvl')&&c.innerText.includes('level 10!'))"))
    await pg.wait_for_timeout(7200)
    check(R,'cards fade away a few seconds after the last gain',await ev(pg,"document.querySelectorAll('#xpdrop .xpc').length===0"))
    await ev(pg,"OPT.xpdrop=false;addXP('s','mining',10)");await pg.wait_for_timeout(300)
    check(R,'the pop-ups can be turned off in Settings',await ev(pg,"document.querySelectorAll('#xpdrop .xpc').length===0"));await ev(pg,"OPT.xpdrop=true")
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
