import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
async def shot(p,w,h,name,setup):
    b,ctx,pg=await page(p,w,h,mobile=True);await start(pg,'mage');await ev(pg,setup);await pg.wait_for_timeout(900);await pg.screenshot(path=name);return b,pg
async def main():
  build();serve()
  async with async_playwright() as p:
    setup="S.tut='done';tutShow();for(const k in S.sx)S.sx[k]=XPT[20];S.q.q1={st:'active',step:0,p:0};S.q.q3={st:'active',step:0,p:0};S.trk='q1';tracker();P.x=-9;P.z=-4.5"
    b,pg=await shot(p,390,844,'p3_mobile_portrait.png',setup)
    check(R,'phone: only the tracked quest shows',await ev(pg,"document.querySelectorAll('#tracker [data-q]').length")==1)
    check(R,'phone: chat collapsed by default',await ev(pg,"document.body.classList.contains('chatmin')"))
    check(R,'phone: interact prompt says Tap',(await pg.text_content('#prompt')).startswith('Tap'),await pg.text_content('#prompt'))
    sizes=await ev(pg,"[...document.querySelectorAll('#menu .ib,.ab')].map(e=>{const r=e.getBoundingClientRect();return Math.min(r.width,r.height)}).filter(v=>v>0)")
    check(R,'phone: buttons at least 44 px',min(sizes)>=43.5,min(sizes))
    await pg.tap('#chatp');await pg.wait_for_timeout(200);check(R,'phone: tapping chat expands it',not await ev(pg,"document.body.classList.contains('chatmin')"))
    await pg.tap('#chatp')
    await ev(pg,"talkTo('torvald')");await pg.wait_for_timeout(700);await pg.screenshot(path='p3_mobile_dialog.png');await ev(pg,"closeDlg()")
    check(R,'no page errors (portrait)',not pg.errs,pg.errs[:3]);await b.close()
    b,pg=await shot(p,844,390,'p3_mobile_landscape.png',setup)
    ov=await ev(pg,"(()=>{const ids=['#pf','#mm','#tracker','#chatp','#bar','#menu','#joy'];const r=ids.map(i=>[i,document.querySelector(i).getBoundingClientRect()]).filter(x=>x[1].width>0);const o=[];for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i][1],b=r[j][1];if(a.left<b.right-2&&b.left<a.right-2&&a.top<b.bottom-2&&b.top<a.bottom-2)o.push(r[i][0]+'/'+r[j][0])}return o})()")
    check(R,'landscape phone: main HUD pieces do not overlap',ov==[],ov)
    check(R,'no page errors (landscape)',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
