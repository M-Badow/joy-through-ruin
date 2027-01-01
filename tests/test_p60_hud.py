# v0.16.4: the portrait is cheap (no second shadow pass, every 3 s or on a change of gear) and the world boss banner, the
# target frame, the player frame, the minimap, its clock and the quest tracker keep clear of each other at every size.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
HOOK="""(()=>{const o=renderer.render.bind(renderer);window.__pr=[];renderer.render=(s,c)=>{if(c===pCam)__pr.push([performance.now(),renderer.shadowMap.autoUpdate]);return o(s,c)};pT=0;1})()"""
NEAR="(()=>{const q=mons.filter(m=>!m.dead&&!m.d.boss&&!inDungeon(m.x))[0];P.x=q.x+8;P.z=q.z;S.hp=1e6;setTarget(q);hud();$('#wbbar').textContent='x'})()"
RECT="""JSON.stringify((()=>{const w=$('#wbbar');wbTick();const nar=innerWidth<=700,tgt=!$('#tf').hidden;if(!(nar&&tgt)){w.hidden=false;if(!nar)w.textContent="⚔ Vael'zhar, the Storm Tyrant is awake in the western Outlands · 100% · 18 min left";else w.textContent="⚔ Vael'zhar awake · 100% · 18 min"}
 const r={};for(const i of['pf','tf','wbbar','mm','wclock','tracker']){const e=$('#'+i),b=e.getBoundingClientRect();if(e.hidden||b.width<2||b.height<2)continue;r[i]=[b.left,b.top,b.right,b.bottom]}
 const o=[],k=Object.keys(r);for(let a=0;a<k.length;a++)for(let b=a+1;b<k.length;b++){if(k[a]==='mm'&&k[b]==='wclock')continue;const p=r[k[a]],q=r[k[b]],x=Math.min(p[2],q[2])-Math.max(p[0],q[0]),y=Math.min(p[3],q[3])-Math.max(p[1],q[1]);if(x>2&&y>2)o.push(k[a]+'/'+k[b])}
 return{o,tgt,out:Object.keys(r).filter(i=>r[i][0]<0||r[i][2]>innerWidth+1),seen:Object.keys(r)}})())"""
async def main():
  build();serve();errs=[]
  async with async_playwright() as p:
    for i,(w,h,m) in enumerate(((833,906,False),(1110,700,False),(1920,1080,False),(600,800,False),(390,844,True),(844,390,True))):
      b,ctx,pg=await page(p,w,h,mobile=m);await start(pg,'ranger');await flush(pg)
      if i==0:
        await ev(pg,HOOK);await until(pg,"__pr.length>0",60000)
        check(R,'the portrait is drawn without a second shadow pass',await ev(pg,"__pr.every(x=>x[1]===false)&&renderer.shadowMap.autoUpdate===true"))
        px=await ev(pg,"(()=>{const d=pcx.getImageData(0,0,96,96).data;const s=new Set();for(let i=0;i<d.length;i+=16)s.add(d[i]+','+d[i+1]+','+d[i+2]);return s.size})()")
        check(R,'the portrait shows a picture',px>8,px)
        n=await ev(pg,"(()=>{const f=[];pT=3;const a=__pr.length;for(let i=0;i<28;i++)portrait(.1);f.push(__pr.length-a);for(let i=0;i<4;i++)portrait(.1);f.push(__pr.length-a);return f})()")
        check(R,'it is redrawn every 3 seconds, not twice a second',n==[0,1],n)
        n=await ev(pg,"(()=>{pT=3;const a=__pr.length;portrait(.01);const x=__pr.length-a;S.eq.head='iron_helm';portrait(.01);const y=__pr.length-a;portrait(.01);return[x,y,__pr.length-a]})()")
        check(R,'a change of gear shows at once',n==[0,1,1],n)
        n=await ev(pg,"(()=>{pT=3;const a=__pr.length;buildPlayer();portrait(.01);return __pr.length-a})()")
        check(R,'so does a new figure',n==1,n)
      nm=f'{w}x{h}'+(' touch' if m else '')
      await pg.wait_for_timeout(3000);d=json.loads(await ev(pg,RECT))
      check(R,f'{nm}: banner, frames, minimap, clock and tracker keep clear',not d['o'] and not d['out'],d)
      await ev(pg,NEAR);await until(pg,"!$('#tf').hidden",30000);await pg.wait_for_timeout(5000);d=json.loads(await ev(pg,RECT))
      check(R,f'{nm}: also with a target',d['tgt'] and not d['o'] and not d['out'],d)
      errs+=pg.errs;await b.close()
  check(R,'no page errors',not errs,errs[:3])
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
