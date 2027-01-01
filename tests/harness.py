"""Shared test harness: builds a test copy of index.html with internals exposed, serves it, drives it with Playwright."""
import asyncio, os, subprocess, socket, time, json
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THREE=open(os.path.join(os.path.dirname(__file__),'node_modules/three/build/three.min.js')).read()
HOOK="window.__d=new Proxy({},{get:(o,k)=>{try{return eval(k)}catch(e){return undefined}}});window.__ev=s=>eval(s);"
def build():
    s=open(os.path.join(ROOT,'index.html'),encoding='utf-8').read()
    i=s.rindex('requestAnimationFrame(frame);')
    out=os.path.join(ROOT,'tests','_t.html')
    open(out,'w',encoding='utf-8').write(s[:i]+HOOK+s[i:])
    return out
def serve(port=8766):
    s=socket.socket()
    if s.connect_ex(('127.0.0.1',port))!=0:
        subprocess.Popen(['python3','-m','http.server',str(port)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
    s.close()
async def page(p,w=1280,h=720,mobile=False,ctx_store=None):
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist'])
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile,storage_state=ctx_store)
    async def r(route):
        u=route.request.url
        if 'three.min' in u: return await route.fulfill(body=THREE,content_type='application/javascript')
        if 'supabase' in u or 'fonts.g' in u: return await route.abort()
        await route.continue_()
    await ctx.route('**/*',r)
    pg=await ctx.new_page();pg.errs=[];pg.set_default_timeout(120000)   # slow test machines: allow two minutes per action
    pg.on('pageerror',lambda e:pg.errs.append(str(e)+' @ '+(e.stack or '').split('\n')[1][:120] if e.stack else str(e)))
    return b,ctx,pg
async def start(pg,cls='warrior',url='http://127.0.0.1:8766/tests/_t.html',fresh=True):
    await pg.goto(url);await pg.wait_for_timeout(1200)
    if fresh: await pg.evaluate("()=>localStorage.clear()");await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300)
    if await pg.is_visible('[data-c="%s"]'%cls):
        await pg.click('[data-c="%s"]'%cls);await pg.click('#go')
    elif await pg.is_visible('#cbtn'): await pg.click('#cbtn')
    await pg.wait_for_timeout(1800)
async def ev(pg,js): return await pg.evaluate("s=>window.__ev(s)",js)
async def flush(pg):
    for _ in range(120):
        st=await ev(pg,"[!!CS,!!DLG,DLG&&!!DLG.opts]")
        if st[0]: await ev(pg,"csEnd(true)")
        elif st[1]:
            await ev(pg,"DLG.opts?dPick(0):(dNext(),dNext())")
        else: return
        await pg.wait_for_timeout(20)
STEP_JS="""(()=>{const q=qById[%r],s=S.q[%r];if(!s||s.st!=='active')return null;const st=q.steps[s.step];
 if(st.t==='inspect'){if(st.need&&!have(st.need))addItem(st.need,1);inspectObj(QOBJ[st.obj])}
 else if(st.t==='talk')talkTo(st.npc);
 else if(st.t==='bring'){if(have(st.item)<(st.n||1))addItem(st.item,(st.n||1)-have(st.item));talkTo(st.npc)}
 else if(st.t==='get')addItem(st.item,st.n||1);
 else if(st.t==='craft')qEvent('craft',st.item,st.n||1);
 else if(st.t==='kill')qEvent('kill',st.mon,st.n||1);
 else if(st.t==='goto'){if(st.dungeon)travel(600,8);else{P.x=st.x;P.z=st.z}checkGoto()}
 return s.step})()"""
async def run_quest(pg,qid,stop_at=None):
    npc=await ev(pg,f"qById['{qid}'].npc")
    await ev(pg,f"travel(0,6);talkTo('{npc}')");await flush(pg)
    for _ in range(40):
        st=await ev(pg,f"S.q['{qid}']&&S.q['{qid}'].st==='active'?S.q['{qid}'].step:null")
        if st is None or (stop_at is not None and st>=stop_at): break
        await ev(pg,STEP_JS%(qid,qid));await pg.wait_for_timeout(60);await flush(pg)
    return await ev(pg,f"JSON.stringify(S.q['{qid}'])")
def check(results,name,ok,detail=''):
    results.append((name,bool(ok),detail));print(('PASS ' if ok else 'FAIL ')+name+(' — '+str(detail) if detail and not ok else ''))
async def until(pg,js,ms=6000):
    """Poll a JS condition until true (or time runs out); returns its last value."""
    t=0;v=None
    while t<ms:
        v=await ev(pg,js)
        if v: return v
        await pg.wait_for_timeout(200);t+=200
    return v
