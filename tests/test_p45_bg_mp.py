# v0.12.8 Phase 6: the Cinder Fields online (a 1 v 1 match on a test server: BG_MIN=1, BG_WAIT=0, BG_WIN=60). The queue
# forms two teams, both players share the match's field, standing at a brazier captures it and scores, hits between the
# teams count and a kill scores 10, and the match ends with a winner for both.
import asyncio,sys,json,subprocess
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
WALK="(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})"
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server('--var BG_MIN:1 --var BG_WAIT:0 --var BG_WIN:60'): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Fieldred','warrior',errs);B=await player(b,'Fieldblue','mage',errs)
    for i,pg in enumerate((A,B)):await until(pg,"mpOn",20000);await ev(pg,f"S.cx[S.cls]=XPT[30];S.tut='done';P.hp=maxHP();travel({20+i*3},30)")
    for k in range(5):
        for i,pg in enumerate((A,B)):await ev(pg,f"travel({20+i*3}+{k}*.4,30)")
        await A.wait_for_timeout(700)
    await ev(A,"bgQueue()");await until(A,"BGQ||!!BGM",10000)
    await ev(B,"bgQueue()")
    check(R,'two queued players are put into one match, on different teams',all([await until(pg,"!!BGM",20000) for pg in (A,B)]) and await ev(A,"BGM.team")!=await ev(B,"BGM.team"))
    check(R,'both arrive in the Cinder Fields and share the match',all([await until(pg,"!!MYINST&&dunKey()==='Cinder Fields'",20000) for pg in (A,B)]) and len({await ev(pg,"MYINST") for pg in (A,B)})==1)
    # A goes to the west brazier and holds it
    await ev(A,f"{WALK}(2974,-67)");await ev(B,f"{WALK}(3000,-60)")
    tA=await ev(A,"BGM.team")
    check(R,'standing at a brazier for 5 seconds captures it for your team',await until(B,f"BGM&&BGM.own[0]==='{tA}'",30000),await ev(B,"JSON.stringify(BGM&&{own:BGM.own,cap:BGM.cap,s:BGM.s})"))
    check(R,'a held brazier scores for its team',await until(B,f"BGM&&BGM.s['{tA}']>=3",20000),await ev(B,"JSON.stringify(BGM&&BGM.s)"))
    # A defeats B
    bid=await ev(A,"Object.keys(BGM.teams).find(u=>u!==myId())")
    await ev(B,"P.hp=Math.min(P.hp,60)")
    k0=await ev(A,f"BGM.s[BGM.team]")
    for _ in range(40):
        if await ev(B,"LOGH.some(l=>/defeated you\\. You rejoin/.test(l))"):break
        await ev(A,f"(()=>{{const r=MPL['{bid}'];P.dead=false;P.hp=maxHP();if(r&&r.g)dealDmg(r,400)}})()");await A.wait_for_timeout(300)
    check(R,'hits between the teams count: the defeated player is sent back to camp',await until(B,"LOGH.some(l=>/defeated you\\. You rejoin the fight at your camp/.test(l))",10000),await ev(A,f"(()=>{{const r=MPL['{bid}'];return JSON.stringify({{r:!!r,g:!!(r&&r.g),kind:r&&r.kind,ok:pvpOK(r),pos:r&&[Math.round(r.x),Math.round(r.z)],me:[Math.round(P.x),Math.round(P.z)],inb:bgIn()}})}})()"))
    check(R,'everyone in the match hears about the kill',all([await until(pg,"LOGH.some(l=>/defeated Fieldblue \\(\\+10/.test(l))",10000) for pg in (A,B)]))
    check(R,'the match ends at the winning score and both players get the result',all([await until(pg,f"!BGM&&LOGH.some(l=>/{'Red' if tA=='r' else 'Blue'} team wins/.test(l))",60000) for pg in (A,B)]))
    check(R,'the winner gets 3 marks of valor and the other player 1',await ev(A,"haveAll('valor_mark')")==3 and await ev(B,"haveAll('valor_mark')")==1)
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
