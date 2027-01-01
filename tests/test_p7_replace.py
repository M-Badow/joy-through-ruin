# A saved character must never be replaced by accident from the title screen.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
SV={"name":"Hero","cls":"mage","cx":{"mage":50000},"sx":{},"gold":777,"inv":{},"bank":{},"eq":{},"q":{},"flags":{},"qv":2}
async def title(pg):
    await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.wait_for_timeout(600)
    await pg.evaluate("s=>{localStorage.clear();localStorage.setItem('emberfall-save-v1',s)}",json.dumps(SV));await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(500)
saved=lambda pg: pg.evaluate("JSON.parse(localStorage.getItem('emberfall-save-v1')).name")
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await title(pg)
    check(R,'with a saved character, Continue is shown and the new-character form is hidden',await pg.is_visible('#cbtn') and not await pg.is_visible('#go') and not await pg.is_visible('#classes'))
    await pg.screenshot(path='p7_title_saved.png')
    await pg.click('#newopen');await pg.wait_for_timeout(300)
    check(R,'"Create a new character instead" shows the form with a replace warning',await pg.is_visible('#go') and 'replaces Hero' in await pg.text_content('#cont'))
    await pg.fill('#nm','Newbie');await pg.press('#nm','Enter');await pg.wait_for_timeout(300);await pg.press('#nm','Enter');await pg.wait_for_timeout(300);await pg.press('#nm','Enter');await pg.wait_for_timeout(600)
    check(R,'pressing Enter (even repeatedly) never replaces the saved character',await saved(pg)=='Hero' and await pg.is_visible('#go'))
    await ev(pg,"$('#go').dataset.sure='';$('#go').textContent='Begin adventure'")
    await pg.click('#go');await pg.wait_for_timeout(500)
    check(R,'first click only asks',await saved(pg)=='Hero' and 'Replace Hero' in await pg.text_content('#go'))
    await pg.screenshot(path='p7_title_confirm.png')
    await pg.wait_for_timeout(8600)
    check(R,'the question expires after 8 seconds',await pg.text_content('#go')=='Begin adventure')
    await pg.click('#go');await pg.wait_for_timeout(500);check(R,'after expiry a click asks again',await saved(pg)=='Hero')
    await pg.click('#newback');await pg.wait_for_timeout(300)
    check(R,'"Keep Hero" hides the form again',not await pg.is_visible('#go'))
    await pg.click('#newopen');await pg.wait_for_timeout(300);await pg.fill('#nm','Newbie');await ev(pg,"$('#go').click();$('#go').click()")  # both clicks at once: on the slow software-rendered test machine two separate clicks can take longer than the 8 s window
    check(R,'two deliberate clicks replace the character',await until(pg,"typeof S!=='undefined'&&!!S&&S.name==='Newbie'",20000),await ev(pg,"[typeof S!=='undefined'&&S&&S.name,typeof state!=='undefined'&&state]"))
    check(R,'the replaced character is kept as a backup',await ev(pg,"backups().some(b=>b.why==='replaced by a new character'&&JSON.parse(b.d).name==='Hero')"))
    await title(pg);await pg.click('#cbtn');await pg.wait_for_timeout(1500)
    check(R,'Continue loads the saved character',await ev(pg,"S.name==='Hero'&&S.gold===777"))
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
