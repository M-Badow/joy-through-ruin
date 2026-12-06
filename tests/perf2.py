import asyncio
from playwright.async_api import async_playwright
from harness import *
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1280,720);await start(pg,'warrior')
    r=await ev(pg,"""(()=>{const dyn=new Set();mons.forEach(m=>dyn.add(m.g));BOTS.forEach(b=>dyn.add(b.g));for(const k in npcs)dyn.add(npcs[k].g);nodes.forEach(n=>dyn.add(n.g));inter.forEach(e=>e.g&&dyn.add(e.g));
     let direct=0,dynM=0,other=0,othG=0;for(const c of scene.children){let n=0;c.traverse(o=>{if(o.isMesh)n++});if(dyn.has(c))dynM+=n;else if(c.isMesh)direct++;else{other+=n;othG++}}
     const cnt={};scene.traverse(o=>{if(o.isMesh){const k=o.geometry.uuid.slice(0,4)+':'+(o.material.color?o.material.color.getHexString():'x');cnt[k]=(cnt[k]||0)+1}});
     return {direct,dynM,other,othG,nodes:nodes.reduce((a,n)=>{let c=0;n.g.traverse(o=>{if(o.isMesh)c++});return a+c},0),mons:mons.reduce((a,m)=>{let c=0;m.g.traverse(o=>{if(o.isMesh)c++});return a+c},0),distinct:Object.keys(cnt).length}})()""")
    print(r);await b.close()
asyncio.run(main())
