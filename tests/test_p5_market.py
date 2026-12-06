import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def st(pg):
    for _ in range(3):
        await ev(pg,"MKP=null;mpSend({t:'mopen'})")
        if await until(pg,"!!MKP",5000): return await ev(pg,"MKP")
    return {'ls':[],'os':[],'h':[]}
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Seller','warrior',errs);c=await player(b,'Shopper','mage',errs);d=await player(b,'Rival','ranger',errs)
    await a.wait_for_timeout(1500)
    await ev(a,"S.inv.copper_ore=20;S.gold=100");await ev(c,"S.gold=1000");await ev(d,"S.gold=1000")
    # 1. list: items leave the bag and the listing appears for others
    await ev(a,"mkSend('mlist',{id:'copper_ore',n:10,p:20})");await a.wait_for_timeout(1500)
    check(R,'listing takes 10 ore from the seller',await until(a,"(have('copper_ore'))=="+str(10)))
    m=await st(c);L=[x for x in m['ls'] if x['id']=='copper_ore']
    check(R,'other players see the listing',len(L)==1 and L[0]['n']==10 and L[0]['sn']=='Seller',m['ls'])
    lid=L[0]['lid']
    # 2. partial buy of a stack, 5% tax
    await ev(c,f"mkSend('mbuy',{{ref:'{lid}',n:4}})");await c.wait_for_timeout(1500)
    check(R,'buyer gets 4 ore and pays 80 gold',await until(c,"have('copper_ore')===4&&S.gold===920"),await ev(c,"[have('copper_ore'),S.gold]"))
    check(R,'seller paid 76 gold (5% tax)',await until(a,"(S.gold)=="+str(176)),await ev(a,"S.gold"))
    check(R,'listing shows 6 left',[x['n'] for x in (await st(c))['ls'] if x['lid']==lid]==[6])
    # 3. seller offline: sale is paid on return
    await a.close();await c.wait_for_timeout(1000)
    await ev(c,f"mkSend('mbuy',{{ref:'{lid}',n:2}})");await c.wait_for_timeout(1500)
    check(R,'buying while the seller is offline works',await until(c,"(have('copper_ore'))=="+str(6)))
    a=await player(b,'Seller','warrior',errs,new=False);await a.wait_for_timeout(2500)
    check(R,'offline seller receives 38 gold on return',await until(a,"(S.gold)=="+str(214)),await ev(a,"S.gold"))
    # 4. race: two buyers for the last items; only one wins, no double sale
    await ev(c,f"mkSend('mbuy',{{ref:'{lid}',n:4}})");await ev(d,f"mkSend('mbuy',{{ref:'{lid}',n:4}})");await c.wait_for_timeout(2500)
    for _ in range(30):
        got=await ev(c,"have('copper_ore')")-6+await ev(d,"have('copper_ore')")
        if got>=4: break
        await c.wait_for_timeout(200)
    await c.wait_for_timeout(1500);got=await ev(c,"have('copper_ore')")-6+await ev(d,"have('copper_ore')")
    check(R,'two buyers racing for the last 4: exactly 4 sold',got==4,[await ev(c,"have('copper_ore')"),await ev(d,"have('copper_ore')")])
    check(R,'sold-out listing removed',not [x for x in (await st(c))['ls'] if x['lid']==lid])
    # 5. buy order: gold held, filled by another player, partial
    g0=await ev(d,"S.gold");await ev(d,"mkSend('mord',{id:'iron_ore',n:5,p:30})");await d.wait_for_timeout(1500)
    check(R,'buy order holds 150 gold',await until(d,"(S.gold)=="+str(g0-150)))
    oid=[x for x in (await st(a))['os'] if x['id']=='iron_ore'][0]['oid']
    await ev(a,"S.inv.iron_ore=3");g1=await ev(a,"S.gold");await ev(a,f"mkSend('mfill',{{ref:'{oid}',n:3}})");await a.wait_for_timeout(1500)
    check(R,'filling 3 of the order: seller gives ore, gets 85 gold (90 less 5% tax, rounded up)',await until(a,f"have('iron_ore')===0&&S.gold==={g1+85}"),await ev(a,"[have('iron_ore'),S.gold]"))
    check(R,'order owner receives 3 iron ore',await until(d,"(have('iron_ore'))=="+str(3)))
    # 6. cancel order returns the held gold for what is left
    g2=await ev(d,"S.gold");await ev(d,f"mkSend('mcancel',{{ref:'{oid}'}})");await d.wait_for_timeout(1500)
    check(R,'cancelling refunds the 60 gold left on the order',await until(d,"(S.gold)=="+str(g2+60)))
    # 7. cancel listing returns items
    await ev(a,"S.inv.copper_ore=5");await ev(a,"mkSend('mlist',{id:'copper_ore',n:5,p:9})");await a.wait_for_timeout(1500)
    l2=[x for x in (await st(a))['ls'] if x['mine']][0]['lid'];await ev(a,f"mkSend('mcancel',{{ref:'{l2}'}})");await a.wait_for_timeout(1500)
    check(R,'cancelled listing returns the 5 ore',await until(a,"(have('copper_ore'))=="+str(5)))
    # 8. cannot list what you do not have, quest items, or locked items; cannot buy own listing
    await ev(a,"mkSend('mlist',{id:'copper_ore',n:50,p:9})");await a.wait_for_timeout(1200)
    check(R,'listing more than you hold is refused',await ev(a,"have('copper_ore')")==5 and not [x for x in (await st(a))['ls'] if x['mine']])
    await ev(a,"S.lock={copper_ore:1}");await ev(a,"mkSend('mlist',{id:'copper_ore',n:2,p:9})");await a.wait_for_timeout(1200)
    check(R,'locked items cannot be listed',await ev(a,"have('copper_ore')")==5);await ev(a,"S.lock={}")
    await ev(a,"mkSend('mlist',{id:'copper_ore',n:2,p:9})");await a.wait_for_timeout(1200);l3=[x for x in (await st(a))['ls'] if x['mine']][0]['lid']
    await ev(a,f"mkSend('mbuy',{{ref:'{l3}',n:1}})");await a.wait_for_timeout(1000);check(R,'cannot buy your own listing',await ev(a,"have('copper_ore')")==3)
    # 9. buyer cannot pay: nothing moves
    await ev(c,"S.gold=5");await ev(c,f"mkSend('mbuy',{{ref:'{l3}',n:2}})");await c.wait_for_timeout(1200)
    check(R,'buyer short of gold: nothing changes hands',await ev(c,"S.gold")==5 and [x['n'] for x in (await st(c))['ls'] if x['lid']==l3]==[2])
    # 10. disconnect at delivery: the purchase arrives exactly once after reconnecting
    await ev(c,"S.gold=500");o0=await ev(c,"have('copper_ore')")
    await ev(c,"window.__drop=1;const o=mpMsg;mpMsg=m=>{if(m.t==='tdone'&&m.mk==='buy'&&window.__drop){window.__drop=0;mpWS.close();return}o(m)}")
    await ev(c,f"mkSend('mbuy',{{ref:'{l3}',n:2}})");await c.wait_for_timeout(9000)
    check(R,'disconnect at delivery: buyer gets the 2 ore once',await until(c,f"have('copper_ore')==={o0+2}&&S.gold===482",12000),await ev(c,"[have('copper_ore'),S.gold,mpOn]"))
    # 11. history and UI
    await a.wait_for_timeout(500);gA=await ev(a,'S.gold');m=await st(a);check(R,'seller paid exactly once for the dropped delivery (one sale of 2 at 9g)',sum(1 for e in m['h'] if e['k']=='sold' and e['n']==2 and e['g']==17)==1)
    check(R,'seller history lists sales',sum(1 for e in m['h'] if e['k']=='sold')>=3,[e['k'] for e in m['h']])
    await ev(c,"openPanel('market');mkTab='pl';mkAsk();refreshPanel()");await c.wait_for_timeout(800);check(R,'Players tab renders',await ev(c,"!!$('#mkid')&&/Buy orders/.test($('#pc').textContent)"))
    await c.screenshot(path='p5_market.png')
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run('pkill -f workerd; pkill -f wrangler',shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
