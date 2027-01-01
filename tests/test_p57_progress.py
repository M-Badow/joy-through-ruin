# v0.15.3 Phase 9 part 3b: progression checks. The database refuses quests started out of order or below their level and
# achievements a save does not meet, never refuses what older saves already hold, and checks new characters too; the
# rules match the game's data and can be rolled back. In the game, normal quest progress saves and an edited save is
# refused. The world server keeps a progress ledger that moderators see, with anything out of order.
import asyncio,sys,json,os,uuid,subprocess,importlib.util
os.environ['JTR_PG']='1'
from playwright.async_api import async_playwright
from harness import *
from mp import *
R=[]
spec=importlib.util.spec_from_file_location('gen',os.path.join(os.path.dirname(os.path.abspath(__file__)),'gen_progress.py'))
gen=importlib.util.module_from_spec(spec);spec.loader.exec_module(gen)
def save(uid,data,op='update'):
  c=pg().cursor()
  try:
    if op=='insert': c.execute("insert into public.players(id,username,data) values (%s,%s,%s)",(uid,'t'+uid[:6],json.dumps(data)))
    else: c.execute("update public.players set data=%s where id=%s",(json.dumps(data),uid))
    return 'ok'
  except Exception as e: return str(e).split('\n')[0]
def sqltests(XPT):
  pg_reset()
  u=str(uuid.uuid4());b={'cx':{'warrior':100},'sx':{},'gold':0,'inv':{},'bank':{},'sq':1,'sess':'A','q':{},'ach':{}}
  D={'st':'done'};A={'st':'active','step':0,'p':0}
  ok=[save(u,b,'insert'),save(u,dict(b,sq=2,q={'q1':A})),save(u,dict(b,sq=3,q={'q1':D},ach={'q1':1})),save(u,dict(b,sq=4,q={'q1':D,'q14':A},ach={'q1':1}))]
  check(R,'normal quest progress and a deserved achievement are accepted',ok==['ok']*4,ok)
  bad=save(u,dict(b,sq=5,q={'q1':D,'q14':A,'q6':A},ach={'q1':1}))
  check(R,'a quest started before the quests it needs is refused','before the quests it needs' in bad,bad)
  low=save(u,dict(b,sq=5,q={'q1':D,'q14':A,'q19':A},ach={'q1':1}))
  sk=save(u,dict(b,sq=5,q={'q1':D,'q14':A,'q3':A},ach={'q1':1}))
  check(R,'a quest started below its class or skill level is refused','below its level' in low and 'below its level' in sk,[low,sk])
  fake=[save(u,dict(b,sq=5,q={'q1':D,'q14':A},ach={'q1':1,a:1})) for a in ['q5','c30','all6','sk60','tot500','qall']]
  check(R,'achievements the save does not meet are refused (quest counts, main story, class, skill and total levels)',all('without meeting it' in f for f in fake),fake)
  cx={c:XPT[21] for c in ['warrior','mage','ranger','priest','assassin','necromancer']}
  good=save(u,dict(b,sq=5,cx=cx,q={'q1':D,'q14':A,'q19':A},ach={'q1':1,'all6':1}))
  check(R,'…and accepted once the save does meet them (all six classes at level 20, a level 18 quest)',good=='ok',good)
  # older saves: progress already in the stored save is never judged again
  v=str(uuid.uuid4());c=pg().cursor()
  c.execute("alter table public.players disable trigger jtr_check");c.execute("insert into public.players(id,username,data) values (%s,'legacy',%s)",(v,json.dumps(dict(b,q={'q6':A},ach={'c60':1}))));c.execute("alter table public.players enable trigger jtr_check")
  leg=[save(v,dict(b,sq=2,q={'q6':A},ach={'c60':1},gold=5)),save(v,dict(b,sq=3,q={'q6':D},ach={'c60':1},gold=6))]
  check(R,'an older save that holds out-of-order progress (allowed by an earlier version) still saves, and can finish that quest',leg==['ok','ok'],leg)
  nc=save(str(uuid.uuid4()),dict(b,q={'q1':D,'q6':D}),'insert')
  check(R,'a new character (or first upload) with impossible progress is refused',"before the quests it needs" in nc,nc)
  pg().cursor().execute(open(os.path.join(ROOT,'supabase_rollback_0153.sql')).read())
  rb=save(u,dict(b,sq=6,q={'q1':D,'q14':A},ach={'q1':1,'c60':1}))
  pg().cursor().execute(open(os.path.join(ROOT,'supabase_rules_0153.sql')).read())
  again=save(u,dict(b,sq=7,cx=cx,q={'q1':D,'q14':A,'q19':A,'q12':A},ach={'q1':1,'all6':1,'c60':1}))
  still=q1=pg().cursor();q1.execute("select count(*) from pg_tables where tablename in ('jtr_boss_items','jtr_quests')");nt=q1.fetchone()[0]
  check(R,'the rollback puts back the v0.15.2 rules (the boss item list stays), and the v0.15.3 rules can be applied again',rb=='ok' and 'before the quests it needs' in again and nt==2,[rb,again,nt])
async def main():
  build();build_mp();serve()
  async with async_playwright() as p:
    b0,ctx,pg_=await page(p,900,600);await start(pg_,'warrior')
    tbl=json.loads(await ev(pg_,gen.JS));await b0.close()
  check(R,"the server's quest requirements are the game's own data (regenerate with tests/gen_progress.py)",gen.render_js(tbl)==open(os.path.join(ROOT,'server/src/progress.js')).read())
  a,rb=gen.render_sql(tbl)
  check(R,'the v0.15.3 database rules and their rollback match the generator',a==open(os.path.join(ROOT,'supabase_rules_0153.sql')).read() and rb==open(os.path.join(ROOT,'supabase_rollback_0153.sql')).read())
  sqltests(tbl['XPT'])
  pg_reset()
  subprocess.run('rm -rf /tmp/wtest/state',shell=True)
  if not start_server('--var ADMINS:00000000-0000-4000-8000-000000000001'): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Owner','priest',errs);B=await player(b,'Mate','warrior',errs)
    print('.. in',flush=True)
    await until(A,"!!SRVV&&SRVV.sv==='0.15.3'",30000)
    uid=await ev(B,"USER.id")
    await ev(B,"acceptQuest('q1');claim('q1')");await B.wait_for_timeout(500)
    await ev(B,"achCheck();cloudPut(true)");await B.wait_for_timeout(4000)
    row=pg_row(uid) or {}
    check(R,'in the game, finishing a quest and earning its achievement saves normally',(row.get('q') or {}).get('q1',{}).get('st')=='done' and 'q1' in (row.get('ach') or {}),[row.get('q'),row.get('ach')])
    await ev(B,"progSend()");await B.wait_for_timeout(1500)
    await ev(A,"TXQ='Mate';SRVTX=null;openPanel('txlog');mpSend({t:'mtx',who:'Mate'})");await until(A,"!!SRVTX",30000)
    pr=json.loads(await ev(A,"JSON.stringify(SRVTX.prog)"))
    check(R,'the world server’s progress ledger records the quest and the achievement',pr and pr['nq']==1 and any(k=='quest q1' for k,t in pr['last']) and any(k=='achievement q1' for k,t in pr['last']) and not pr['odd'],pr)
    await ev(B,"mpSend({t:'prog',q:['q1','q6'],a:['q1','q5']})");await B.wait_for_timeout(1500)
    await ev(A,"SRVTX=null;mpSend({t:'mtx',who:'Mate'})");await until(A,"!!SRVTX",30000);await A.wait_for_timeout(500)
    pr=json.loads(await ev(A,"JSON.stringify(SRVTX.prog)"));txt=await ev(A,"$('#pc').textContent")
    check(R,'out-of-order progress is noted for moderators and shown in the Transactions view',len(pr['odd'])==2 and 'Progress ledger' in txt and 'Out of order (2)' in txt and 'finished without q5' in txt,[pr['odd'],txt[-400:]])
    # an edited save is refused by the database and the player is told
    await ev(B,"S.q.q6={st:'done',step:0,p:0};cloudPut(true)");await B.wait_for_timeout(4000)
    row=pg_row(uid) or {};log=await ev(B,"LOGH.slice(-6).join('|')")
    check(R,'an edited save with a quest out of order is refused; the last good save is kept',not (row.get('q') or {}).get('q6') and 'refused to save' in log and 'quests it needs' in log,[list((row.get('q') or {}).keys()),log[-300:]])
    await ev(B,"delete S.q.q6;cloudPut(true)");await B.wait_for_timeout(4000)
    check(R,'once the edit is undone, saving works again',(pg_row(uid) or {}).get('sq',0)>row.get('sq',0))
    await ev(A,"SRVTX=null;mpSend({t:'mtx',who:'Mate'})");await until(A,"!!SRVTX",30000)
    await ev(B,"SRVTX=null;mpSend({t:'mtx',who:'Owner'})");await B.wait_for_timeout(2500)
    check(R,'ordinary players cannot read anyone’s ledger',await ev(B,"SRVTX===null"))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
