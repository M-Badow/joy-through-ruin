import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1280,760);await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.wait_for_timeout(800)
    await pg.evaluate("()=>localStorage.clear()");await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(500)
    await pg.click('[data-c="ranger"]');await pg.wait_for_timeout(300)
    await pg.click('#o_s [data-v="3"]');await pg.click('#o_h [data-v="4"]');await pg.click('#o_y [data-v="1"]');await pg.click('#o_b [data-v="1"]')
    await pg.wait_for_timeout(500);await pg.screenshot(path='p3_creator.png')
    await pg.fill('#nm','x');await pg.click('#go');await pg.wait_for_timeout(200)
    check(R,'too-short name rejected with a message',(await pg.text_content('#nmerr')).startswith('Names need'))
    await pg.fill('#nm','Lyra Dawn');await pg.click('#go');await pg.wait_for_timeout(2000)
    check(R,'character created with chosen name, class and look',await ev(pg,"S.name==='Lyra Dawn'&&S.cls==='ranger'&&S.look.s===3&&S.look.h===4&&S.look.y===1&&S.look.b===true"))
    check(R,'tutorial starts for a new character',await ev(pg,"S.tut===0") and await pg.is_visible('#tut'))
    await pg.screenshot(path='p3_tut.png')
    # walk through tutorial programmatically
    await ev(pg,"P.x+=6");await pg.wait_for_timeout(700);check(R,'tutorial: moving completes step 1',await ev(pg,"S.tut")==1)
    await ev(pg,"cam.yaw+=1");await pg.wait_for_timeout(700);check(R,'tutorial: camera step',await ev(pg,"S.tut")==2)
    await ev(pg,"travel(0,6);talkTo('maren')");await flush(pg);await pg.wait_for_timeout(700);check(R,'tutorial: talking to Maren',await ev(pg,"S.tut")==3)
    await ev(pg,"openPanel('quests')");await pg.wait_for_timeout(700);check(R,'tutorial: journal step',await ev(pg,"S.tut")==4)
    await ev(pg,"closePanel();KILLS++");await pg.wait_for_timeout(700);check(R,'tutorial: combat step',await ev(pg,"S.tut")==5)
    await ev(pg,"S.sx.woodcutting+=20");await pg.wait_for_timeout(700);check(R,'tutorial: gathering step',await ev(pg,"S.tut")==6)
    await ev(pg,"toggleSk()");await pg.wait_for_timeout(700);check(R,'tutorial: skills step',await ev(pg,"S.tut")==7)
    await ev(pg,"toggleSk();openPanel('craft','forge')");await pg.wait_for_timeout(700);check(R,'tutorial: crafting step',await ev(pg,"S.tut")==8)
    await ev(pg,"openPanel('bank')");await pg.wait_for_timeout(700);check(R,'tutorial: banking step',await ev(pg,"S.tut")==9)
    await pg.click('#tutskip');check(R,'tutorial closes and is remembered',await ev(pg,"S.tut")=='done')
    await ev(pg,"tutStart(0)");check(R,'tutorial can be replayed',await pg.is_visible('#tut'));await pg.click('#tutskip')
    check(R,'skip tutorial',await ev(pg,"S.tut")=='done' and not await pg.is_visible('#tut'))
    # existing character asked before replacing
    await ev(pg,"save()");await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(500)
    await pg.fill('#nm','Second One');await pg.click('#go');await pg.wait_for_timeout(300)
    check(R,'creating a new character over a save asks first',await ev(pg,"state")=='menu' and 'Replace' in await pg.text_content('#go'))
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
    b,ctx,pg=await page(p,390,780,mobile=True);await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.wait_for_timeout(800)
    await pg.evaluate("()=>localStorage.clear()");await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(600)
    await pg.evaluate("()=>document.getElementById('creator').scrollIntoView()");await pg.wait_for_timeout(300);await pg.screenshot(path='p3_creator_mobile.png')
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
