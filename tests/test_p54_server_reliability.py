# v0.15.0 Phase 9 part 1: world-server reliability. Health endpoint, malformed messages, error log, rate limits, version
# check, heartbeat, reconnects (jitter, token refresh, instant retry), party resource bars, moderator Server status,
# "Sign out other devices".
import asyncio,sys,json,urllib.request
from playwright.async_api import async_playwright
from harness import *
from mp import *
R=[]
import re as _re
SV=_re.search(r'SERVER_V = "([0-9.]+)"',open(os.path.join(ROOT,'server/src/index.js')).read()).group(1)   # the version under test
def health():
  try: return json.loads(urllib.request.urlopen('http://127.0.0.1:8787/health',timeout=20).read().decode())
  except Exception as e: return {'err':str(e)}
# a raw socket in the page: returns what came back and how it closed
RAW="""async([tok,msgs,wait])=>{return await new Promise(res=>{const got=[];let code=null;const ws=new WebSocket('ws://127.0.0.1:8787/ws');
 ws.onmessage=e=>{try{got.push(JSON.parse(e.data))}catch(x){}};ws.onclose=e=>{code=e.code};
 ws.onopen=()=>{for(const m of msgs){if(m==='AUTH')ws.send(JSON.stringify({t:'auth',token:tok}));else if(typeof m==='object'&&m.auth)ws.send(JSON.stringify({t:'auth',token:tok,v:m.auth}));else if(typeof m==='object'&&m.rep){for(let i=0;i<m.rep;i++)ws.send(JSON.stringify(m.msg))}else ws.send(m)}};
 setTimeout(()=>{const open=ws.readyState===1;try{ws.close()}catch(x){}res({types:got.map(g=>g.t),got:got.slice(-40),code,open})},wait)})}"""
async def main():
  build();build_mp();serve()
  for f in ['/tmp/wtest/state']: subprocess.run('rm -rf '+f,shell=True)
  if not start_server('--var ADMINS:00000000-0000-4000-8000-000000000001'): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Modone','priest',errs);B=await player(b,'Mate','warrior',errs)
    print('.. in',flush=True)
    h=health()
    check(R,'the world server has a public health check (version, players online, uptime, message stats)',h.get('ok') is True and h.get('v')==SV and h.get('online',0)>=2 and 'avgMs' in h and 'errors' in h,h)
    aid=await ev(A,"USER.id");bid=await ev(B,"USER.id")
    tok=f"dev:00000000-0000-4000-8000-000000000099:Rawone"
    # ---------- malformed data ----------
    e0=health().get('errors',0)
    r=await A.evaluate(RAW,[tok,['null','[]','"x"','{"t":5}','{"t":"aaaaaaaaaaaaaaaaaaaa"}','{not json','AUTH',json.dumps({'t':'ping','k':1})],8000])
    e1=health().get('errors',0)
    check(R,'malformed messages are ignored without errors, and the connection still works afterwards',('w' in r['types']) and ('pong' in r['types']) and e1==e0,[r['types'][:12],r['code'],e0,e1])
    # ---------- error log ----------
    r=await A.evaluate(RAW,[tok,['AUTH','{"t":"boom"}',json.dumps({'t':'ping','k':2})],8000])
    e2=health().get('errors',0)
    check(R,'a failing message is caught and logged, and the player stays connected',e2==e1+1 and 'pong' in r['types'],[e1,e2,r['types'][-4:]])
    # ---------- rate limit ----------
    for _ in range(3):   # the counters start again every 10 minutes: measure inside one window
      h0=health();d0=h0.get('dropped',0)
      r=await A.evaluate(RAW,[tok,['AUTH',{'rep':150,'msg':{'t':'e','e':'wave'}},json.dumps({'t':'ping','k':3})],9000])
      h1=health();d1=h1.get('dropped',0)
      if h0.get('since')==h1.get('since'):break
      await A.wait_for_timeout(11000)
    warn=any(g.get('t')=='sys' and 'too fast' in g.get('m','') for g in r['got'])
    check(R,'a burst of too many messages is cut down: extra ones are dropped and the sender is warned',d1-d0>=50 and warn and r['open'],[d0,d1,warn,r['code']])
    r=await A.evaluate(RAW,[tok,['AUTH',{'rep':600,'msg':{'t':'e','e':'wave'}}],9000])
    check(R,'a connection that keeps flooding is closed',r['code']==4008,r['code'])
    # ---------- version check ----------
    r=await A.evaluate(RAW,[tok,[{'auth':'0.12.0'}],6000])
    old=[g for g in r['got'] if g.get('t')=='ver']
    check(R,'a client older than the oldest allowed version is told to reload and is not let in',r['code']==4009 and old and old[0].get('old')==1 and 'w' not in r['types'],[r['types'],r['code']])
    v=json.loads(await ev(A,"JSON.stringify(SRVV)"))
    check(R,'the server tells the client its version, the newest client and the oldest allowed',v and v.get('sv')==SV and v.get('latest')==SV and v.get('min')=='0.13.0',v)
    bn=json.loads(await ev(A,"(()=>{const keep=SRVV,b=$('#updban');SRVV={sv:'9.9.9',latest:'9.9.9',min:'0.1.0'};verCheck();const r={soft:!b.hidden&&!b.classList.contains('hard'),tx:$('#updtx').textContent,v:VEROLD};$('#updno').click();r.hid=b.hidden;SRVV=keep;return JSON.stringify(r)})()"))
    check(R,'when a newer client is out, players see a gentle Reload banner they can put off',bn['soft'] and 'v9.9.9' in bn['tx'] and not bn['v'] and bn['hid'],bn)
    # ---------- heartbeat ----------
    await ev(A,"NET.pong=0;mpSend({t:'ping',k:7})")
    check(R,'the client and server exchange a heartbeat',await until(A,"NET.pong>0",15000))
    # ---------- party + resource bars ----------
    await ev(A,"mpSend({t:'pinv',to:'Mate'})");await until(B,"!$('#ask').hidden",60000);await ev(B,"$('#askY').click()")
    await until(A,"PARTY.m.length===2",90000)
    await ev(B,"window.__rk=setInterval(()=>{P.res=90},200)");rs=await until(A,f"MPL['{bid}']&&MPL['{bid}'].rs>=60",40000)   # rage drains out of combat, so keep it topped up
    bar=await ev(A,f"(()=>{{$('#party').dataset.k='';partyUI();const i=document.querySelector('#party [data-pf=\"{bid}\"] .rsb i');return i?i.style.width+'|'+MPL['{bid}'].rs+'%':''}})()")
    me=await ev(A,"!!document.querySelector('#party [data-pf=\"me\"] .rsb')");await ev(B,"clearInterval(__rk)")
    check(R,'party frames show each member’s mana, rage or energy under their health',rs and '|' in bar and bar.split('|')[0]==bar.split('|')[1] and me,[rs,bar,me])
    # ---------- reconnects ----------
    j=json.loads(await ev(A,"(()=>{mpRetry=1;const t0=Date.now();mpLater();const d=mpNext-t0;clearTimeout(NET.timer);const r=[d];mpRetry=1;mpLater();r.push(mpNext-Date.now());clearTimeout(NET.timer);mpRetry=0;mpNext=0;return JSON.stringify(r)})()"))
    check(R,'reconnect waits double each time with some randomness (so players do not all return at once)',all(1300<=x<=2700 for x in j),j)
    await ev(A,"window.__rf=0;window.__sb=sb;sb={auth:{refreshSession:async()=>{__rf++;return{data:{session:{access_token:TOKEN}}}}}};NET.tokenAt=0")
    await ev(A,"(()=>{const w=mpWS;const h=w.onclose;w.onclose=null;w.close();h({code:4001})})()")
    tk=await until(A,"__rf===1",8000)
    back=await until(A,"mpOn",90000)
    await ev(A,"sb=__sb")
    check(R,'an expired sign-in is refreshed before reconnecting, and the player gets back in',tk and back,[tk,back])
    await ev(A,"(()=>{const w=mpWS;w.close()})()");await until(A,"!mpOn",15000)
    rc=await ev(A,"$('#online').textContent")
    await ev(A,"window.dispatchEvent(new Event('online'))")
    fast=await until(A,"mpOn",60000)
    check(R,'after a drop the status shows the countdown, and coming back online reconnects at once',('Reconnect' in rc or 'Connecting' in rc) and fast,[rc,fast])
    # ---------- moderator status ----------
    await ev(A,"mpSend({t:'boom'})");await A.wait_for_timeout(800)
    await ev(A,"$('[data-act=\"srvst\"]')||0;SRVST=null;openPanel('srv');mpSend({t:'mstat'})")
    ok=await until(A,"!!SRVST",30000)
    st=json.loads(await ev(A,"JSON.stringify({types:(SRVST||{}).types,errs:((SRVST||{}).errs||[]).map(e=>e.m),html:$('#ptitle').textContent+' | '+$('#pc').textContent.slice(0,200)})"))
    check(R,'moderators can see server status: messages, timings and recent errors',ok and st['types'] and any('test error' in e for e in st['errs']) and st['html'].startswith('Server status') and ('World server v'+SV) in st['html'],st)
    nm=await ev(B,"(()=>{SRVST=null;mpSend({t:'mstat'});return 1})()");await B.wait_for_timeout(2500)
    check(R,'other players cannot see server status',await ev(B,"SRVST===null"))
    await ev(A,"closePanel()")
    # ---------- sign out other devices ----------
    so=await ev(A,"(async()=>{window.__so=null;const keep=sb;sb={auth:{signOut:async o=>{__so=o;return{}},refreshSession:async()=>({data:{}})}};openPanel('settings');await new Promise(r=>setTimeout(r,800));const btn=document.querySelector('[data-act=\"signoth\"]');if(btn)btn.click();await new Promise(r=>setTimeout(r,800));sb=keep;closePanel();return JSON.stringify({btn:!!btn,so:__so})})()")
    so=json.loads(so)
    check(R,'Settings can sign this account out on every other device',so['btn'] and so['so']=={'scope':'others'},so)
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
