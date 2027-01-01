# v0.12.0 Phase 6: the Sunken Temple online. The dungeon finder builds a group for it, the group shares one private
# instance, a boss mechanic cast by one player reaches the others, and a group clear earns the group achievement.
import asyncio,sys,json,subprocess
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def lfg(pg,ds,roles):
    await ev(pg,f"LFGF={{ds:{json.dumps({d:True for d in ds})},hx:0,roles:{json.dumps({r:True for r in roles})}}};lfgOpen()")
    await ev(pg,"document.querySelector('#pc [data-act=lfgjoin]').click()")
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    T=await player(b,'Tanky','warrior',errs);H=await player(b,'Mender','priest',errs);D=await player(b,'Blaster','mage',errs)
    for i,pg in enumerate((T,H,D)):await until(pg,"mpOn",20000);await ev(pg,f"S.cx[S.cls]=XPT[36];S.tut='done';P.hp=maxHP();travel({20+i*3},30)")
    # the world server raises a shown level by at most 10 per position update: take a few small steps so it reaches 36
    for k in range(10):
        for i,pg in enumerate((T,H,D)):await ev(pg,f"travel({20+i*3}+{k}*.4,30)")
        await T.wait_for_timeout(700)
    check(R,'the Sunken Temple can be chosen in the dungeon finder at level 36',await ev(T,"!lfgReason(LFGD.find(d=>d[0]==='Sunken Temple'))"))
    await lfg(T,['Sunken Temple'],['tank']);await lfg(H,['Sunken Temple'],['heal']);await lfg(D,['Sunken Temple'],['dps'])
    check(R,'a group is offered to all three',all([await until(pg,"!$('#lfgbox').hidden",15000) for pg in (T,H,D)]))
    for pg in (T,H,D):await ev(pg,"$('#lfgY').click()")
    check(R,'everyone is teleported into the Sunken Temple',all([await until(pg,"dunKey()==='Sunken Temple'",20000) for pg in (T,H,D)]))
    for pg in (T,H,D):await until(pg,"!!MYINST",15000)
    check(R,'the group shares one instance',len({await ev(pg,"MYINST") for pg in (T,H,D)})==1)
    # the bosses are shared: a kill in one game is a kill for the whole group
    for pg in (T,H,D):await ev(pg,"travel(1400,-60)")
    await T.wait_for_timeout(2500)
    for _ in range(12):
        await ev(T,"(()=>{const m=mons.find(q=>q.type==='coralback');if(!m.dead){P.target=m;hitMon(m,40)}})()");await T.wait_for_timeout(500)
    check(R,'Coralback killed by one member is dead for the others in the instance',all([await until(pg,"mons.find(q=>q.type==='coralback').dead",15000) for pg in (H,D)]))
    # clear: the group achievement and weekly objective for each member
    for pg in (T,H,D):await ev(pg,"RUN={id:MYINST,t0:performance.now()-60000,done:false,hx:0};mons.filter(q=>q.x>1300&&q.d.boss).forEach(q=>{q.dead=true;q.hp=0});METER.rows=undefined")
    for pg in (T,H,D):await ev(pg,"(()=>{const m=mons.find(q=>q.type==='drowned_oracle');S.gold=0;dunComplete(dunAt(m.x),3,0);S.bk=S.bk||{};S.bk.drowned_oracle=1;achCheck()})()")
    r=[json.loads(await ev(pg,"JSON.stringify({g:S.gold,a:!!(S.ach&&S.ach.st_party),w:!!(S.wk&&S.wk.done['The Sunken Temple'])})")) for pg in (T,H,D)]
    check(R,'each member gets the completion reward, the weekly bonus and the group achievement',all(x=={'g':1050,'a':True,'w':True} for x in r),r)
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
