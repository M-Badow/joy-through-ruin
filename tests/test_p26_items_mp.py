# v0.11.0: item instances through the world server and the database rule. A particular enhanced copy is traded and
# sold intact; soulbound items cannot change hands; listings of a particular copy are one at a time; buy orders are for
# ordinary items. Runs with JTR_PG=1 (saves go through supabase_anticheat.sql on a local PostgreSQL).
import asyncio,sys,json,os
os.environ['JTR_PG']='1'
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
import mp
from mp import *
R=[]
async def uid(pg): return await ev(pg,"USER.id")
async def seed(pg):
    await ev(pg,"S.sq=(S.sq||0)+1");pg_seed(await uid(pg),json.loads(await ev(pg,"JSON.stringify(S)")))
async def mk(pg):
    for _ in range(3):
        await ev(pg,"MKP=null;mpSend({t:'mopen'})")
        if await until(pg,"!!MKP",5000): return await ev(pg,"MKP")
    return {'ls':[],'os':[],'h':[]}
async def trade(a,c,give,get):
    await ev(a,"mpSend({t:'treq',to:'Buyer'})");await until(c,"!$('#ask').hidden",6000);await ev(c,"$('#askY').click()");await a.wait_for_timeout(1000)
    await ev(a,f"mpSend({{t:'toffer',o:{json.dumps(give)}}})");await ev(c,f"mpSend({{t:'toffer',o:{json.dumps(get)}}})");await a.wait_for_timeout(1500)
    await ev(a,"tradeOk()");await ev(c,"tradeOk()")
async def main():
  build();build_mp();serve();pg_reset()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Smith','warrior',errs);c=await player(b,'Buyer','mage',errs)
    await a.wait_for_timeout(2000);ua,uc=await uid(a),await uid(c)
    W=await ev(a,"Object.keys(ITEMS).find(k=>ITEMS[k].t==='weapon'&&ITEMS[k].req<=10)")
    X=await ev(a,f"imake('{W}',{{e:3,r:4,g:'ruby'}})");Y=await ev(a,f"imake('{W}',{{r:5,b:1}})");Z=await ev(a,f"imake('{W}',{{e:2}})")
    await ev(a,f"S.inv['{X}']=1;S.inv['{Y}']=1;S.inv['{Z}']=1;S.gold=1000");await seed(a)
    await ev(c,"S.gold=100000");await seed(c)
    # 1. a particular enhanced copy is traded whole
    await trade(a,c,{'items':{X:1},'gold':0},{'items':{},'gold':250})
    check(R,'the buyer receives that exact copy (+3, Epic, ruby)',await until(c,f"have('{X}')===1&&iinfo('{X}').e===3&&rarOf('{X}')===4&&iinfo('{X}').g==='ruby'",12000),await ev(c,"JSON.stringify(Object.keys(S.inv).filter(isInst))"))
    check(R,'the seller no longer has it',await until(a,f"!have('{X}')&&S.gold===1250",8000))
    ok=await until(c,"PENDACK.size===0",15000)
    row=pg_row(uc)
    check(R,'the database accepted the buyer\'s save with the item instance',ok and row and (row.get('inv') or {}).get(X)==1,row and row.get('inv'))
    # 2. soulbound items cannot be traded even if a client offers one
    await c.wait_for_timeout(1500)
    await trade(a,c,{'items':{Y:1},'gold':0},{'items':{},'gold':1})
    await c.wait_for_timeout(5000)
    check(R,'a soulbound item never reaches the other player',await ev(c,f"!have('{Y}')") and await ev(a,f"have('{Y}')===1"))
    check(R,'the trade window refuses to offer a soulbound item',await ev(a,f"(()=>{{TR=TR||{{}};mkTradeable('{Y}');return !mkTradeable('{Y}')}})()"))
    await ev(a,"tradeCancel&&tradeCancel()") if await ev(a,"typeof tradeCancel==='function'") else None
    await ev(a,"mpSend({t:'tcancel'})");await a.wait_for_timeout(1000)
    # 3. market: a particular copy is listed one at a time and bought whole; buy orders are for ordinary items
    await ev(a,f"mkSend('mlist',{{id:'{Z}',n:2,p:900}})");await a.wait_for_timeout(1500)
    check(R,'listing two of a particular copy is refused',await until(a,"LOGH.some(l=>/listed one at a time/.test(l))",6000),await ev(a,"LOGH.slice(-3)"))
    await ev(a,f"mkSend('mord',{{id:'{Z}',n:1,p:900}})");await a.wait_for_timeout(1500)
    check(R,'a buy order for a particular copy is refused',await until(a,"LOGH.some(l=>/Buy orders are for ordinary items/.test(l))",6000))
    await ev(a,f"mkSend('mlist',{{id:'{Y}',n:1,p:900}})");await a.wait_for_timeout(1500)
    check(R,'a soulbound item cannot be listed',await until(a,"LOGH.some(l=>/cannot be (traded|sold)/.test(l))",6000),await ev(a,"LOGH.slice(-3)"))
    await ev(a,f"mkSend('mlist',{{id:'{Z}',n:1,p:900}})");await a.wait_for_timeout(2500)
    m=await mk(c);L=[x for x in m['ls'] if x['id']==Z]
    check(R,'the copy is listed with its own id',len(L)==1,[x['id'] for x in m['ls']])
    if L:
        await ev(c,f"mkSend('mbuy',{{ref:'{L[0]['lid']}',n:1}})")
        check(R,'the buyer receives that copy (+2)',await until(c,f"have('{Z}')===1&&iinfo('{Z}').e===2",12000))
        check(R,'the seller is paid',await until(a,"S.gold>=1250+855",10000),await ev(a,"S.gold"))
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors','Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
