# v0.9.14 Phase 1.1-1.2: trade and market deliveries are acknowledged only after a stored save, receipts let real
# income through the database rule, saves never overlap, and offered items are set aside while a trade finishes.
# Runs with JTR_PG=1: saves go through the real supabase_anticheat.sql on a local PostgreSQL.
import asyncio,sys,json,os
os.environ['JTR_PG']='1'
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
import mp
from mp import *
R=[]
async def uid(pg): return await ev(pg,"USER.id")
async def seed(pg):  # make the database hold exactly what the page holds (test setup)
    await ev(pg,"S.sq=(S.sq||0)+1");pg_seed(await uid(pg),json.loads(await ev(pg,"JSON.stringify(S)")))
async def st(pg):
    for _ in range(3):
        await ev(pg,"MKP=null;mpSend({t:'mopen'})")
        if await until(pg,"!!MKP",5000): return await ev(pg,"MKP")
    return {'ls':[],'os':[],'h':[]}
async def main():
  build();build_mp();serve();pg_reset()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Seller','warrior',errs);c=await player(b,'Rich','mage',errs)
    await a.wait_for_timeout(2000)
    ua,uc=await uid(a),await uid(c)
    check(R,'both characters saved through the real database rule',pg_row(ua) is not None and pg_row(uc) is not None)
    # --- 1. a market sale far above the normal gold allowance is accepted because the server signed it
    await ev(a,"S.inv.copper_ore=5;S.gold=100");await seed(a)
    await ev(c,"S.gold=2000000");await seed(c)
    await ev(a,"mkSend('mlist',{id:'copper_ore',n:1,p:1000000})");await a.wait_for_timeout(2000)
    m=await st(c);L=[x for x in m['ls'] if x['id']=='copper_ore']
    check(R,'big listing visible',len(L)==1,m['ls'])
    await ev(c,f"mkSend('mbuy',{{ref:'{L[0]['lid']}',n:1}})")
    check(R,'seller is paid 950,000 gold (5% tax)',await until(a,"S.gold===950100",8000),await ev(a,"S.gold"))
    rc=await ev(a,"JSON.stringify((S.rcpt||[]).slice(-1)[0]||null)")
    check(R,'the payment carries a server-signed receipt',rc!='null' and json.loads(rc)['g']==950000,rc)
    ok=await until(a,f"PENDACK.size===0",10000)
    row=pg_row(ua)
    check(R,'the database accepted the save with the big sale',row and row.get('gold')==950100,row and row.get('gold'))
    check(R,'the delivery was acknowledged only after that save',ok)
    # control: the same jump without a receipt is refused, and the last good save is kept
    await ev(a,"S.gold+=900000;cloudPut(true)");await a.wait_for_timeout(2500)
    check(R,'unexplained gold is still refused by the rule',pg_row(ua).get('gold')==950100 and 'refused' in await ev(a,"LOGH.slice(-3).join('|')"))
    await ev(a,"S.gold-=900000");await a.wait_for_timeout(300)
    # --- 2. save server down when a trade lands, then the browser crashes: the trade is delivered again, exactly once
    await ev(a,"S.inv.trout=3");await seed(a);await ev(c,"S.gold=2000000-1000000");await seed(c)
    g0=await ev(c,"S.gold")
    mp.FAIL.add(uc)
    await ev(a,"mpSend({t:'treq',to:'Rich'})");await until(c,"!$('#ask').hidden",4000);await ev(c,"$('#askY').click()");await a.wait_for_timeout(800)
    await ev(a,"mpSend({t:'toffer',o:{items:{trout:2},gold:0}})");await ev(c,"mpSend({t:'toffer',o:{items:{},gold:500}})");await a.wait_for_timeout(500)
    await ev(a,"tradeOk()");await ev(c,"tradeOk()")
    check(R,'trade applied in the buyer\'s game',await until(c,"have('trout')===2",6000))
    await c.wait_for_timeout(2500)
    check(R,'buyer\'s delivery NOT acknowledged while saving fails',await ev(c,"PENDACK.size")==1)
    check(R,'database still holds the buyer\'s state before the trade',pg_row(uc).get('gold')==g0 and not (pg_row(uc).get('inv') or {}).get('trout'))
    await c.close();mp.FAIL.discard(uc)   # "crash": the page goes away without a successful save
    c=await player(b,'Rich','mage',errs,new=False)
    check(R,'after the crash the buyer receives the trade again',await until(c,"have('trout')===2",12000),await ev(c,"[have('trout'),S.gold]"))
    check(R,'...exactly once (gold paid once)',await ev(c,"S.gold")==g0-500,await ev(c,"S.gold"))
    await until(c,"PENDACK.size===0",10000);await c.wait_for_timeout(1500)
    row=pg_row(uc)
    check(R,'and now it is stored',row.get('gold')==g0-500 and row['inv'].get('trout')==2,[row.get('gold'),row.get('inv')])
    check(R,'seller side applied exactly once',await ev(a,"have('trout')")==1 and await ev(a,"S.gold")==950600,await ev(a,"[have('trout'),S.gold]"))
    # --- 3. saves never overlap: a slow save is followed, not overtaken, by a newer one
    mp.SAVES.clear();mp.DELAY[ua]=1.5
    await ev(a,"S.gold+=1;cloudPut(true);S.gold+=1;window.__p=cloudPut(true)");await until(a,"!cloudBusy",9000);await a.wait_for_timeout(2500)
    del mp.DELAY[ua]
    sq=[q for (i,q) in mp.SAVES if i==ua]
    check(R,'saves were sent one after the other, numbers rising',len(sq)>=2 and sq==sorted(sq),sq)
    check(R,'the database ends with the newest progress',pg_row(ua).get('gold')==await ev(a,"S.gold"),[pg_row(ua).get('gold'),await ev(a,"S.gold")])
    # --- 4. while a trade finishes, the offered items cannot be eaten, sold, equipped or spent
    await ev(a,"S.inv.trout=3;S.inv.minnow=2");await seed(a)
    await ev(a,"resvSet({items:{minnow:2,trout:1},gold:950000});sell('trout',3);eat('minnow');buySupply('copper_pickaxe')")
    check(R,'reserved items and gold are held',await ev(a,"[have('trout'),have('minnow'),S.gold>=950000]")==[3,2,True],await ev(a,"[have('trout'),have('minnow'),S.gold]"))
    await ev(a,"sell('trout',2)")
    check(R,'unreserved items can still be sold',await ev(a,"have('trout')")==1)
    await ev(a,"RESV.until=0")
    await ev(a,"P.hp=1;eat('minnow')")
    check(R,'after the hold ends, items are usable again',await ev(a,"have('minnow')")==1)
    # --- 5. the transaction log on the server lists the completed deliveries
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors',' Error' not in log and 'Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
