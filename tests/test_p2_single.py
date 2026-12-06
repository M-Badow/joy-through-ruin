import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p);await pg.goto('http://127.0.0.1:8766/tests/_t.html');await pg.wait_for_timeout(800)
    # v0.9.5-era save (qv=2, no v) with a quest in progress and a quest item in the bank
    sv={"name":"Mid","cls":"mage","cx":{"mage":5000},"sx":{},"gold":50,"inv":{"copper_ore":3},"bank":{"stolen_ember":1},"eq":{},"q":{"q1":{"st":"active","step":5,"p":0}},"flags":{},"qv":2}
    await pg.evaluate("s=>localStorage.setItem('emberfall-save-v1',s)",json.dumps(sv));await pg.reload();await pg.wait_for_timeout(1000)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(1800)
    check(R,'v0.9.5 save keeps quest progress (no reset)',await ev(pg,"S.q.q1&&S.q.q1.step")==5)
    check(R,'save schema upgraded to the current version',await ev(pg,"S.v===SAVE_V"))
    check(R,'quest item moved from bank to bag by migration',await ev(pg,"have('stolen_ember')===1&&!S.bank.stolen_ember"))
    check(R,'backup made before the upgrade',await ev(pg,"backups().some(b=>b.why.startsWith('before update'))"))
    await ev(pg,"save()");await pg.wait_for_timeout(1200)
    st=await pg.text_content('#svst');check(R,'save status chip shows a recent save',st.startswith('Saved on this device'),st)
    # backup restore
    await ev(pg,"backupSave(S,'test point');S.gold=999;save()")
    n=await ev(pg,"backups().length");await ev(pg,f"restoreBackup({n-1})");await pg.wait_for_timeout(1500)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(1500)
    check(R,'restoring a backup brings back the earlier gold',await ev(pg,"S.gold")==50,await ev(pg,"S.gold"))
    # corrupt save falls back to backup
    await pg.evaluate("()=>localStorage.setItem('emberfall-save-v1','{broken json')");await pg.reload();await pg.wait_for_timeout(1000)
    await pg.click('#loff');await pg.wait_for_timeout(300)
    check(R,'damaged save: Continue offered from the latest backup',await pg.is_visible('#cbtn'))
    await pg.click('#cbtn');await pg.wait_for_timeout(1500)
    check(R,'damaged save: backup loads',await ev(pg,"S&&S.name")=='Mid')
    # newer-version guard
    await ev(pg,"S.v=99;S.gold=1;save()");check(R,'save from a newer version is not overwritten',json.loads(await pg.evaluate("()=>localStorage.getItem('emberfall-save-v1')")).get('gold')!=1)
    await pg.wait_for_timeout(1300);st=await pg.text_content('#svst');check(R,'status explains the newer-version guard',('newer version' in st),st)
    await ev(pg,"S.v=SAVE_V")
    # panels render
    for pn in ['settings','social','bug','report']:
      await ev(pg,f"openPanel('{pn}',{{n:'Someone',to:'Someone'}})");await pg.wait_for_timeout(200)
      check(R,f'{pn} panel opens',await pg.is_visible('#panel'))
    await ev(pg,"openPanel('settings')");await pg.screenshot(path='p2_settings.png')
    # typing in a text box doesn't trigger game keys
    await ev(pg,"openPanel('bug')");await pg.click('#bnote');await pg.keyboard.type('i lost my item');await pg.wait_for_timeout(200)
    check(R,'typing in a text box does not trigger game keys',await ev(pg,"panelKind")=='bug')
    check(R,'error log captures page errors',await ev(pg,"(()=>{setTimeout(()=>{throw new Error('probe')},0);return 1})()") and True)
    await pg.wait_for_timeout(300);check(R,'error appears in the problem report',await ev(pg,"ERRLOG.some(e=>e.includes('probe'))"))
    check(R,'no unexpected page errors',[e for e in pg.errs if 'probe' not in e]==[],pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
