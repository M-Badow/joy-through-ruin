# v0.10.0 Phase 2.4: party management. Roles, ready checks (answers and time-out), leader transfer, party difficulty
# (chosen by the leader, locked while anyone is inside), markers on monsters, damage/heal meter shared through the
# world server, inspection, map pings, dungeon completion summary, removing a member.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    L=await player(b,'Leader','warrior',errs);H=await player(b,'Healer','priest',errs);D=await player(b,'Striker','mage',errs)
    for pg in (L,H,D):await until(pg,"mpOn",20000);await ev(pg,"S.cx[S.cls]=XPT[60];S.flags.hollow=1;S.flags.heroic=1;S.tut='done';P.hp=maxHP()")
    ids={k:await ev(pg,"USER.id") for k,pg in (('L',L),('H',H),('D',D))}
    for pg,n in ((H,'Healer'),(D,'Striker')):
        await ev(L,f"mpSend({{t:'pinv',to:'{n}'}})");await until(pg,"!$('#ask').hidden",10000);await ev(pg,"$('#askY').click()")
    check(R,'a party of three',await until(L,"PARTY.m.length===3",10000))
    # 1. roles
    check(R,'everyone gets a role from their class (warrior tank, priest healer, mage damage)',
          await until(L,f"PARTY.roles['{ids['L']}']==='tank'&&PARTY.roles['{ids['H']}']==='heal'&&PARTY.roles['{ids['D']}']==='dps'",10000),await ev(L,"JSON.stringify(PARTY.roles)"))
    await ev(D,"partyMenu(100,100)");await ev(D,"document.querySelector('#pmenu [data-pq=\"role:tank\"]').click()")
    check(R,'a member can change their own role from the party menu',await until(L,f"PARTY.roles['{ids['D']}']==='tank'",10000))
    await ev(L,"partyUI()")
    check(R,'party frames show role icons',await until(L,f"/🛡/.test(document.querySelector('#party [data-pf=\"{ids['D']}\"]').textContent)",5000))
    await ev(D,"setRole('dps')")
    # 2. ready check: answers
    check(R,'only the leader\'s party menu offers a ready check',await ev(L,"partyMenu(100,100);!!document.querySelector('#pmenu [data-pq=ready]')") and not await ev(H,"partyMenu(100,100);!!document.querySelector('#pmenu [data-pq=ready]')"))
    await ev(L,"document.querySelector('#pmenu [data-pq=ready]').click()");await ev(H,"$('#pmenu').hidden=true")
    check(R,'members are asked if they are ready',await until(H,"!$('#rcbox').hidden",10000) and await until(D,"!$('#rcbox').hidden",10000))
    await ev(H,"$('#rcY').click()")
    check(R,'answers show on the party frames while the check runs',await until(L,f"!!document.querySelector('#party [data-pf=\"{ids['H']}\"] .rc.ok')",8000))
    await ev(D,"$('#rcN').click()")
    check(R,'the result names who is not ready',await until(L,"LOGH.some(l=>/Ready check: not ready - Striker\\./.test(l))",10000),await ev(L,"LOGH.slice(-3)"))
    # 3. ready check: time-out
    await ev(L,"mpSend({t:'pready'})");await until(H,"!$('#rcbox').hidden",10000);await ev(H,"$('#rcY').click()")
    check(R,'after 30 seconds a ready check ends and lists who did not answer',await until(L,"LOGH.some(l=>/Striker \\(no answer\\)/.test(l))",60000),await ev(L,"LOGH.slice(-3)"))
    # 4. leader transfer from the member menu
    await ev(L,f"memberMenu('{ids['H']}',100,100)");await ev(L,"document.querySelector('#pmenu [data-mq=lead]').click()")
    check(R,'the leader can hand leadership to another member',await until(D,f"PARTY.leader==='{ids['H']}'",10000) and await until(L,f"PARTY.leader==='{ids['H']}'",10000))
    check(R,'the old leader loses leader-only options',not await ev(L,"partyMenu(100,100);!!document.querySelector('#pmenu [data-pq=ready]')"))
    await ev(L,"$('#pmenu').hidden=true")
    # 5. difficulty: only the leader, follows the party, locked while someone is inside
    await ev(L,"mpSend({t:'pdiff',hx:1})");await L.wait_for_timeout(1500)
    check(R,'a non-leader cannot change the party difficulty',await ev(D,"!PARTY.hx"))
    await ev(H,"mpSend({t:'pdiff',hx:1})")
    check(R,'the leader sets Heroic for the whole party',await until(D,"PARTY.hx===1",10000) and await ev(D,"wantHx()&&!S.heroic"))
    await ev(D,"travel(600,8)");await until(D,"!!MYINST",15000)
    await ev(H,"mpSend({t:'pdiff',hx:0})");await H.wait_for_timeout(2000)
    check(R,'the difficulty cannot change while a member is inside the dungeon',await ev(L,"PARTY.hx===1") and await until(H,"LOGH.some(l=>/must leave the dungeon/.test(l))",5000))
    await ev(D,"travel(0,6)");await until(D,"!MYINST",15000)
    for pg in (L,H,D):await ev(pg,"travel(600,8)")
    for pg in (L,H,D):await until(pg,"!!MYINST",15000)
    check(R,'the party enters one Heroic instance (level 40-45 monsters for everyone)',len({await ev(pg,"MYINST") for pg in (L,H,D)})==1 and all([await ev(pg,"mons.filter(m=>HOLLOW(m)&&!m.off).every(m=>m.hx>1)") for pg in (L,H,D)]))
    # 6. markers
    sid=await ev(D,"MSID.find(m=>HOLLOW(m)&&!m.d.boss&&!m.off&&!m.dead&&Math.hypot(m.x-600,m.z-8)<40).sid")
    sid2=await ev(D,f"MSID.find(m=>HOLLOW(m)&&!m.d.boss&&!m.off&&!m.dead&&m.sid!=={sid}&&Math.hypot(m.x-600,m.z-8)<60).sid")
    await ev(D,f"P.target=MSID[{sid}]");await D.wait_for_timeout(800)
    check(R,'the target frame offers markers in a party',await until(D,"!$('#tMark').hidden&&document.querySelectorAll('#tMark button').length===5",5000))
    await ev(D,"document.querySelector('#tMark [data-mk=\"1\"]').click()")
    check(R,'a skull marker shows for the whole party',await until(L,f"markOf(MSID[{sid}])===1",8000) and await until(H,f"markOf(MSID[{sid}])===1",8000))
    await D.wait_for_timeout(600)   # the server takes one marker every 250 ms from a player
    await ev(D,f"markSet(MSID[{sid2}],1)")
    check(R,'each marker is on one monster at a time',await until(L,f"markOf(MSID[{sid2}])===1&&markOf(MSID[{sid}])===0",60000))
    # 7. meter
    await ev(D,f"(()=>{{const m=MSID[{sid}];m.max=1e6;m.hp=1e6;dealDmg(m,300,false)}})()")
    check(R,'damage done is shared with the party meter',await until(L,f"PMET['{ids['D']}']&&PMET['{ids['D']}'].d>=300",15000),await ev(L,"JSON.stringify(PMET)"))
    await ev(L,"METERON=true;partyUI()")
    check(R,'the damage meter lists every member',await ev(L,"document.querySelectorAll('#party .meter .mr').length===3&&/Striker/.test($('#party .meter').textContent)"))
    await ev(H,"mpSend({t:'pmreset'})")
    check(R,'the leader can reset the meter for everyone',await until(D,"METER.d===0",10000))
    # 8. inspect
    await ev(L,f"memberMenu('{ids['D']}',100,100)");await ev(L,"document.querySelector('#pmenu [data-mq=insp]').click()")
    check(R,'inspecting a member shows their class, level and gear',await ev(L,"!$('#insp').hidden&&/Mage · level 60/.test($('#insp').textContent)&&/Weapon/.test($('#insp').textContent)"),await ev(L,"$('#insp').textContent"))
    # 9. map ping
    await ev(H,"mapPing(10,20)")
    check(R,'a map ping reaches the party',await until(L,"PINGS.some(p=>p.n==='Healer'&&p.x===10)",8000) and await ev(L,"LOGH.some(l=>/Healer pinged the map/.test(l))"))
    # 10. completion summary when the last boss falls
    await ev(D,"mons.filter(q=>q.d.boss&&HOLLOW(q)).forEach(q=>{q.dead=true});RUN.credited=[myId(),...PARTY.m.map(p=>p.id)].filter((u,i,a)=>a.indexOf(u)===i);runCheck(mons.find(q=>q.d.boss&&HOLLOW(q)))")
    check(R,'clearing the dungeon shows a summary with time, difficulty and every member',await ev(D,"!$('#dsum').hidden&&/cleared · Heroic/.test($('#dsum').textContent)&&document.querySelectorAll('#dsum tr').length===4"),await ev(D,"$('#dsum').textContent"))
    # 11. remove a member
    await ev(H,f"memberMenu('{ids['D']}',100,100)");await ev(H,"document.querySelector('#pmenu [data-mq=kick]').click()")
    check(R,'the leader can remove a member',await until(D,"PARTY.m.length===0",10000) and await until(L,"PARTY.m.length===2",10000))
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors','Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
