# 20-minute single-player soak: travels, fights, opens panels, saves; samples JS heap, objects and errors each minute.
import asyncio,sys,json,time
from playwright.async_api import async_playwright
from harness import *
MIN=int(sys.argv[1]) if len(sys.argv)>1 else 20
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1280,720);await start(pg,'mage');await ev(pg,"S.tut='done';tutShow();S.cx.mage=XPT[40]")
    spots=[(0,6),(-80,-60),(10,70),(600,8),(-1000,-100),(1200,6),(30,30)];t0=time.time();rows=[];k=0
    while time.time()-t0<MIN*60:
      x,z=spots[k%len(spots)];k+=1
      await ev(pg,f"travel({x},{z})")
      for _ in range(8):
        await ev(pg,"(()=>{const m=mons.filter(m=>!m.dead&&!m.off&&Math.hypot(m.x-P.x,m.z-P.z)<40)[0];if(m){P.target=m;m.hp=Math.max(1,m.hp-m.max*.4);if(m.hp<=1)killMon(m)}P.hp=maxHP()})()")
        await ev(pg,["openPanel('quests')","openPanel('map')","openPanel('hero')","openPanel('ach')","openPanel('skills')","closePanel()"][_%6])
        await pg.wait_for_timeout(1200)
      await ev(pg,"save()")
      if time.time()-t0>=len(rows)*60:
        r=await ev(pg,"({heap:Math.round(performance.memory.usedJSHeapSize/1e6),mons:mons.length,objs:(()=>{let n=0;scene.traverse(()=>n++);return n})(),geos:renderer.info.memory.geometries,anim:anim.length,inter:inter.length})")
        r['min']=round((time.time()-t0)/60,1);r['errs']=len(pg.errs);rows.append(r);print(json.dumps(r),flush=True)
    await b.close()
  a,z=rows[1],rows[-1]
  print(json.dumps({'minutes':MIN,'heapStart':a['heap'],'heapEnd':z['heap'],'objsStart':a['objs'],'objsEnd':z['objs'],'geosStart':a['geos'],'geosEnd':z['geos'],'errors':z['errs'],'errSample':pg.errs[:3]}))
asyncio.run(main())
