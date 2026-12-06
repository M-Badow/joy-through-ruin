import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
async def main():
  build();serve()
  async with async_playwright() as p:
    W,H,MOB=(390,844,True) if 'phone' in sys.argv else (1280,720,False)
    b,ctx,pg=await page(p,W,H,mobile=MOB);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow()" + (";OPT.gfx='low';gfxApply()" if 'low' in sys.argv else ''))
    await pg.wait_for_timeout(1500)
    for spot in [("Ashford",0,6),("Forest",-80,-60),("Lake",10,70),("Outlands",-1000,-100),("Kaela camp",-1000,-112),("Cinder Hollow",600,8),("Rimeheart Caves",1200,6)]:
      await ev(pg,f"travel({spot[1]},{spot[2]})");await pg.wait_for_timeout(1500)
      r=await ev(pg,"""(()=>{const t0=performance.now();let f=0;return new Promise(res=>{function k(){f++;if(performance.now()-t0<3000)requestAnimationFrame(k);else res({fps:Math.round(f/3),calls:PERF.calls,tris:PERF.tris,geos:renderer.info.memory.geometries,tex:renderer.info.memory.textures,objs:(()=>{let n=0;scene.traverse(()=>n++);return n})(),meshes:(()=>{let n=0;scene.traverse(o=>{if(o.isMesh)n++});return n})(),heap:Math.round((performance.memory||{}).usedJSHeapSize/1e6)})}requestAnimationFrame(k)})})()""")
      print(spot[0],r)
    await b.close()
asyncio.run(main())
