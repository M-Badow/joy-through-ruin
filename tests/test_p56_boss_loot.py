# v0.15.2 Phase 9 part 3a: boss loot rolled by the world server. The server's loot table matches the game's data; online,
# each credited player gets loot for their own class with a signed receipt (the client rolls none of its own), the same
# boss cannot be farmed by repeating a kill, kills that do not fit the boss give nothing, the transaction log shows the
# loot; offline the game still rolls its own; the database notes boss items that arrive without a receipt.
import asyncio,sys,json,os,uuid,subprocess,importlib.util
os.environ['JTR_PG']='1'
from playwright.async_api import async_playwright
from harness import *
from mp import *
R=[]
spec=importlib.util.spec_from_file_location('gen',os.path.join(os.path.dirname(os.path.abspath(__file__)),'gen_bossloot.py'))
gen=importlib.util.module_from_spec(spec);spec.loader.exec_module(gen)
def q(sql,args=()):
  c=pg().cursor();c.execute(sql,args)
  try: return c.fetchall()
  except Exception: return None
KILL="""(async(ty,max,n,rt)=>{const q=mons.find(m=>m.type===ty&&m.sid!=null);for(let i=0;i<n;i++){mpSend({t:'mhit',id:wsid(q),d:380,max:max,rt:rt||5,b:1,k:1,ty});await new Promise(r=>setTimeout(r,90))}return q.sid})"""
FULL="""(()=>{S.ibxL=[];S.bankX=0;S.inv={};S.bank={};const ks=Object.keys(ITEMS).filter(k=>!['mount','quest','tool'].includes(ITEMS[k].t)&&!HIDE.has(k)&&!/ore|bar|hex_charm/.test(k)&&!stacks(k)&&!freeSlot(k));
 for(let i=0;i<bankSlots();i++)S.bank[ks[i]]=1;for(let i=0;i<BAG;i++)S.inv[ks[bankSlots()+i]]=1;return bagRoom('hex_charm')===0&&!bankFits('hex_charm')})()"""
INV="JSON.stringify(Object.assign({},S.inv,S.bank))"
async def offline():
  async with async_playwright() as p:
    b,ctx,pg_=await page(p,900,600);await start(pg_,'priest')
    tbl=json.loads(await ev(pg_,gen.JS))
    on_disk=open(os.path.join(ROOT,'server/src/bossloot.js')).read()
    check(R,"the world server's boss loot table is the game's own data (regenerate with tests/gen_bossloot.py)",gen.render(tbl)==on_disk and len(tbl['B'])>=30)
    a,rb=gen.render_sql(tbl)
    check(R,'the v0.15.2 database rules and their rollback match the generator',a==open(os.path.join(ROOT,'supabase_rules_0152.sql')).read() and rb==open(os.path.join(ROOT,'supabase_rollback_0152.sql')).read())
    r=json.loads(await ev(pg_,"""(()=>{const q=mons.find(m=>m.type==='gutrot');const before=JSON.stringify(S.inv);const n0=LOOT.length;
      q.hp=1;killMon(q);return JSON.stringify({sl:srvLoot(q),piles:LOOT.length-n0})})()"""))
    check(R,'offline, the game still rolls boss loot itself (a loot pile appears)',r['sl'] is False and r['piles']>=1,r)
    sp=await ev(pg_,"JSON.stringify([BSPECIAL.gutrot,HXLOOT.warden.slice(-1)])")
    check(R,'special boss drops are data now (the same chances as before)',sp=='[[["gilded_goblin_crown",0.04]],[["ashen_mask",0.03]]]',sp)
    await b.close()
async def main():
  build();build_mp();serve();pg_reset()
  await offline()
  subprocess.run('rm -rf /tmp/wtest/state',shell=True)
  if not start_server('--var ADMINS:00000000-0000-4000-8000-000000000001'): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Owner','priest',errs);B=await player(b,'Mate','warrior',errs)
    print('.. in',flush=True)
    await until(A,"!!SRVV&&SRVV.sv==='0.15.2'",30000)
    sl=await ev(A,"srvLoot(mons.find(m=>m.type==='gutrot'))")
    check(R,'online with a v0.15.2 world server, boss loot comes from the server',sl is True)
    await ev(A,"window.LOOT0=LOOT.length;S.rcpt=[]");await ev(B,"window.LOOT0=LOOT.length;S.rcpt=[]")
    i0a=json.loads(await ev(A,INV));i0b=json.loads(await ev(B,INV))
    # both hit Gutrot; A lands most of the hits
    await ev(B,KILL+"('gutrot',2600,1)")
    await ev(A,KILL+"('gutrot',2600,9)")
    ga=await until(A,"S.rcpt.some(r=>/^bl/.test(r.t))",30000);gb=await until(B,"S.rcpt.some(r=>/^bl/.test(r.t))",30000)
    await A.wait_for_timeout(800)
    i1a=json.loads(await ev(A,INV));i1b=json.loads(await ev(B,INV))
    new=lambda a,b:{k:b[k]-a.get(k,0) for k in b if b[k]>a.get(k,0)}
    na,nb=new(i0a,i1a),new(i0b,i1b)
    LT=json.loads(open(os.path.join(ROOT,'server/src/bossloot.js')).read().split('export const LOOTIT = ')[1].rstrip(';\n'))
    base=lambda k:k.split('#')[0]
    gut=set(json.loads(open(os.path.join(ROOT,'server/src/bossloot.js')).read().split('export const BOSSES = ')[1].split(';\n')[0])['gutrot']['loot'])
    pa=[base(k) for k in na if base(k) in gut];pb=[base(k) for k in nb if base(k) in gut]
    check(R,'every credited player gets their own boss loot, with a signed receipt',ga and gb and pa and pb,[na,nb])
    check(R,'the loot is rolled for each player’s class (priest and warrior)',all('priest' in LT[i][1] for i in pa) and any('warrior' in LT[i][1] for i in pb) and any('priest' in LT[i][1] for i in pa),[pa,pb])
    gear=[k for k in na if base(k) in gut and LT[base(k)][2]]
    check(R,'gear from the server gets its random stats in the game (rarer copies get their own id)',all(k in i1a for k in gear) and len(gear)>=1,gear)
    piles=json.loads(await ev(A,"JSON.stringify(LOOT.slice(window.LOOT0).flatMap(l=>l.items.map(x=>x[0])))"))
    check(R,'the game rolls no boss loot of its own when the server does (no boss gear in the loot pile)',not any(base(x) in gut for x in piles),piles)
    msgs=await ev(A,"LOGH.slice(-12).join('|')")
    check(R,'the player is told what the boss gave them',"Gutrot" in msgs and 'you receive' in msgs,msgs[-400:])
    # a second kill a few seconds later (after the respawn) gives nothing
    await A.wait_for_timeout(6500);n1=await ev(A,"S.rcpt.length")
    await ev(A,KILL+"('gutrot',2600,9)")
    again=await until(A,"LOGH.some(l=>/gave you loot a few minutes ago/.test(l))",30000);await A.wait_for_timeout(1000)
    check(R,'the same boss cannot be farmed by repeating the kill (no second delivery)',again and await ev(A,"S.rcpt.length")==n1)
    # kills that do not fit the boss
    n2=await ev(A,"S.rcpt.length")
    await ev(A,KILL+"('skrag',500,3)")          # far less health than Skrag has
    await ev(A,KILL+"('vorn',42000,120)")       # a raid boss outside the raid
    await A.wait_for_timeout(2500)
    check(R,'kills that do not fit the boss give nothing (too little health, a raid boss outside the raid)',await ev(A,"S.rcpt.length")==n2)
    # v0.16.3: with bag and bank full the boss gear waits in the reward inbox and gets its random stats when claimed
    full=await ev(B,FULL);check(R,'bag and bank are full',full)
    await ev(B,KILL+"('grizzik',1700,6)")
    ok=await until(B,"IBX.some(e=>e.src==='Boss loot'&&e.items.hex_charm===1&&e.bg===1)",30000)
    check(R,'boss gear that does not fit goes to the reward inbox',ok,await ev(B,"JSON.stringify(IBX)"))
    await ev(B,"openPanel('inbox')");check(R,'the inbox says its stats come when you claim it',await until(B,"/stats are rolled when you claim/.test($('#pc').textContent)",8000));await ev(B,"closePanel()")
    await ev(B,"S.inv={};S.bank={};window.__mr=Math.random;Math.random=()=>.05;ibxClaim(IBX.find(e=>e.items.hex_charm).iid)")
    ok=await until(B,"Object.keys(S.inv).some(k=>k.startsWith('hex_charm#'))",20000);await ev(B,"Math.random=window.__mr")
    check(R,'claimed boss gear has its random stats, and there is exactly one',ok and await ev(B,"haveAll('hex_charm')")==1,await ev(B,"JSON.stringify([S.inv,IBX])"))
    check(R,'the inbox is empty again',await until(B,"!IBX.some(e=>e.items.hex_charm)",10000))
    # the transaction log shows the loot
    await ev(A,"SRVTX=null;mpSend({t:'mtx',who:'Mate'})");await until(A,"!!SRVTX",30000)
    tx=json.loads(await ev(A,"JSON.stringify(SRVTX.l.map(e=>e.mk+':'+e.n))"))
    check(R,'boss loot is in the transaction log',any(x=='boss:Gutrot' or x.startswith('boss:') for x in tx),tx)
    # the database: the delivered loot is covered by its receipt; boss items with no receipt are noted
    aid=await ev(A,"USER.id");await ev(A,"cloudPut(true)");await A.wait_for_timeout(4000)
    notes=q("select note from public.jtr_audit where uid=%s and note like 'boss items%%'",(aid,))
    rc=q("select count(*) from public.jtr_used_receipts where uid=%s and tid like 'bl%%'",(aid,))[0][0]
    check(R,'the database accepts the receipt for the boss loot and notes nothing',rc>=1 and not notes,[rc,notes])
    row=q("select data from public.players where id=%s",(aid,))[0][0]
    row['inv']=dict(row.get('inv') or {},brann_blade=3);row['sq']=int(row.get('sq') or 0)+5
    c=pg().cursor();c.execute("update public.players set data=%s where id=%s",(json.dumps(row),aid))
    notes=q("select note from public.jtr_audit where uid=%s and note like 'boss items%%'",(aid,))
    check(R,'boss items that arrive without a receipt are written to the audit trail (not refused)',notes and notes[-1][0]=='boss items without receipt: 3',notes)
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
