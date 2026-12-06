"""Multiplayer harness: isolated local world server (wrangler dev, DEV_AUTH) + mocked Supabase."""
import asyncio,json,time,os,subprocess,socket,shutil
from harness import ROOT,THREE,HOOK
SBJS=open('/tmp/sbpkg/package/dist/umd/supabase.js').read()
USERS={};DB={}
def build_mp():
    s=open(os.path.join(ROOT,'index.html'),encoding='utf-8').read().replace("wss://jtr-server.mr-mohd-badow.workers.dev/ws","ws://127.0.0.1:8787/ws")
    i=s.rindex('requestAnimationFrame(frame);');open(os.path.join(ROOT,'tests','_mp.html'),'w',encoding='utf-8').write(s[:i]+HOOK+s[i:])
def start_server(extra=''):
    shutil.copy(os.path.join(ROOT,'server/src/index.js'),'/tmp/wtest/src/index.js')
    subprocess.run("pkill -f 'wrangler dev' ; pkill -f workerd ; sleep 1",shell=True)
    for _ in range(20):
        t=socket.socket()
        busy=t.connect_ex(('127.0.0.1',8787))==0;t.close()
        if not busy: break
        time.sleep(0.5)
    log=open('/tmp/wtest/wd.log','w')
    subprocess.Popen("npx wrangler dev --port 8787 --var DEV_AUTH:1 "+extra+" --persist-to /tmp/wtest/state",shell=True,cwd='/tmp/wtest',stdout=log,stderr=log)
    for _ in range(60):
        s=socket.socket()
        if s.connect_ex(('127.0.0.1',8787))==0: s.close();time.sleep(1.5);return True
        s.close();time.sleep(1)
    return False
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
            em=body['email'];usr={"id":"uid-%d"%(len(USERS)+1),"aud":"authenticated","email":em,"user_metadata":body.get('data',{}),"app_metadata":{}}
            USERS[em]=(body['password'],usr);return await route.fulfill(status=200,headers=H,body=json.dumps(sess(usr)))
        if '/auth/v1/token' in u:
            em=body.get('email');
            if em in USERS: return await route.fulfill(status=200,headers=H,body=json.dumps(sess(USERS[em][1])))
            return await route.fulfill(status=400,headers=H,body=json.dumps({"error":"invalid_grant","error_description":"Invalid login credentials"}))
        if '/rest/v1/players' in u:
            uid=u.split('id=eq.')[-1].split('&')[0] if 'id=eq.' in u else None
            if req.method=='GET':
                rows=[DB[uid]] if uid in DB else []
                return await route.fulfill(status=200,headers=H,body=json.dumps(rows))
            if isinstance(body,list): body=body[0]
            if body.get('id'): DB[body['id']]=dict(DB.get(body['id'],{}),**body)
            return await route.fulfill(status=201,headers=H,body='')
        return await route.fulfill(status=200,headers=H,body='{}')
    await route.continue_()
async def player(b,name,cls,errs,new=True):
    ctx=await b.new_context(viewport={'width':1100,'height':700});await ctx.route('**/*',handler)
    pg=await ctx.new_page();pg.on('pageerror',lambda e:errs.append(name+' '+str(e)))
    await pg.goto('http://127.0.0.1:8766/tests/_mp.html');await pg.wait_for_timeout(1500)
    await pg.fill('#lu',name);await pg.fill('#lp','secret123')
    await pg.click('#lup' if new else '#lin')
    try: await pg.wait_for_selector('#title:not([hidden])',timeout=8000)
    except Exception: pass
    await pg.wait_for_timeout(600)
    if not new and await pg.is_visible('#cbtn'):await pg.click('#cbtn')
    else:await pg.click(f'[data-c="{cls}"]');await pg.click('#go')
    await pg.wait_for_timeout(2500);return pg
