# v0.15.1 Phase 9 part 2: data safety. The v0.15.1 save rules (impossible values, audit trail), the daily save history and
# restore, the rollback script; the world server's daily snapshots, the owner-only restore, and moderator review of the
# transaction log and backups.
import asyncio,sys,json,os,uuid,urllib.request
os.environ['JTR_PG']='1'
from playwright.async_api import async_playwright
from harness import *
from mp import *
R=[]
def save(uid,data,op='update'):
  c=pg().cursor()
  try:
    if op=='insert': c.execute("insert into public.players(id,username,data) values (%s,%s,%s)",(uid,data.get('u','p'),json.dumps(data)))
    else: c.execute("update public.players set data=%s where id=%s",(json.dumps(data),uid))
    return 'ok'
  except Exception as e: return str(e).split('\n')[0]
def q(sql,args=()):
  c=pg().cursor();c.execute(sql,args)
  try: return c.fetchall()
  except Exception: return None
def sqltests():
  pg_reset()
  u=str(uuid.uuid4());base={'u':'tester','cx':{'warrior':1000},'sx':{},'gold':100,'inv':{'copper_ore':5},'bank':{},'sq':1,'sess':'A'}
  check(R,'a normal new character and a normal save are accepted',save(u,dict(base),'insert')=='ok' and save(u,dict(base,sq=2,gold=150))=='ok')
  bad=[save(u,dict(base,sq=3,gold=-5)),save(u,dict(base,sq=3,gold='lots')),save(u,dict(base,sq=3,inv={'copper_ore':-3})),save(u,dict(base,sq=3,cx={'warrior':-10}))]
  check(R,'impossible values are refused: negative or non-numeric gold, negative items, negative experience',
        'gold is not a valid amount' in bad[0] and 'gold is not a valid amount' in bad[1] and 'item count is negative' in bad[2] and 'experience is negative' in bad[3],bad)
  check(R,'the earlier rules still hold (a stale save is refused, another session is refused)',
        'stale save' in save(u,dict(base,sq=1)) and 'signed in elsewhere' in save(u,dict(base,sq=9,sess='B')))
  n0=q("select count(*) from public.jtr_audit where uid=%s",(u,))[0][0]
  save(u,dict(base,sq=4,gold=170));n1=q("select count(*) from public.jtr_audit where uid=%s",(u,))[0][0]
  save(u,dict(base,sq=5,gold=12000));save(u,dict(base,sq=6,gold=10));rows=q("select dgold from public.jtr_audit where uid=%s order by id",(u,))
  check(R,'large moves of gold (up or down) are written to the audit trail; small ones are not',n1==n0 and [r[0] for r in rows][-2:]==[11830,-11990],[n0,n1,rows])
  # daily history and restore
  save(u,dict(base,sq=7,gold=500,inv={'copper_ore':40000}),'update')   # too many items at once: refused
  big=dict(base,sq=7,gold=500,inv={'copper_ore':300});check(R,'(setup) a save with 300 ore',save(u,big)=='ok')
  n=q("select public.jtr_daily_backup()")[0][0]
  hist=q("select backed_up_at, gold from public.jtr_history('tester')")
  save(u,dict(base,sq=8,gold=0,inv={}))   # the player "loses" everything
  msg=q("select public.jtr_restore_player('tester', now())")[0][0]
  row=q("select data from public.players where id=%s",(u,))[0][0]
  before=q("select count(*) from public.players_history where id=%s and why='before restore'",(u,))[0][0]
  check(R,'the daily history keeps a copy of every save, and an owner can restore one (keeping the save it replaced)',
        n>=1 and hist and hist[0][1]==500 and 'Restored tester' in msg and row['inv'].get('copper_ore')==300 and row['gold']==500 and before==1,[n,hist,msg,row.get('inv'),before])
  late=save(u,dict(base,sq=9,gold=0,inv={}))
  check(R,'after a restore, a late save from a window that was still open cannot undo it',('stale save' in late) and row['sq']==1008,[late,row.get('sq')])
  ok=save(u,dict(row,sq=1009,sess='A',gold=520))
  check(R,'the player then plays on normally from the restored save',ok=='ok',ok)
  check(R,'players cannot reach the history, the audit trail or the restore (no API access)',
        q("select count(*) from information_schema.role_table_grants where table_name in ('players_history','jtr_audit') and grantee in ('anon','authenticated')")[0][0]==0
        and q("select has_function_privilege('anon','public.jtr_restore_player(text,timestamptz)','execute')")[0][0] is False)
  # rollback, then put the rules back
  pg().cursor().execute(open(os.path.join(ROOT,'supabase_rollback_0151.sql')).read())
  rb=save(u,dict(row,sq=1010,sess='A',gold=-1))
  pg().cursor().execute(open(os.path.join(ROOT,'supabase_rules_0151.sql')).read())
  again=save(u,dict(row,sq=1011,sess='A',gold=-1))
  check(R,'the rollback script puts back the v0.9.14 rule, and the v0.15.1 rules can be applied again',rb=='ok' and 'not a valid amount' in again,[rb,again])
async def main():
  build();build_mp();serve()
  sqltests()
  subprocess.run('rm -rf /tmp/wtest/state',shell=True)
  if not start_server('--var ADMINS:00000000-0000-4000-8000-000000000001'): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Owner','priest',errs);B=await player(b,'Mate','warrior',errs)
    print('.. in',flush=True)
    try: code=urllib.request.urlopen('http://127.0.0.1:8787/backup',timeout=10).status
    except urllib.error.HTTPError as e: code=e.code
    check(R,'the snapshot route cannot be reached from outside',code==404,code)
    bid=await ev(B,"USER.id")
    await ev(A,"mpSend({t:'fadd',to:'Mate'})");await until(A,"SOC.fr.some(f=>f.n==='Mate')",30000)
    await ev(A,"SRVBAK=null;mpSend({t:'mbak',now:1})");await until(A,"!!SRVBAK",30000)
    bk=json.loads(await ev(A,"JSON.stringify(SRVBAK)"))
    today=bk['l'][-1]['day'] if bk['l'] else ''
    check(R,'the world server takes a daily snapshot of everything it stores',bk['l'] and bk['l'][-1]['n']>0 and bk['admin'] is True,bk)
    await ev(B,"SRVBAK=null;mpSend({t:'mbak'})");await B.wait_for_timeout(2500)
    check(R,'ordinary players cannot list snapshots',await ev(B,"SRVBAK===null"))
    await ev(A,f"mpSend({{t:'frem',id:'{bid}'}})");await until(A,"!SOC.fr.some(f=>f.n==='Mate')",30000)
    aid=await ev(A,"USER.id")
    await ev(B,f"mpSend({{t:'mrestore',day:'{today}',key:'soc:{aid}'}})");await B.wait_for_timeout(2000)
    check(R,'only the owner can restore (a player who asks gets nothing back)',await ev(A,"!SOC.fr.some(f=>f.n==='Mate')"))
    await ev(A,f"mpSend({{t:'mrestore',day:'{today}',key:'soc:{aid}'}})")
    rs=await until(A,"LOGH.some(l=>/Restored 1 stored entry.*undo point u\\d+/.test(l))",30000)
    if not rs:
      await ev(A,"SRVST=null;mpSend({t:'mstat'})");await until(A,"!!SRVST",20000);print('errs',await ev(A,"JSON.stringify((SRVST||{}).errs)"),flush=True)
    await ev(A,"mpSend({t:'c',m:'hi'})")
    # the restored friends list is read again the next time it is needed (sign-in or a friends change); ask for it
    await ev(A,"(()=>{const w=mpWS;w.close()})()");back=await until(A,"mpOn&&SOC.fr.some(f=>f.n==='Mate')",90000)
    check(R,'the owner restores a friends list from that day’s snapshot',rs and back,[rs,back,await ev(A,"LOGH.slice(-3).join('|')")])
    # transaction log review
    await ev(A,"mpSend({t:'mod',cmd:'comp',to:'Mate',items:{},gold:25,why:'test'})")
    await ev(A,"openPanel('social')");await A.wait_for_timeout(600)
    hasbtn=await ev(A,"!!document.querySelector('[data-act=\"modtx\"]')&&!!document.querySelector('[data-act=\"modbak\"]')")
    await ev(A,"closePanel();TXQ='Mate';SRVTX=null;openPanel('txlog');mpSend({t:'mtx',who:'Mate'})");await until(A,"!!SRVTX",30000)
    tx=json.loads(await ev(A,"JSON.stringify({l:SRVTX.l.map(e=>e.mk+':'+(e.get&&e.get.gold)),uid:SRVTX.uid,t:$('#ptitle').textContent,h:$('#pc').textContent.slice(0,300)})"))
    check(R,'moderators can review the transaction log for one player (here, a compensation)',hasbtn and tx['uid']==bid and any(x.startswith('comp:') for x in tx['l']) and tx['t']=='Transactions',tx)
    await ev(A,"SRVTX=null;mpSend({t:'mtx',who:''})");await until(A,"!!SRVTX",30000)
    allt=json.loads(await ev(A,"JSON.stringify(SRVTX.l.map(e=>e.mk))"))
    check(R,'…or for everyone, and restores are logged too',('restore' in allt) and ('comp' in allt),allt)
    await ev(A,"SRVBAK=null;openPanel('baks');mpSend({t:'mbak'})");await until(A,"!!SRVBAK",30000);await A.wait_for_timeout(400)
    bp=await ev(A,"$('#ptitle').textContent+' | '+$('#pc').textContent.slice(0,200)")
    check(R,'the Backups view lists the snapshots',bp.startswith('Backups') and today in bp,bp)
    await ev(B,"SRVTX=null;mpSend({t:'mtx',who:''})");await B.wait_for_timeout(2500)
    check(R,'ordinary players cannot read the transaction log',await ev(B,"SRVTX===null"))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
