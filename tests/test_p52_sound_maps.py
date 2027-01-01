# v0.14.3 Phase 8 part 4a: ambience (beds and short sounds that fit the place, time and weather) on its own volume, footsteps
# by ground, night music, the boss track and combat drums; explored areas on the world map, hover names, the explored
# figure and the Cartographer achievement. Old saves start fully explored.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
SETT="(t=>{const now=Date.now();SRVDT=Math.floor(now/1000/DAYLEN)*DAYLEN*1000+t*DAYLEN*1000-now})"
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    await ev(pg,"S.tut='done';tutEl.hidden=true;OPT.wx=false")
    # ---------------- explored areas (a brand-new character) ----------------
    await until(pg,"!!S.exp",8000)
    f=json.loads(await ev(pg,"JSON.stringify({len:[S.exp.v.length,S.exp.o.length],town:expSeen(0,-11),grove:expSeen(-127,-134),out:expSeen(-1000,-80),pct:expPct('v')})"))
    check(R,'a new character starts with Ashford revealed and the rest of the map unexplored',f['town'] and not f['grove'] and not f['out'] and 0<f['pct']<40 and f['len']==[289,225],f)
    await ev(pg,"openPanel('map')");await pg.wait_for_timeout(600)
    h0=json.loads(await ev(pg,"(()=>{MAPV.z=1;MAPV.cx=null;drawMap();return JSON.stringify(MAPV.hits.map(h=>h.t))})()"))
    check(R,'the map hides the names of places you have not seen yet',('Ashford' in h0) and ('Ashwood Grove' not in h0) and ('Silkfen Marsh' not in h0),h0)
    ex0=await ev(pg,"$('#mexp').textContent")
    check(R,'the map says how much of the land you have explored',ex0.startswith('Explored: ') and '% of the Ashford lands' in ex0,ex0)
    # hover a name
    pos=json.loads(await ev(pg,"(()=>{const c=$('#bigmap'),r=c.getBoundingClientRect(),h=MAPV.hits.find(h=>h.t==='Ashford');return JSON.stringify([r.left+h.px*r.width/c.width,r.top+h.py*r.height/c.height])})()"))
    await pg.mouse.move(pos[0],pos[1]);await pg.wait_for_timeout(300)
    tip=await ev(pg,"$('#maptip').hidden?'':$('#maptip').textContent")
    check(R,'pointing at a place on the map shows its name',tip=='Ashford',tip)
    await ev(pg,"closePanel()")
    await ev(pg,"travel(-127,-134)");await until(pg,"expSeen(-127,-134)",15000)
    f2=json.loads(await ev(pg,"(()=>{const h=S.exp.v;S.exp={v:h,o:S.exp.o};return JSON.stringify({seen:expSeen(-127,-134),near:expSeen(-117,-134),far:expSeen(-127,-60),pct:expPct('v')})})()"))
    check(R,'walking somewhere reveals the area around you, and it is kept in the save',f2['seen'] and f2['near'] and not f2['far'] and f2['pct']>f['pct'],[f,f2])
    await ev(pg,"openPanel('map')");await pg.wait_for_timeout(400)
    h1=json.loads(await ev(pg,"(()=>{drawMap();return JSON.stringify(MAPV.hits.map(h=>h.t))})()"));await ev(pg,"closePanel()")
    check(R,'the map then shows that place',('Ashwood Grove' in h1),h1)
    await ev(pg,"travel(-1000,-80)");await until(pg,"expSeen(-1000,-80)",15000)
    o=json.loads(await ev(pg,"JSON.stringify({o:expSeen(-1000,-80),pct:expPct('o')})"))
    check(R,'the Outlands have their own map to explore',o['o'] and o['pct']>0,o)
    old=json.loads(await ev(pg,"(()=>{const keep=S.exp,cx=S.cx[S.cls];delete S.exp;S.cx[S.cls]=Math.max(cx,500);expInit();const r={grove:expSeen(-40,120),out:expSeen(-1000,60),pct:expPct('v')};S.exp=keep;S.cx[S.cls]=cx;return JSON.stringify(r)})()"))
    check(R,'a character saved before this version starts with the whole map explored',old['grove'] and old['out'] and old['pct']==100,old)
    ca=json.loads(await ev(pg,"(()=>{const keep=S.exp;S.exp={v:'f'.repeat(289),o:keep.o};achCheck();const r={got:!!S.ach.cart,title:(ACH.find(a=>a[0]==='cart')||[])[4]};S.exp=keep;return JSON.stringify(r)})()"))
    check(R,'exploring 90% of the Ashford lands earns Cartographer (title: the Wayfinder)',ca['got'] and ca['title']=='the Wayfinder',ca)
    # ---------------- ambience ----------------
    await ev(pg,"travel(-40,60)");await pg.wait_for_timeout(800)
    await ev(pg,SETT+"(.5)");await pg.wait_for_timeout(500)
    day=json.loads(await ev(pg,"JSON.stringify({t:ambTargets(),p:ambPool().map(x=>x[0])})"))
    await ev(pg,SETT+"(.98)");await pg.wait_for_timeout(800)
    night=json.loads(await ev(pg,"JSON.stringify({t:ambTargets(),p:ambPool().map(x=>x[0]),n:WLD.night})"))
    check(R,'outdoors by day you hear birds; at night crickets and the odd owl instead',('birds' in day['p']) and ('crickets' in night['p']) and ('owl' in night['p']) and ('birds' not in night['p']),[day,night])
    check(R,'the wind is a little stronger at night',night['t']['wind']>day['t']['wind'],[day['t'],night['t']])
    rn=json.loads(await ev(pg,"(()=>{WLD.kind='rain';WLD.wet=1;const t=ambTargets(),p=ambPool().map(x=>x[0]);return JSON.stringify({t,p})})()"))
    check(R,'heavy rain brings the sound of rain and, now and then, thunder',rn['t']['rain']>.9 and 'thunder' in rn['p'],rn)
    await ev(pg,SETT+"(.5)")
    lk=json.loads(await ev(pg,"(()=>{travel(10,95-39.5+1.5);const a=ambTargets().water;travel(-40,60);const b=ambTargets().water;return JSON.stringify([a,b])})()"))
    check(R,'standing by the lake you hear the water; away from it you do not',lk[0]>=.99 and lk[1]==0,lk)
    fo=json.loads(await ev(pg,"(()=>{const f=inter.find(e=>e.id==='forge'||e.id==='fire');travel(f.x+1.5,f.z+1.5);return JSON.stringify({f:ambTargets().fire,p:ambPool().map(x=>x[0]),id:f.id})})()"))
    check(R,'next to a forge or fire you hear it crackle',fo['f']==1 and 'crackle' in fo['p'],fo)
    tu=json.loads(await ev(pg,"(()=>{travel(-1040,-90);return JSON.stringify(ambTargets())})()"))
    check(R,'the Frostfell Tundra is windier than the valley',tu['wind']>day['t']['wind']+.2,[tu,day['t']])
    dg=json.loads(await ev(pg,"(()=>{const keep=[P.x,P.z];const e=inter.find(e=>e.id==='gate_out');travel(e.x,e.z-4);const r={dun:inDungeon(P.x),t:ambTargets(),p:ambPool().map(x=>x[0])};return JSON.stringify(r)})()"))
    check(R,'in a dungeon: a low rumble and dripping water, no wind outside or rain',dg['dun'] and dg['t']['rumble']==1 and dg['t']['rain']==0 and dg['t']['wind']<.1 and 'drip' in dg['p'],dg)
    rm=json.loads(await ev(pg,"(()=>{const b=BLDI.S03;travel(b.door.x-b.f[0]*2.5,b.door.z-b.f[1]*2.5);return JSON.stringify({room:myRoom(),t:ambTargets()})})()"))
    check(R,'indoors the wind drops and rain sounds muffled',rm['room']=='S03' and rm['t']['wind']<.1 and rm['t']['muffle']==1,rm)
    # ---------------- footsteps ----------------
    sf=json.loads(await ev(pg,"JSON.stringify([stepSurf(0,-11),stepSurf(-40,60),stepSurf(BLDI.S03.door.x-BLDI.S03.f[0]*2.5,BLDI.S03.door.z-BLDI.S03.f[1]*2.5),stepSurf(-1040,-90),stepSurf(-1000,0),stepSurf(inter.find(e=>e.id==='gate_out').x,0)])"))
    check(R,'footsteps sound different on stone, grass, wooden floors, snow and dirt',sf==['stone','grass','wood','snow','dirt','stone'],sf)
    await ev(pg,"travel(-40,60)");await pg.wait_for_timeout(500)
    await ev(pg,"window.__s0=AMB.steps;P.goto=makeGoto(-40,72,.3)")
    st=await until(pg,"AMB.steps-__s0>=4&&AMB.last==='grass'",30000)
    check(R,'walking plays a footstep every stride',st,await ev(pg,"[AMB.steps-__s0,AMB.last]"))
    # ---------------- music ----------------
    mu=json.loads(await ev(pg,"""(()=>{travel(-40,60);const n0=trackParams('meadow');const r={day:n0.bpm};"""+SETT+"""(.98);WLD.night=1;const n=trackParams('meadow');r.night=[n.bpm,!!n.night,n.dens<TRACKS.meadow.dens];r.arena=!!trackParams('arena').night;return JSON.stringify(r)})()"""))
    check(R,'at night the outdoor music plays slower and softer (not in the arena)',mu['night'][0]<mu['day'] and mu['night'][1] and mu['night'][2] and not mu['arena'],mu)
    await ev(pg,SETT+"(.5)")
    bo=json.loads(await ev(pg,"""(()=>{const m=mons.find(q=>q.d.boss&&!q.dead&&!q.off&&q.x>-400&&!inDungeon(q.x))||mons.find(q=>q.d.boss&&!q.dead&&!q.off);travel(m.x+6,m.z);const a=wantTrack();m.state='chase';const b=wantTrack(),c=inCombat();m.state='idle';m.hp=m.max;const d=wantTrack();return JSON.stringify({a,b,c,d,n:m.d.n})})()"""))
    check(R,'a boss fighting nearby takes over the music, and combat drums join in',bo['b']=='boss' and bo['a']!='boss' and bo['d']!='boss' and bo['c'] and TRACKS_OK(await ev(pg,"JSON.stringify(TRACKS.boss)")),bo)
    # ---------------- settings and the audio graph ----------------
    await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(500)
    sl=json.loads(await ev(pg,"(()=>{const a=$('#aua');if(!a)return 'null';const v0=AU.vol.a;a.value='0.3';a.dispatchEvent(new Event('input'));const v1=AU.vol.a;const saved=JSON.parse(localStorage.getItem('jtr-audio')).a;return JSON.stringify({v0,v1,saved})})()"))
    check(R,'Settings has an Ambience volume (default 60%), and it is remembered',sl!='null' and sl['v0']==.6 and sl['v1']==.3 and sl['saved']==.3,sl)
    await ev(pg,"closePanel()")
    await pg.mouse.click(683,500);await ev(pg,"auWake()");await pg.wait_for_timeout(800)
    au=json.loads(await ev(pg,"(()=>{const st=AU.ctx?AU.ctx.state:'none';if(st==='running')ambTick();return JSON.stringify({st,beds:Object.keys(AMB.b),amb:!!AU.amb,at:!!AU.at})})()"))
    ok=au['amb'] and (au['st']!='running' or (len(au['beds'])==5 and au['at']))
    check(R,'the ambience runs on its own channel with five sound beds',ok,au)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
def TRACKS_OK(js):
  t=json.loads(js);return t['bpm']>=110 and t.get('drums')==2
asyncio.run(main())
