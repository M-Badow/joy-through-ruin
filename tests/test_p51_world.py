# v0.14.2 Phase 8 part 3: the world - day and night, weather by region, water ripples, grass and flowers in the wind,
# monster flinch/lunge/breathing/collapse, boss telegraph warnings, and the settings to turn day/night and weather off.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
SETT="(t=>{const now=Date.now();SRVDT=Math.floor(now/1000/DAYLEN)*DAYLEN*1000+t*DAYLEN*1000-now})"
# move the clock to a moment inside a wet (k) or dry slot for region x, keeping it daytime
FINDW="((x,want)=>{const now=Date.now();for(let s=Math.floor(now/600000)+1;s<Math.floor(now/600000)+400;s++){const ms=s*600000+300000;if((weatherAt(x,ms).k>.99)===want){const dt=((ms/1000)%DAYLEN)/DAYLEN;if(dt>.35&&dt<.65){SRVDT=ms-now;return true}}}return false})"
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    await ev(pg,"S.tut='done';tutEl.hidden=true;travel(-40,60)")
    r={}
    await ev(pg,'OPT.wx=false')  # clear skies for the light check; rain hides stars by design
    for n,t in [('noon',.5),('dusk',.74),('night',.98)]:
      await ev(pg,SETT+f"({t})");await pg.wait_for_timeout(500)
      r[n]=json.loads(await ev(pg,"JSON.stringify({bg:scene.background.getHexString(),sun:+sun.intensity.toFixed(2),hemi:+hemi.intensity.toFixed(2),stars:WLD.stars.visible,moon:WLD.moon.visible,night:+WLD.night.toFixed(2),clock:$('#wclock').textContent,sunv:[SUNV.x|0,SUNV.y|0]})"))
    check(R,'midday is bright with no stars; the clock under the minimap says Day',r['noon']['sun']>.9 and not r['noon']['stars'] and r['noon']['clock'].startswith('Day 12:'),r['noon'])
    check(R,'dusk turns the sky warmer and dimmer, and the sun sits low',r['dusk']['clock'].startswith('Dusk') and r['dusk']['bg']!=r['noon']['bg'] and r['dusk']['sunv'][1]<r['noon']['sunv'][1],r['dusk'])
    check(R,'night is dark blue with stars and a moon, and dimmer light (but not black)',r['night']['night']>.9 and r['night']['stars'] and r['night']['moon'] and r['night']['sun']<.7*r['noon']['sun'] and r['night']['hemi']>.3 and r['night']['clock'].startswith('Night'),r['night'])
    await ev(pg,'OPT.wx=true')
    # everyone shares the clock: it comes from the server time
    s=json.loads(await ev(pg,"(()=>{const a=dayT();SRVDT+=DAYLEN*1000/4;const b=dayT();SRVDT-=DAYLEN*1000/4;return JSON.stringify({a,b})})()"))
    check(R,'the time of day follows the server clock (a quarter day later is a quarter turn on)',abs(((s['b']-s['a'])%1)-.25)<.01,s)
    # dungeons keep their own lighting
    await ev(pg,"travel(1400,8)");await pg.wait_for_timeout(600)
    d=json.loads(await ev(pg,"JSON.stringify({bg:scene.background.getHexString(),rain:WLD.rain.visible,snow:WLD.snow.visible,grass:WLD.grass.visible})"))
    check(R,'inside a dungeon the dungeon lighting stays, with no weather or grass',d['bg']=='1a1012' and not d['rain'] and not d['snow'] and not d['grass'],d)
    await ev(pg,"travel(-40,60)");await pg.wait_for_timeout(400)
    # weather
    ok=await ev(pg,FINDW+"(-40,true)");await pg.wait_for_timeout(600)
    w=json.loads(await ev(pg,"JSON.stringify({ok:"+("true" if ok else "false")+",kind:WLD.kind,wet:WLD.wet,rain:WLD.rain.visible,fog:scene.fog.far,clock:$('#wclock').textContent,uRain:WLD.wu.uRain.value,same:weatherAt(-40,Date.now()+SRVDT).k===weatherAt(-30,Date.now()+SRVDT).k})"))
    check(R,'in a rainy spell it rains in the valley: rain falls, the view shortens, the lake ripples more, the clock says Rain',ok and w['kind']=='rain' and w['wet']>.99 and w['rain'] and w['uRain']>.99 and 'Rain' in w['clock'] and w['fog']<150,w)
    yy=json.loads(await ev(pg,"(()=>{const a=WLD.rain.geometry.attributes.position.array[1];return new Promise(r=>setTimeout(()=>r(JSON.stringify({a,b:WLD.rain.geometry.attributes.position.array[1]})),400))})()"))
    check(R,'the rain actually falls',yy['a']!=yy['b'],yy)
    await ev(pg,"(()=>{const b=BLDI.S03;travel(b.x,b.z)})()");await pg.wait_for_timeout(500)
    ind=json.loads(await ev(pg,"JSON.stringify({room:!!roomOf(P.x,P.z),rain:WLD.rain.visible})"))
    check(R,'no rain falls indoors',ind['room'] and not ind['rain'],ind)
    sn=json.loads(await ev(pg,"(()=>{travel(-1000,-100);const now=Date.now();for(let s=Math.floor(now/600000)+1;s<Math.floor(now/600000)+400;s++){const ms=s*600000+300000;if(weatherAt(-1000,ms).k>.99){SRVDT=ms-now;break}}return new Promise(r=>setTimeout(()=>r(JSON.stringify({kind:WLD.kind,snow:WLD.snow.visible,rain:WLD.rain.visible})),600))})()"))
    check(R,'in the Outlands it snows instead',sn['kind']=='snow' and sn['snow'] and not sn['rain'],sn)
    await ev(pg,"travel(-40,60)");await ev(pg,FINDW+"(-40,false)");await pg.wait_for_timeout(500)
    dr=json.loads(await ev(pg,"JSON.stringify({wet:WLD.wet,rain:WLD.rain.visible})"))
    check(R,'between spells the weather is clear',dr['wet']==0 and not dr['rain'],dr)
    # options
    await ev(pg,FINDW+"(-40,true)");await ev(pg,SETT+"(.98)")
    await ev(pg,"OPT.dn=false;OPT.wx=false");await pg.wait_for_timeout(500)
    o=json.loads(await ev(pg,"JSON.stringify({t:dayT(),stars:WLD.stars.visible,rain:WLD.rain.visible,sun:sun.intensity})"))
    check(R,'turning off day/night keeps it daytime; turning off weather stops the rain',abs(o['t']-.45)<1e-6 and not o['stars'] and not o['rain'] and o['sun']>.9,o)
    await ev(pg,"OPT.dn=true;OPT.wx=true;"+SETT+"(.5)")
    gq=json.loads(await ev(pg,"(()=>{const r={};for(const q of ['low','medium','high']){OPT.gfx=q;gfxApply();r[q]=[WLD.grass.visible,WLD.grass.count,WLD.flowers.count]}OPT.gfx='auto';gfxApply();r.n=[WLD.gN,WLD.fN];return JSON.stringify(r)})()"))
    check(R,'grass and flowers follow the Graphics setting: none on Low, half on Medium, all on High',not gq['low'][0] and gq['low'][1]==0 and gq['medium'][1]==gq['n'][0]//2 and gq['high'][1]==gq['n'][0] and gq['high'][2]==gq['n'][1] and gq['n'][0]>100,gq)
    await ev(pg,"openPanel('settings')")
    st=await ev(pg,"!!document.querySelector('[data-opt=dn]')&&!!document.querySelector('[data-opt=wx]')");await ev(pg,"closePanel()")
    check(R,'Settings has switches for day/night and weather',st)
    # water and vegetation
    v=json.loads(await ev(pg,"""(()=>{const t0=WLD.wu.uT.value;const g=WLD.grass,m=new THREE.Matrix4(),p=new THREE.Vector3();let wet=0,town=0;for(let i=0;i<g.count;i++){g.getMatrixAt(i,m);p.setFromMatrixPosition(m);if(water(p.x,p.z))wet++;if(inTown(p.x,p.z))town++}
      return new Promise(r=>setTimeout(()=>r(JSON.stringify({g:g.count,f:WLD.flowers.count,wet,town,moved:WLD.wu.uT.value>t0,shader:!!g.material.onBeforeCompile})),300))})()"""))
    check(R,'thousands of grass tufts and hundreds of flowers, none in the water or the town streets',v['g']>=2000 and v['f']>=300 and v['wet']==0 and v['town']==0,v)
    check(R,'the wind and water clock moves (the grass sways and the lake ripples)',v['moved'] and v['shader'],v)
    # monsters
    m=json.loads(await ev(pg,"""(()=>{const m=mons.find(x=>!x.dead&&!x.d.boss&&!x.d.fly&&Math.hypot(x.x-P.x,x.z-P.z)<200);P.target=m;dealDmg(m,1);const hit=m.hitT;const c0=WLD.corpses.length;killMon(m);window.__cp=WLD.corpses[WLD.corpses.length-1];return JSON.stringify({hit,corpse:WLD.corpses.length-c0,vis:m.g.visible})})()"""))
    rot=await until(pg,"__cp.g.rotation.z>1.3",10000)   # the first frames after a kill can be slow in a software renderer
    cz=[rot]
    cn=0 if await until(pg,"!WLD.corpses.includes(__cp)",10000) else 1
    check(R,'a monster flinches when hit, and collapses when it dies (then the body is cleared)',m['hit']>0 and m['corpse']==1 and not m['vis'] and cz[0] and cn==0,[m,cz,cn])
    # boss telegraphs
    wn=json.loads(await ev(pg,"(()=>{tele(P.x,P.z,4,3,0);return new Promise(r=>setTimeout(()=>{const a=!$('#warnin').hidden;P.x+=8;setTimeout(()=>{r(JSON.stringify({a,b:!$('#warnin').hidden}))},300)},300))})()"))
    check(R,'standing in a marked boss area shows "Move out" until you step out',wn['a'] and not wn['b'],wn)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
