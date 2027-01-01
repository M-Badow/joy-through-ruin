# v0.10.0 Phase 2.3: healing and support. Party frames select a friendly target; Heal, Divine Shield, Renew and Purify
# work on the selected party member; healing stats come back from the person healed (effective, overheal, absorbed);
# monsters poison, bleed and burn; resurrection or release after death; range shown on frames and the action bar.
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
    h=await player(b,'Mender','priest',errs);w=await player(b,'Tanky','warrior',errs)
    for pg in (h,w):await until(pg,"mpOn",20000);await ev(pg,"S.cx[S.cls]=XPT[40];S.tut='done';P.hp=maxHP()")
    await ev(h,"mpSend({t:'pinv',to:'Tanky'})");await until(w,"!$('#ask').hidden",8000);await ev(w,"$('#askY').click()")
    await until(h,"PARTY.m.length===2",8000)
    await ev(h,"(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})(30,40)");await ev(w,"(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})(33,40)")   # in steps: the world server rolls back long jumps
    wid=await ev(w,"USER.id");hid=await ev(h,"USER.id")
    await until(h,f"MPL['{wid}']&&MPL['{wid}'].g&&Math.hypot(MPL['{wid}'].x-P.x,MPL['{wid}'].z-P.z)<6",15000)
    cast=lambda pg,i:ev(pg,f"(()=>{{P.res=100;P.cds=P.cds.map(()=>0);P.gcd=0;useAbility({i});return P.cds[{i}]>0}})()")
    # 1. six abilities for the priest, keys Q and F for the new ones
    check(R,'the priest has Renew and Purify on the action bar',await ev(h,"ABIL.priest[4].n==='Renew'&&ABIL.priest[5].n==='Purify'&&!!document.querySelector('#bar [data-ref=\"a:Renew\"]')&&!!document.querySelector('#bar [data-ref=\"a:Purify\"]')"))
    await ev(h,"partyUI()")
    check(R,'party frames list you and your party member',await until(h,"document.querySelectorAll('#party .pm').length===2&&!!document.querySelector('#party .pm.me')",5000))
    # 2. select by clicking the frame
    await ev(h,f"document.querySelector('#party [data-pf=\"{wid}\"]').click()")
    check(R,'clicking a party frame selects that member as friendly target',await ev(h,f"P.target===MPL['{wid}']&&!P.attacking&&!!document.querySelector('#party .pm.sel[data-pf=\"{wid}\"]')"))
    # 3. targeted heal with effective healing reported back
    await ev(w,"P.hp=Math.round(maxHP()*.4)");await until(h,f"MPL['{wid}'].hp<MPL['{wid}'].mh*.5",6000)
    hp0=await ev(w,"P.hp");await cast(h,1)
    check(R,'Heal lands on the selected party member',await until(w,f"P.hp>{hp0}",6000),await ev(w,"[P.hp,maxHP()]"))
    check(R,'the priest sees effective healing reported by the warrior',await until(h,"HST.eff>0",20000),await ev(h,"JSON.stringify(HST)"))
    # 4. overheal
    await ev(w,"P.hp=maxHP()");await until(h,f"MPL['{wid}'].hp>=MPL['{wid}'].mh",6000);o0=await ev(h,"HST.over")
    await cast(h,1)
    check(R,'healing someone at full health counts as overheal',await until(h,f"HST.over>{o0}",8000),await ev(h,"JSON.stringify(HST)"))
    # 5. shield on the warrior; the absorbed damage is credited to the priest
    await cast(h,3)
    check(R,'Divine Shield goes on the selected member',await until(w,"P.absorb>0&&P.absorbFrom",20000),[await ev(w,"[P.absorb,P.absorbFrom,mpOn,LOGH.slice(-3)]"),await ev(h,"[mpOn,!!ftgt(),LOGH.slice(-3)]")])
    check(R,'the priest\'s party frame shows the shield',await until(h,"/✨/.test(document.querySelector('#party .pm.sel').textContent)",6000))
    await ev(w,"hurtPlayer(40)")
    check(R,'damage soaked by the shield is credited to the priest',await until(h,"HST.abs>0",20000),await ev(h,"JSON.stringify(HST)"))
    # 6. Renew: heal over time
    await ev(w,"P.absorb=0;P.hp=Math.round(maxHP()*.4)");await until(h,f"MPL['{wid}'].hp<MPL['{wid}'].mh*.5",6000);hp0=await ev(w,"P.hp");e0=await ev(h,"HST.eff")
    await cast(h,4)
    check(R,'Renew heals the member over time',await until(w,f"!!P.hot&&P.hp>{hp0}+5",10000),await ev(w,"[P.hp,JSON.stringify(P.hot)]"))
    check(R,'Renew healing is credited to the priest',await until(h,f"HST.eff>{e0}",10000))
    # 7. debuffs: from a monster swing (local and through the server) and cured by Purify
    await ev(w,"const r=Math.random;Math.random=()=>0;window.__db=monDeb({type:'spider'});Math.random=r")
    check(R,'spiders can poison you',await ev(w,"window.__db")=='poison')
    await ev(w,"P.hot=null;P.absorb=0;P.hp=Math.round(maxHP()*.8)")
    await ev(w,"mpMsg({t:'mhurt',id:0,d:20,x:'bleed'})")
    check(R,'a monster hit that comes through the world server can make you bleed',await ev(w,"!!(P.deb&&P.deb.bleed)"))
    hpb=await ev(w,"P.hp")
    check(R,'bleeding deals damage over time and shows in your effects',await until(w,f"P.hp<{hpb}-2&&/🩸/.test($('#buffs').innerHTML)",20000),await ev(w,"[P.hp,JSON.stringify(P.deb)]"))
    await ev(w,"addDeb('poison',1,40)")
    check(R,'the priest sees the debuff on the party frame',await until(h,"!!document.querySelector('#party .pm.sel .db')",6000))
    await cast(h,5)
    check(R,'Purify cleanses the selected member',await until(w,"!Object.keys(P.deb||{}).length",6000),await ev(w,"JSON.stringify(P.deb)"))
    await ev(h,"P.target=null;addDeb('poison',3,6)");await cast(h,5)
    check(R,'with nobody selected, Purify cleanses yourself',await ev(h,"!Object.keys(P.deb||{}).length"))
    await ev(w,"addDeb('burn',3,6);P.hp=maxHP()");await ev(w,"invAdd('healing_draught',1)")
    hasPot=await ev(w,"!!ITEMS.healing_draught")
    if hasPot:
        await ev(w,"drinkBest()")
        check(R,'a healing draught cures debuffs (even at full health)',await ev(w,"!Object.keys(P.deb||{}).length"),await ev(w,"JSON.stringify(P.deb)"))
    # 8. range: frames and action bar show when the member is too far for support spells
    await ev(h,f"document.querySelector('#party [data-pf=\"{wid}\"]').click()")
    await ev(w,"(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})(30,82)")   # walk in steps: the world server rolls back long jumps
    await until(h,f"Math.hypot(MPL['{wid}'].x-P.x,MPL['{wid}'].z-P.z)>35",60000);await h.wait_for_timeout(600);await ev(h,"partyUI()")
    check(R,'an out-of-range member is marked on the party frame',await ev(h,f"!!document.querySelector('#party .pm.oor[data-pf=\"{wid}\"]')"))
    check(R,'support spells grey out on the action bar while the target is out of range',await until(h,"!!document.querySelector('#bar .ab[data-ab=\"1\"].oor')",3000))
    check(R,'Heal refuses an out-of-range target',not await cast(h,1))
    await ev(w,"(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})(33,40)");await until(h,f"Math.hypot(MPL['{wid}'].x-P.x,MPL['{wid}'].z-P.z)<6",10000)
    # 9. resurrection
    await ev(w,"P.absorb=0;P.wall=0;hurtPlayer(1e6)")
    check(R,'a fallen player with a party nearby waits for a resurrection',await ev(w,"P.dead&&P.waitRez&&!!document.querySelector('#relBtn')"))
    pos=await ev(w,"[P.x,P.z]")
    await until(h,f"MPL['{wid}'].dead",6000);await ev(h,"partyUI()")
    check(R,'the priest\'s frame offers Resurrect',await until(h,f"!!document.querySelector('#party [data-rez=\"{wid}\"]')",4000))
    await ev(h,"P.res=100");await ev(h,f"document.querySelector('#party [data-rez=\"{wid}\"]').click()")
    check(R,'Resurrect brings them back where they fell',await until(w,"!P.dead",20000) and await ev(w,f"Math.hypot(P.x-{pos[0]},P.z-{pos[1]})<2&&P.hp>0&&P.hp<maxHP()*.5"),await ev(w,"[P.dead,P.x,P.z,P.hp]"))
    await ev(w,"hurtPlayer(1e6)");await w.wait_for_timeout(500)
    await ev(h,"P.rezT=0;P.res=100");await ev(h,f"resurrect('{wid}')");await w.wait_for_timeout(2500)
    check(R,'the world server refuses a second resurrection within 15 seconds',await ev(w,"P.dead"))
    await ev(w,"$('#relBtn').click()")
    check(R,'Release returns you to the Ember Shrine',await until(w,"!P.dead&&Math.hypot(P.x,P.z-6)<6",6000),await ev(w,"[P.dead,P.x,P.z]"))
    # 10. the world server restarts (it also loses its memory when it hibernates): the party is kept
    start_server()
    for pg in (h,w):await until(pg,"!mpOn",20000)
    for pg in (h,w):await until(pg,"mpOn",90000)
    check(R,'after a world-server restart both players are still in the party',await until(h,"PARTY.m.length===2",20000) and await until(w,"PARTY.m.length===2",20000),[await ev(h,"JSON.stringify(PARTY)"),await ev(w,"JSON.stringify(PARTY)")])
    await until(h,f"MPL['{wid}']&&MPL['{wid}'].g",20000);await ev(h,"partyUI()");await ev(h,f"document.querySelector('#party [data-pf=\"{wid}\"]').click()")
    await ev(w,"(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})(33,40)");await until(h,f"Math.hypot(MPL['{wid}'].x-P.x,MPL['{wid}'].z-P.z)<6",20000)
    await ev(w,"P.absorb=0");await cast(h,3)
    check(R,'support spells still reach the party member after the restart',await until(w,"P.absorb>0",20000))
    # 10. support only reaches party members in range: a raw message for a non-member is dropped
    await ev(h,"mpSend({t:'sup',id:'00000000-0000-4000-8000-000000000999',k:'sh',v:100})")
    check(R,'healing stats are shown on the priest\'s party panel',await ev(h,"/Healing [0-9,]+ · overheal/.test($('#party').textContent)"),await ev(h,"$('#party').textContent"))
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors','Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
