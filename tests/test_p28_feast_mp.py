# v0.11.1 Phase 4: group feasts. A feast eaten in a party gives Well fed to party members within 35 m (through the
# world server); players outside the party or far away get nothing, and the server only relays real feasts.
import asyncio,sys,json,subprocess
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def main():
  build();build_mp();serve()
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Chef','warrior',errs);c=await player(b,'Guest','priest',errs);o=await player(b,'Stranger','mage',errs)
    check(R,'three players connected',await until(a,"mpOn",20000) and await until(c,"mpOn",20000) and await until(o,"mpOn",20000))
    cid=await ev(c,"USER.id");await ev(a,f"mpSend({{t:'pinv',id:'{cid}'}})");await until(c,"!$('#ask').hidden",60000);await ev(c,"$('#askY').click()")
    check(R,'Chef and Guest form a party',await until(a,"PARTY.m.length===2",90000))
    for pg,z in ((a,6),(c,9),(o,10)): await ev(pg,f"travel(0,{z})")
    await a.wait_for_timeout(2500)
    await ev(a,"S.bf={};S.inv.hearth_feast=2;useItem('hearth_feast')")
    check(R,'the cook is Well fed',await ev(a,"bfOn('fed')"))
    check(R,'a party member nearby is Well fed too',await until(c,"bfOn('fed')&&S.bf.fedv===1",30000))
    await o.wait_for_timeout(1500)
    check(R,'a player outside the party is not',not await ev(o,"bfOn('fed')"))
    # far away: no share
    await ev(c,"S.bf={};(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})(0,-121)")   # in steps: the world server rolls back long jumps;await a.wait_for_timeout(2500);await ev(a,"useItem('hearth_feast')");await c.wait_for_timeout(3000)
    check(R,'a party member far away is not fed',not await ev(c,"bfOn('fed')"))
    # the server relays only real feasts
    await ev(c,"(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})(0,9)");await a.wait_for_timeout(6000);await ev(a,"mpSend({t:'feast',k:'trout'})");await c.wait_for_timeout(2500)
    check(R,'the server ignores a feast message for food that is not a feast',not await ev(c,"bfOn('fed')"))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
