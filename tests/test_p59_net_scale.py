# v0.16.1 Phase 10 part 2: the world-server changes made after the load test, checked with real game clients.
#  - positions go often to players within view and only every few seconds to players far away
#  - several positions arrive together in one message (sb)
#  - a player with nobody in view is told to send once a second; with someone near, five times a second
#  - a player who changes group goes into the new group's copy of a dungeon, not back into the old group's
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
COUNT="""(()=>{window.__pc={};window.__sb=0;const f=mpState;mpState=(r,s)=>{window.__pc[r.id]=(window.__pc[r.id]||0)+1;return f(r,s)};
 const h=mpMsg;mpMsg=m=>{if(m&&m.t==='sb')window.__sb++;return h(m)};return 1})()"""
async def walk(pg,tx,tz,secs=40):
  # walk at about 15 m/s (the server allows 24), so the speed check never fires
  for _ in range(int(secs*4)):
    d=await ev(pg,f"(()=>{{const dx={tx}-P.x,dz={tz}-P.z,d=Math.hypot(dx,dz);if(d<2)return 0;const s=Math.min(1,3.6/d);travel(P.x+dx*s,P.z+dz*s);return d}})()")
    if not d:return True
    await pg.wait_for_timeout(250)
  return False
async def wiggle(pg,secs):
  x0,z0=await ev(pg,"[P.x,P.z]")
  for k in range(int(secs*4)):
    await ev(pg,f"travel({x0}+Math.sin({k}/3)*3,{z0}+Math.cos({k}/3)*3)");await pg.wait_for_timeout(250)
async def main():
  build();build_mp();serve()
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Near','warrior',errs);B=await player(b,'Mover','priest',errs);C=await player(b,'Faraway','ranger',errs)
    for pg in (A,B,C):await until(pg,"mpOn",20000)
    # C walks well out of view (more than 240 m)
    x0,z0=await ev(C,"[P.x,P.z]")
    check(R,'the far player walks more than 240 m away',await walk(C,x0+300,z0,60))
    await A.wait_for_timeout(2500)
    ida,idb,idc=await ev(A,"myId()"),await ev(B,"myId()"),await ev(C,"myId()")
    check(R,'a player with nobody in view is told to send once a second',await until(C,"MPI===1",8000),await ev(C,"MPI"))
    check(R,'a player with someone in view sends five times a second',await ev(A,"MPI")==0.2,await ev(A,"MPI"))
    # count what A receives while B (near) and C (far) both move for ten seconds
    await ev(A,COUNT);t0=await ev(A,"performance.now()")
    await asyncio.gather(wiggle(B,10),wiggle(C,10))
    pc=json.loads(await ev(A,"JSON.stringify(window.__pc)"));nb,nc=pc.get(idb,0),pc.get(idc,0)
    el=(await ev(A,"performance.now()")-t0)/1000   # the walk takes longer than ten seconds on a slow machine
    check(R,'positions of a nearby mover arrive often',nb>=12,[nb,nc,round(el,1)])
    # one every 3 seconds (plus one either side); at the nearby rate it would be about 4 a second (the far mover walks too)
    check(R,'positions of a far mover arrive only every few seconds',1<=nc<=el/3+2 and nc*3<nb,[nb,nc,round(el,1)])
    check(R,'positions arrive gathered in one message (sb)',await ev(A,"window.__sb")>0,await ev(A,"window.__sb"))
    # group change: A and B go into Cinder Hollow together and leave; A then joins C's new group and follows C in
    await walk(C,x0,z0,60)
    await ev(A,f"mpSend({{t:'pinv',id:'{idb}'}})");await until(B,"!$('#ask').hidden",8000);await ev(B,"$('#askY').click()")
    check(R,'Near and Mover form a party',await until(A,f"PARTY.m.some(x=>x.id==='{idb}')",10000))
    await ev(A,"mpSend({t:'ienter',d:'Cinder Hollow',hx:0})");await until(A,"!!MYINST",10000);i1=await ev(A,"MYINST")
    await ev(B,"mpSend({t:'ienter',d:'Cinder Hollow',hx:0})");await until(B,"!!MYINST",10000)
    check(R,'the first group shares one copy of the dungeon',await ev(B,"MYINST")==i1 and i1,[i1,await ev(B,"MYINST")])
    for pg in (A,B):await ev(pg,"mpSend({t:'ileave'})")
    await ev(A,"mpSend({t:'pleave'})");await A.wait_for_timeout(1500)
    await ev(C,f"mpSend({{t:'pinv',id:'{ida}'}})");await until(A,"!$('#ask').hidden",8000);await ev(A,"$('#askY').click()")
    check(R,"Near joins Faraway's new party",await until(C,f"PARTY.m.some(x=>x.id==='{ida}')",10000))
    await ev(C,"mpSend({t:'ienter',d:'Cinder Hollow',hx:0})");await until(C,"!!MYINST",10000);i2=await ev(C,"MYINST")
    await ev(A,"MYINST=null;mpSend({t:'ienter',d:'Cinder Hollow',hx:0})");await until(A,"!!MYINST",10000)
    check(R,"after changing group, a player enters the new group's copy (not the old one)",await ev(A,"MYINST")==i2 and i2!=i1,[i1,i2,await ev(A,"MYINST")])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
