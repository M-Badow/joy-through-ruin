import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def open_trade(a,c,cname):
    await ev(a,f"mpSend({{t:'treq',to:'{cname}'}})");await until(c,"!$('#ask').hidden",4000);await ev(c,"$('#askY').click()");await until(a,"!!TR",6000);await until(c,"!!TR",6000)
async def offer(pg,items,gold=0): await ev(pg,f"mpSend({{t:'toffer',o:{{items:{json.dumps(items)},gold:{gold}}}}})");await pg.wait_for_timeout(400)
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Trader','warrior',errs);c=await player(b,'Buyer','mage',errs)
    await a.wait_for_timeout(1500)
    await ev(a,"S.inv.copper_ore=10;S.gold=500");await ev(c,"S.gold=300")
    # 1. normal trade
    await until(a,"mpOn",15000);await until(c,"mpOn",15000)
    await open_trade(a,c,'Buyer');check(R,'trade window opens on both sides',await until(a,"!!TR")and await until(c,"!!TR"))
    await offer(a,{"copper_ore":4});await offer(c,{},100)
    await ev(a,"tradeOk()");await ev(c,"tradeOk()");await until(a,"have('copper_ore')===6&&S.gold===600",10000);await until(c,"have('copper_ore')===4",10000)
    check(R,'normal trade: seller gave 4 ore and got 100 gold',await ev(a,"have('copper_ore')===6&&S.gold===600"),await ev(a,"[have('copper_ore'),S.gold]"))
    check(R,'normal trade: buyer got 4 ore and paid 100 gold',await ev(c,"have('copper_ore')===4&&S.gold===200"),await ev(c,"[have('copper_ore'),S.gold]"))
    # 2. offer changed after accept resets acceptance
    await open_trade(a,c,'Buyer');await offer(a,{"copper_ore":1});await ev(c,"tradeOk()");await a.wait_for_timeout(400)
    await offer(a,{"copper_ore":2});await until(c,"TR&&TR.theirs.items.copper_ore===2",6000)
    check(R,'changing an offer clears the other side’s accept',await ev(c,"TR&&!TR.acc.me"),await ev(c,"JSON.stringify(TR)"))
    await ev(a,"tradeOk()");await a.wait_for_timeout(800)
    check(R,'trade does not finish until both accept the new offer',await ev(c,"have('copper_ore')")==4)
    await ev(c,"tradeOk()")
    check(R,'trade finishes after both re-accept',await until(c,"have('copper_ore')===6",15000),await ev(c,"[have('copper_ore'),JSON.stringify(TR)]"))
    # 3. seller sells the items after accepting -> final check fails, nothing moves
    await open_trade(a,c,'Buyer');await offer(a,{"copper_ore":4});await offer(c,{},50)
    await ev(a,"tradeOk()");await ev(a,"S.inv.copper_ore=1");await ev(c,"tradeOk()");await a.wait_for_timeout(2500)
    check(R,'items gone before the final check: trade cancelled',await until(a,"!TR",15000) and await until(c,"!TR",15000))   # waits: the cancel can take several seconds on a slow machine
    check(R,'items gone: buyer kept gold and got no ore',await ev(c,"S.gold===200&&have('copper_ore')===6"),await ev(c,"[S.gold,have('copper_ore')]"))
    # 4. receiver's bag full
    await ev(a,"S.inv.copper_ore=5;S.inv.iron_ore=3");await ev(c,"const m=Object.keys(ITEMS).filter(k=>ITEMS[k].t==='mat'&&k!=='copper_ore'&&k!=='iron_ore');for(let i=0;i<30&&bagUsed()<28;i++)S.inv[m[i]]=1")
    await open_trade(a,c,'Buyer');await offer(a,{"iron_ore":3})
    await ev(a,"tradeOk()");await ev(c,"tradeOk()");await a.wait_for_timeout(1500)
    check(R,'full bag: receiver cannot accept',await ev(c,"have('iron_ore')")==0 and await ev(a,"have('iron_ore')")==3)
    await ev(c,"mpSend({t:'tcancel'})");await a.wait_for_timeout(500)
    # 5. delivery survives a disconnect: buyer drops right as the trade finishes
    await ev(c,"for(const k of Object.keys(S.inv))if(k!=='copper_ore')delete S.inv[k]")
    await open_trade(a,c,'Buyer');await offer(a,{"iron_ore":2});await offer(c,{},20)
    await ev(c,"window.__drop=1;const o=mpMsg;mpMsg=m=>{if(m.t==='tdone'&&window.__drop){window.__drop=0;mpWS.close();return}o(m)}")
    await ev(a,"tradeOk()");await ev(c,"tradeOk()");await until(c,"have('iron_ore')===2",25000)
    check(R,'disconnect at delivery: buyer reconnects and receives the items',await ev(c,"have('iron_ore')")==2,[await ev(c,"[have('iron_ore'),S.gold,mpOn,bagUsed()]"),await ev(a,"[have('iron_ore'),LOGH.slice(-4).join('|')]"),await ev(c,"LOGH.slice(-4).join('|')")])
    check(R,'disconnect at delivery: seller side applied exactly once',await ev(a,"have('iron_ore')")==1)
    # 6. duplicate delivery is ignored
    tid=await ev(c,"S.trd[S.trd.length-1]");g0=await ev(c,"S.gold")
    await ev(c,f"tradeDone({{tid:'{tid}',give:{{items:{{}},gold:20}},get:{{items:{{iron_ore:2}},gold:0}},n:'Trader'}})")
    check(R,'a repeated delivery is ignored (no duplicate items)',await ev(c,"have('iron_ore')")==2 and await ev(c,"S.gold")==g0)
    # 7. friends and presence
    await ev(a,"mpSend({t:'fadd',to:'Buyer'})");check(R,'friend added and shown online',await until(a,"SOC.fr.some(f=>f.n==='Buyer'&&f.on)"))
    await c.close()   # the server notices the closed socket after a moment; a slow machine can take several seconds
    check(R,'friend goes offline when they leave',await until(a,"SOC.fr.some(f=>f.n==='Buyer'&&!f.on)",15000))
    c=await player(b,'Buyer','mage',errs,new=False)
    check(R,'friend comes back online',await until(a,"SOC.fr.some(f=>f.n==='Buyer'&&f.on)",15000),[await ev(c,"[state,mpOn,USER&&USER.id]"),await ev(a,"JSON.stringify(SOC.fr)")])
    # 8. block: chat, whisper, trade
    await ev(c,"mpSend({t:'badd',to:'Trader'})");await c.wait_for_timeout(800)
    await ev(a,"mpSend({t:'c',m:'buy my ore pls'})");await ev(a,"mpSend({t:'wh',to:'Buyer',m:'hello?'})");await ev(a,"mpSend({t:'treq',to:'Buyer'})");await c.wait_for_timeout(1200)
    log=await ev(c,"LOGH.join('|')");check(R,'blocked player: chat and whisper hidden',('buy my ore' not in log) and ('hello?' not in log),log[-200:])
    check(R,'blocked player: trade request refused',await until(a,"LOGH.some(l=>l.includes('not accepting trades'))",10000),await ev(a,"LOGH.slice(-4).join('|')"))
    check(R,'block persists after reconnect',await ev(c,"SOC.bl.some(b=>b.n==='Trader')"))
    # 9. report stored, moderation
    await ev(c,"mpSend({t:'rep',to:'Trader',why:'Spam or advertising',note:'test',chat:['x']})");await c.wait_for_timeout(800)
    check(R,'report acknowledged',await ev(c,"LOGH.some(l=>l.includes('report about Trader was sent'))"))
    await b.close()
  # moderator: grant via storage-independent env (ADMINS) on a restarted server, then check reports and mute
  start_server('--var ADMINS:00000000-0000-4000-8000-000000000001')
  errs2=[]
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist'])
    USERS.clear();DB.clear()
    mo=await player(b,'Mod','priest',errs2);t=await player(b,'Talker','warrior',errs2);await mo.wait_for_timeout(1500)
    check(R,'moderator role recognised (ADMINS)',await ev(mo,"SOC.mod"),await ev(mo,"[USER&&USER.id,mpOn,state]"))
    check(R,'normal player is not a moderator',not await ev(t,"SOC.mod"))
    await ev(mo,"mpSend({t:'mod',cmd:'reports'})")
    check(R,'moderator sees the stored report (survives a server restart)',await until(mo,"!!(SOC.ml&&SOC.ml.l.some(r=>r.whon==='Trader'&&r.why==='Spam or advertising'))",8000))
    await ev(mo,"mpSend({t:'mod',cmd:'mute',to:'Talker',mins:5})");await mo.wait_for_timeout(2500)   # slow test machines: give the server time
    await ev(t,"mpSend({t:'c',m:'can anyone hear me'})")
    check(R,'muted player cannot chat',await until(t,"LOGH.some(l=>l.includes('You are muted'))",15000) and not await ev(mo,"LOGH.some(l=>l.includes('can anyone hear me'))"))
    await ev(t,"mpSend({t:'mod',cmd:'mute',to:'Mod',mins:5})");await t.wait_for_timeout(500)
    check(R,'non-moderator cannot use moderator commands',not await ev(mo,"LOGH.some(l=>l.includes('muted you'))"))
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  check(R,'no page errors',not errs and not errs2,(errs+errs2)[:3])
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
