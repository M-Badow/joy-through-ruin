# v0.10.0 Phase 2.5: dungeon finder. Requirements, queue and leave, role matching into a group of three, decline keeps
# the others queued, everyone accepts and is teleported into one instance with the right difficulty, teleport back,
# replacement for a party that lost a member (a queued party is a premade).
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def lfg(pg,ds,roles,hx=0):
    await until(pg,"mpOn",120000)
    await ev(pg,f"LFGF={{ds:{json.dumps({d:True for d in ds})},hx:{hx},roles:{json.dumps({r:True for r in roles})}}};lfgOpen()")
    await ev(pg,"document.querySelector('#pc [data-act=lfgjoin]').click()")
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    T=await player(b,'Tanky','warrior',errs);H=await player(b,'Mender','priest',errs);D=await player(b,'Blaster','mage',errs)
    for i,pg in enumerate((T,H,D)):await until(pg,"mpOn",180000);await ev(pg,f"S.cx[S.cls]=XPT[60];S.flags.hollow=1;S.tut='done';P.hp=maxHP();travel({20+i*3},30)")
    # 1. requirements in the panel
    await until(D,"mpOn",120000);await ev(D,"S.flags.hollow=0;lfgOpen()")
    check(R,'a dungeon you have not unlocked is greyed out with the reason',await ev(D,"!!document.querySelector('#pc [data-act=\"lfgd:Cinder Hollow\"][disabled]')&&/Warden Ilsa/.test($('#pc').textContent)"))
    check(R,'sealed dungeons are greyed out',await ev(D,"!!document.querySelector('#pc [data-act=\"lfgd:Frostforge Halls\"][disabled]')&&/Sealed until the level cap rises/.test($('#pc').textContent)"))
    await ev(D,"S.flags.hollow=1;S.cx.mage=XPT[30];refreshPanel()")
    check(R,'a dungeon above your level shows the level needed',await ev(D,"!!document.querySelector('#pc [data-act=\"lfgd:Rimeheart Caves\"][disabled]')&&/Level 55\\+ \\(you are 30\\)/.test($('#pc').textContent)"))
    await ev(D,"S.cx.mage=XPT[60];closePanel()")
    # 2. join and leave
    await lfg(T,['Cinder Hollow'],['tank'])
    check(R,'joining the queue',await until(T,"LFGQ&&LFGQ.q",40000) and await ev(T,"/In the queue/.test($('#pc').textContent)"))
    await ev(T,"document.querySelector('#pc [data-act=lfgleave]').click()")
    check(R,'leaving the queue',await until(T,"!LFGQ",40000))
    # 3. a group forms from tank, healer, damage; one declines
    await lfg(T,['Cinder Hollow'],['tank']);await lfg(H,['Cinder Hollow','Rimeheart Caves'],['heal','dps']);
    await T.wait_for_timeout(1500)
    check(R,'two players are not a group yet',await ev(T,"$('#lfgbox').hidden"))
    await lfg(D,['Cinder Hollow'],['dps'])
    check(R,'a tank, a healer and a damage dealer are offered a group',all([await until(pg,"!$('#lfgbox').hidden",60000) for pg in (T,H,D)]))
    check(R,'each player is told their role (the flexible priest heals)',await ev(H,"LFGPROP.role==='heal'") and await ev(T,"LFGPROP.role==='tank'") and await ev(D,"/Damage/.test($('#lfgbox').textContent)"))
    await ev(D,"$('#lfgN').click()")
    check(R,'a player who declines leaves the queue',await until(D,"!LFGQ",40000))
    check(R,'the others keep their place in the queue',await until(T,"LFGQ&&LFGQ.q&&!LFGQ.prop&&$('#lfgbox').hidden",40000) and await until(H,"LFGQ&&LFGQ.q",40000))
    # 4. everyone accepts: party, roles, teleport into one instance
    pos=await ev(T,"[P.x,P.z]")
    await lfg(D,['Cinder Hollow'],['dps'])
    for pg in (T,H,D):await until(pg,"!$('#lfgbox').hidden",60000)
    for pg in (T,H,D):await ev(pg,"$('#lfgY').click()")
    check(R,'when everyone accepts the group becomes a party with roles',await until(T,"PARTY.m.length===3",60000) and await ev(T,"PARTY.roles[USER.id]==='tank'&&Object.values(PARTY.roles).sort().join()==='dps,heal,tank'"),await ev(T,"JSON.stringify(PARTY)"))
    check(R,'everyone is teleported into the dungeon',all([await until(pg,"dunKey()==='Cinder Hollow'",60000) for pg in (T,H,D)]))
    for pg in (T,H,D):await until(pg,"!!MYINST",60000)
    check(R,'the group shares one instance',len({await ev(pg,"MYINST") for pg in (T,H,D)})==1)
    check(R,'the finder remembers where you came from',await ev(T,f"S.lfgRet&&Math.hypot(S.lfgRet.x-{pos[0]},S.lfgRet.z-{pos[1]})<1"))
    # 5. a member leaves; the party queues for a replacement (party = premade)
    await ev(D,"mpSend({t:'pleave'})");await until(T,"PARTY.m.length===2",60000)
    await ev(D,"lfgBack()")
    check(R,'teleport back returns you to where you were',await until(D,"!inDungeon(P.x)&&!S.lfgRet",40000))
    R4=await player(b,'Ranger','ranger',errs);await until(R4,"mpOn",180000);await ev(R4,"S.cx[S.cls]=XPT[60];S.flags.hollow=1;S.tut='done';P.hp=maxHP();travel(40,30)")
    await ev(T,"lfgOpen()")
    check(R,'the leader of a short party in a dungeon can look for a replacement',await ev(T,"!!document.querySelector('#pc [data-act=lfgrepl]')"))
    await ev(T,"document.querySelector('#pc [data-act=lfgrepl]').click()")
    check(R,'the party is queued together',await until(T,"LFGQ&&LFGQ.q",40000) and await until(H,"LFGQ&&LFGQ.q",40000))
    await R4.wait_for_timeout(15000)   # the server must hear of the new level first
    await lfg(R4,['Cinder Hollow'],['dps'])
    for pg in (T,H,R4):await until(pg,"!$('#lfgbox').hidden",60000)
    for pg in (T,H,R4):
      if not await ev(pg,"!!$('#lfgY')"):print('no offer:',await ev(pg,"JSON.stringify([S.name,mpOn,LFGQ,LFGPROP,PARTY.m.length,MYINST,S.cx[S.cls],S.flags.hollow,LOGH.slice(-5)])"))
    for pg in (T,H,R4):await ev(pg,"$('#lfgY').click()")
    check(R,'the replacement joins the existing party',await until(T,"PARTY.m.length===3",60000) and await ev(T,"PARTY.m.some(p=>p.n==='Ranger')"))
    check(R,'the replacement is teleported into the same instance',await until(R4,"!!MYINST",20000) and await ev(R4,"MYINST")==await ev(T,"MYINST"))
    check(R,'members already inside stay where they are',await ev(T,"dunKey()==='Cinder Hollow'"))
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors','Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
