"""Multiplayer harness: isolated local world server (wrangler dev, DEV_AUTH) + mocked Supabase."""
import asyncio,json,time,os,subprocess,socket,shutil
from harness import ROOT,THREE,HOOK
SBJS=open('/tmp/sbpkg/package/dist/umd/supabase.js').read()
USERS={};DB={}
# v0.9.14: with JTR_PG=1 the mocked Supabase stores saves in a local PostgreSQL that runs the real save rule
# (supabase_anticheat.sql), and the world server signs receipts with the same test secret.
PG=os.environ.get('JTR_PG')=='1';PGK='testsecret';_pg=None
FAIL=set();DELAY={};SAVES=[]   # test controls: save server down for these ids / slow by N seconds; log of saves (id, sq)
def pg():
    global _pg
    if _pg is None:
        import psycopg2;_pg=psycopg2.connect(host='/tmp/pgt',port=5499,user='postgres',dbname='postgres');_pg.autocommit=True
    return _pg
def pg_reset():
    c=pg().cursor()
    c.execute("drop table if exists public.players cascade; drop table if exists public.jtr_used_receipts, public.jtr_secret cascade")
    c.execute("do $$ begin create role anon; exception when others then null; end $$; do $$ begin create role authenticated; exception when others then null; end $$;")
    c.execute("create table public.players(id uuid primary key, username text, data jsonb not null, updated_at timestamptz not null default now())")
    c.execute("drop table if exists public.jtr_audit, public.players_history, public.jtr_boss_items, public.jtr_quests, public.jtr_achk, public.jtr_xpt cascade")
    c.execute(open(os.path.join(ROOT,'supabase_anticheat.sql')).read())
    # v0.15.1: the live project runs the v0.15.1 rules and the daily history on top (pg_cron is missing here: it only notes that)
    c.execute(open(os.path.join(ROOT,'supabase_rules_0151.sql')).read())
    c.execute(open(os.path.join(ROOT,'supabase_backup_daily.sql')).read())
    # v0.15.2: and the boss item audit
    if os.path.exists(os.path.join(ROOT,'supabase_rules_0152.sql')): c.execute(open(os.path.join(ROOT,'supabase_rules_0152.sql')).read())
    # v0.15.3: and the progression checks
    if os.path.exists(os.path.join(ROOT,'supabase_rules_0153.sql')): c.execute(open(os.path.join(ROOT,'supabase_rules_0153.sql')).read())
    c.execute("insert into public.jtr_secret values ('rcpt',%s)",(PGK,))
def build_mp():
    s=open(os.path.join(ROOT,'index.html'),encoding='utf-8').read().replace("wss://jtr-server.mr-mohd-badow.workers.dev/ws","ws://127.0.0.1:8787/ws")
    # online tests check the network, not the picture: run them at Low graphics so the software renderer can keep up
    assert s.count('optApply();gfxApply();boot();')==1;s=s.replace('optApply();gfxApply();boot();',"OPT.gfx='low';{const _r=renderer.render.bind(renderer);let _n=0;renderer.render=(a,b)=>{if(_n++%8===0)_r(a,b);else{b.updateMatrixWorld();a.updateMatrixWorld()}}}optApply();gfxApply();boot();")
    # ...and draw only one frame in eight (the game logic still runs every frame; cameras keep their matrices up to date)
    i=s.rindex('requestAnimationFrame(frame);');open(os.path.join(ROOT,'tests','_mp.html'),'w',encoding='utf-8').write(s[:i]+HOOK+s[i:])
def start_server(extra=''):
    # every module of the world server (v0.15.2: index.js imports the generated bossloot.js)
    for f in os.listdir(os.path.join(ROOT,'server/src')):
        if f.endswith('.js'): shutil.copy(os.path.join(ROOT,'server/src',f),'/tmp/wtest/src/'+f)
    subprocess.run("pkill -f 'wrangler dev' ; pkill -f workerd ; sleep 1",shell=True)
    for _ in range(20):
        t=socket.socket()
        busy=t.connect_ex(('127.0.0.1',8787))==0;t.close()
        if not busy: break
        time.sleep(0.5)
    log=open('/tmp/wtest/wd.log','w')
    if PG: extra+=' --var RCPT_KEY:'+PGK
    # wrangler records a trace of every message by default (2.8 GB in eight hours, and it slows the server down): off
    os.environ.setdefault("X_LOCAL_OBSERVABILITY","false")
    subprocess.Popen("npx wrangler dev --port 8787 --var DEV_AUTH:1 "+extra+" --persist-to /tmp/wtest/state",shell=True,cwd='/tmp/wtest',stdout=log,stderr=log)
    for _ in range(60):
        s=socket.socket()
        if s.connect_ex(('127.0.0.1',8787))==0: s.close();time.sleep(1.5);return True
        s.close();time.sleep(1)
    return False
def pg_seed(uid,data):
    """Store a save directly, bypassing the rule (test setup only)."""
    c=pg().cursor();c.execute("set session_replication_role=replica")
    c.execute("insert into public.players(id,username,data) values (%s,'p',%s) on conflict (id) do update set data=excluded.data",(uid,json.dumps(data)))
    c.execute("set session_replication_role=origin")
def pg_row(uid):
    c=pg().cursor();c.execute("select data from public.players where id=%s",(uid,));r=c.fetchone();return r[0] if r else None
def sess(u): return {"access_token":"dev:%s:%s"%(u["id"],u["user_metadata"]["display"]),"token_type":"bearer","expires_in":3600,"expires_at":int(time.time())+3600,"refresh_token":"r","user":u}
async def handler(route):
    req=route.request;u=req.url
    if 'three.min' in u: return await route.fulfill(body=THREE,content_type='application/javascript')
    if 'supabase-js' in u: return await route.fulfill(body=SBJS,content_type='application/javascript')
    if 'fonts.g' in u: return await route.fulfill(body='',content_type='text/css')
    if 'supabase.co' in u:
        H={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*','content-type':'application/json'}
        if req.method=='OPTIONS': return await route.fulfill(status=200,headers=H,body='')
        body=json.loads(req.post_data) if req.post_data else {}
        if '/auth/v1/signup' in u:
            em=body['email'];usr={"id":"00000000-0000-4000-8000-%012d"%(len(USERS)+1),"aud":"authenticated","email":em,"user_metadata":body.get('data',{}),"app_metadata":{}}
            USERS[em]=(body['password'],usr);return await route.fulfill(status=200,headers=H,body=json.dumps(sess(usr)))
        if '/auth/v1/token' in u:
            em=body.get('email');
            if em in USERS: return await route.fulfill(status=200,headers=H,body=json.dumps(sess(USERS[em][1])))
            return await route.fulfill(status=400,headers=H,body=json.dumps({"error":"invalid_grant","error_description":"Invalid login credentials"}))
        if '/rest/v1/players' in u:
            uid=u.split('id=eq.')[-1].split('&')[0] if 'id=eq.' in u else None
            if req.method=='GET':
                if PG:
                    c=pg().cursor();c.execute("select id::text,username,data from public.players where id=%s",(uid,))
                    rows=[{"id":r[0],"username":r[1],"data":r[2]} for r in c.fetchall()]
                    return await route.fulfill(status=200,headers=H,body=json.dumps(rows))
                rows=[DB[uid]] if uid in DB else []
                return await route.fulfill(status=200,headers=H,body=json.dumps(rows))
            if isinstance(body,list): body=body[0]
            bid=body.get('id')
            if bid in DELAY: await asyncio.sleep(DELAY[bid])
            if bid in FAIL: return await route.fulfill(status=503,headers=H,body='{"message":"unavailable"}')
            if bid: SAVES.append((bid,(body.get('data') or {}).get('sq')))
            if PG and body.get('id'):
                try:
                    pg().cursor().execute("insert into public.players(id,username,data) values (%s,%s,%s) on conflict (id) do update set data=excluded.data, username=excluded.username",(body['id'],body.get('username') or 'p',json.dumps(body['data'])))
                except Exception as e:
                    if os.environ.get('JTR_PGLOG'): print('PGREJ',body['id'][-3:],str(e).split('\n')[0],flush=True)
                    return await route.fulfill(status=400,headers=H,body=json.dumps({"code":"P0001","message":str(e).split('\n')[0]}))
                return await route.fulfill(status=201,headers=H,body='')
            if body.get('id'): DB[body['id']]=dict(DB.get(body['id'],{}),**body)
            return await route.fulfill(status=201,headers=H,body='')
        return await route.fulfill(status=200,headers=H,body='{}')
    await route.continue_()
async def player(b,name,cls,errs,new=True):
    ctx=await b.new_context(viewport={'width':1100,'height':700});await ctx.route('**/*',handler)
    pg=await ctx.new_page();pg.set_default_timeout(120000);pg.on('pageerror',lambda e:errs.append(name+' '+str(e)))
    await pg.goto('http://127.0.0.1:8766/tests/_mp.html',timeout=240000);await pg.wait_for_timeout(1500)
    await pg.fill('#lu',name);await pg.fill('#lp','secret123')
    await pg.click('#lup' if new else '#lin')
    try: await pg.wait_for_selector('#title:not([hidden])',timeout=8000 if new else 90000)   # a returning player: wait for the title screen and its Continue button
    except Exception: pass
    if not new:
        try: await pg.wait_for_selector('#cbtn',state='visible',timeout=30000)
        except Exception: pass
    await pg.wait_for_timeout(600)
    if not new and await pg.is_visible('#cbtn'):
        try:await pg.click('#cbtn',timeout=15000)
        except Exception:await pg.evaluate("document.querySelector('#cbtn').click()")   # the page is busy rendering under load
    else:
        try: await pg.click(f'[data-c="{cls}"]',timeout=8000);await pg.click('#go',timeout=8000)
        except Exception:  # a busy machine with several 3D pages open: click through the page itself
            await pg.evaluate(f"document.querySelector('[data-c=\"{cls}\"]').click()");await pg.wait_for_timeout(500);await pg.evaluate("document.querySelector('#go').click()")
    # wait until the character is really in the game (a busy machine can take much longer than 2.5 s)
    for _ in range(240):
        try:
            if await pg.evaluate("typeof S!=='undefined'&&!!S&&state==='play'"):break
        except Exception: pass
        await pg.wait_for_timeout(500)
    await pg.wait_for_timeout(1000);return pg
