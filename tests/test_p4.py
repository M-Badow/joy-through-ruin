import asyncio,sys
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1280,720);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow()");await pg.wait_for_timeout(1500)
    calls=await ev(pg,"PERF.calls");check(R,'Ashford draw calls below the v0.9.5 baseline (404)',calls<330,calls)
    # clicking a villager (merged meshes) still opens the conversation
    await ev(pg,"P.x=-3;P.z=13.2;P.face=Math.PI;cam.yaw=0;cam.pitch=.4;cam.dist=8");await pg.wait_for_timeout(800)
    xy=await ev(pg,"(()=>{const n=npcs.maren;const v=new THREE.Vector3(n.x,gy(n.x,n.z)+1.4,n.z).project(camera);return[(v.x+1)/2*innerWidth,(1-v.y)/2*innerHeight]})()")
    await pg.mouse.click(xy[0],xy[1]);await pg.wait_for_timeout(600)
    check(R,'clicking a villager still starts a conversation',await ev(pg,"!!DLG"));await ev(pg,"closeDlg()")
    # clicking a crafting station (merged) still opens it
    await ev(pg,"P.x=-10;P.z=-2.8;cam.yaw=0;cam.pitch=.5;cam.dist=8");await pg.wait_for_timeout(800)
    xy=await ev(pg,"(()=>{const v=new THREE.Vector3(-10,gy(-10,-6)+1,-6).project(camera);return[(v.x+1)/2*innerWidth,(1-v.y)/2*innerHeight]})()")
    await pg.mouse.click(xy[0],xy[1]);await pg.wait_for_timeout(600)
    check(R,'clicking the forge still opens crafting',await ev(pg,"panelKind")=='craft');await ev(pg,"closePanel()")
    # trees still deplete and regrow
    r=await ev(pg,"(()=>{const n=nodes.find(n=>n.parts&&n.parts.crown);depleteNode(n);const a=!n.parts.crown.visible&&n.parts.stump.visible;restoreNode(n);return a&&n.parts.crown.visible})()")
    check(R,'trees still disappear when chopped and grow back',r)
    # story visible in the world
    lit0=await ev(pg,"SHRINE.light.intensity");await ev(pg,"S.q.q1={st:'done',step:8,p:0};storyWorld()")
    check(R,'shrine flame brightens after Cold Hearths',await ev(pg,"SHRINE.light.intensity")>lit0)
    check(R,'Hollow seal visible until the gate is opened',await ev(pg,"hollowSeal.visible"));await ev(pg,"S.flags.hollow=1;storyWorld()");check(R,'Hollow seal gone once opened',not await ev(pg,"hollowSeal.visible"))
    await ev(pg,"S.q.q3={st:'done',step:11,p:0};storyWorld()");check(R,'Wren’s lantern hangs on the crystal tree after The Drowned Lantern',await ev(pg,"isleLamp.visible"))
    await ev(pg,"OPT.perf=true");await pg.wait_for_timeout(2600);check(R,'performance overlay shows',await pg.is_visible('#perf'))
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
