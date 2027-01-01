# v0.11.2 Phase 5: the server-backed reward inbox. Market purchases that fit neither bag nor bank go to the inbox in the
# same server write that clears the delivery; quest/dungeon rewards are uploaded after the save; claims are paid once;
# moderators can send compensation; the inbox survives logging out.
import asyncio,sys,json,subprocess
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
FULL="""(()=>{S.ibxL=[];S.bankX=0;S.inv={};S.bank={};const ks=Object.keys(ITEMS).filter(k=>!['mount','quest','tool'].includes(ITEMS[k].t)&&!HIDE.has(k)&&!/ore|bar/.test(k)&&!stacks(k)&&!freeSlot(k));
 for(let i=0;i<bankSlots();i++)S.bank[ks[i]]=1;for(let i=0;i<BAG;i++)S.inv[ks[bankSlots()+i]]=1;return bagRoom('copper_ore')===0&&!bankFits('copper_ore')})()"""
async def main():
  build();build_mp();serve()
  if not start_server('--var ADMINS:00000000-0000-4000-8000-000000000001'): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    mod=await player(b,'Keeper','warrior',errs);sel=await player(b,'Seller','mage',errs);buy=await player(b,'Buyer','ranger',errs)
    check(R,'three players connected',await until(mod,"mpOn",20000) and await until(sel,"mpOn",20000) and await until(buy,"mpOn",20000))
    check(R,'the inbox list arrives on login (empty)',await until(buy,"Array.isArray(IBX)&&IBX.length===0",8000))
    # 1. a market purchase that does not fit
    await ev(sel,"S.inv.copper_ore=10;S.gold=0");await ev(sel,"mkSend('mlist',{id:'copper_ore',n:10,p:5})");await sel.wait_for_timeout(2500)
    check(R,'buyer bag and bank are full',await ev(buy,FULL))
    await ev(buy,"S.gold=1000;mkAsk()");await buy.wait_for_timeout(2500)
    lid=await ev(buy,"(MKP&&MKP.ls||[]).find(x=>x.id==='copper_ore').lid")
    await ev(buy,f"mkSend('mbuy',{{ref:'{lid}',n:10}})")
    ok=await until(buy,"IBX.length===1&&IBX[0].items.copper_ore===10",20000)
    st=json.loads(await ev(buy,"JSON.stringify({ib:IBX,gold:S.gold,ore:haveAll('copper_ore'),ovf:S.ovf,used:bankUsed(),cap:bankSlots()})"))
    check(R,'the 10 ore go to the server inbox and the gold is paid',ok and st['gold']==950 and st['ore']==0 and st['ib'][0]['src']=='Market',st)
    check(R,'the bank is not pushed over its limit',st['used']==st['cap'],st)
    check(R,'the overflow record is cleared once the server confirms',await until(buy,"!Object.keys(S.ovf||{}).length",10000))
    check(R,'the bag button shows the waiting reward',await until(buy,"!$('#ibxn').hidden&&$('#ibxn').textContent==='1'",5000))
    check(R,'the seller is paid as usual (tax rounds up)',await until(sel,"S.gold===47",10000),await ev(sel,"S.gold"))  # 50 gold less the 5% tax, rounded up to 3
    # 2. claim needs room; claiming twice pays once
    iid=st['ib'][0]['iid']
    await ev(buy,f"ibxClaim('{iid}')");await buy.wait_for_timeout(2000)
    check(R,'no claim while bag and bank are full',await ev(buy,"IBX.length===1&&haveAll('copper_ore')===0"))
    await ev(buy,"S.inv={};S.bank={}")
    await ev(buy,f"mpSend({{t:'iclaim',iid:'{iid}'}});mpSend({{t:'iclaim',iid:'{iid}'}})")
    check(R,'claiming moves the ore into the bag and empties the inbox',await until(buy,"have('copper_ore')===10&&IBX.length===0",15000),await ev(buy,"[have('copper_ore'),IBX.length]"))
    await buy.wait_for_timeout(3000)
    check(R,'a second claim of the same reward pays nothing',await ev(buy,"have('copper_ore')===10"))
    # 3. a quest or dungeon reward that does not fit is uploaded after the save
    await ev(buy,FULL)
    await ev(buy,"addItem('iron_bar',3,'Dungeon reward')")
    check(R,'the reward is kept in the save until the server has it',await ev(buy,"S.ibxL.length===1"))
    ok=await until(buy,"S.ibxL.length===0&&IBX.some(e=>e.src==='Dungeon reward'&&e.items.iron_bar===3)",25000)
    check(R,'then it moves to the server inbox',ok,await ev(buy,"JSON.stringify({l:S.ibxL,ib:IBX})"))
    # 4. compensation from a moderator; a non-moderator cannot
    await ev(sel,"mpSend({t:'mod',cmd:'comp',to:'Buyer',items:{},gold:999,why:'x'})");await sel.wait_for_timeout(2000)
    await ev(mod,"mpSend({t:'mod',cmd:'comp',to:'Buyer',items:{copper_bar:2},gold:500,why:'server outage'})")
    ok=await until(buy,"IBX.some(e=>e.src==='Compensation'&&e.gold===500&&e.items.copper_bar===2&&e.n==='server outage')",15000)
    check(R,'a moderator sends compensation to the inbox',ok,await ev(buy,"JSON.stringify(IBX)"))
    check(R,'a player who is not a moderator cannot',await ev(buy,"!IBX.some(e=>e.gold===999)"))
    # 5. the inbox survives logging out
    await buy.close();buy=await player(b,'Buyer','ranger',errs,new=False)
    check(R,'after logging in again both rewards are still there',await until(buy,"IBX.length===2",20000),await ev(buy,"JSON.stringify(IBX)"))
    await ev(buy,"S.inv={};S.bank={};const g=S.gold;window.__g=g;openPanel('inbox')");await buy.wait_for_timeout(500)
    await ev(buy,"document.querySelector('#pc [data-act=iclaimall]').click()")
    ok=await until(buy,"IBX.length===0&&have('iron_bar')===3&&have('copper_bar')===2&&S.gold===window.__g+500",20000)
    check(R,'claim everything: items and gold arrive',ok,await ev(buy,"JSON.stringify({ib:IBX,a:have('iron_bar'),b:have('copper_bar'),g:S.gold,g0:window.__g})"))
    # 6. junk is refused by the server
    await ev(buy,"mpSend({t:'iput',iid:'../x',items:{copper_bar:5}});mpSend({t:'iput',iid:'cabcdefg',items:{'<b>':5}})");await buy.wait_for_timeout(2500)
    check(R,'the server ignores malformed inbox entries',await ev(buy,"IBX.length===0"))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
