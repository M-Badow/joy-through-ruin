# v0.9.9: no bots, chat history, bridges meet the ground, closed town wall with gates, river water, farms off the river, roofs on the walls.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow()");await pg.wait_for_timeout(1500)
    # 1. bots
    check(R,'no computer-controlled players in the world or the chat',await ev(pg,"BOTS.length===0&&!document.body.innerText.includes('(bot)')"))
    check(R,'player count no longer mentions bots',await ev(pg,"!/bot/i.test($('#online').textContent)"),await ev(pg,"$('#online').textContent"))
    # 2. chat history
    await ev(pg,"for(let i=0;i<60;i++)msg('line '+i)");await pg.wait_for_timeout(200)
    st=json.loads(await ev(pg,"JSON.stringify({n:logEl.children.length,over:logEl.scrollHeight>logEl.clientHeight,atEnd:logEl.scrollHeight-logEl.scrollTop-logEl.clientHeight<4,pe:getComputedStyle(logEl).pointerEvents,ov:getComputedStyle(logEl).overflowY})"))
    check(R,'chat keeps older lines and shows the newest at the bottom',st['n']>=60 and st['over'] and st['atEnd'] and st['ov']=='auto' and st['pe']=='auto',st)
    box=await pg.locator('#log').bounding_box();print('top element:',await ev(pg,f"(()=>{{const e=document.elementFromPoint({box['x']+box['width']/2},{box['y']+box['height']/2});return e.id+' '+e.tagName+' '+(e.parentElement&&e.parentElement.id)}})()"))
    await pg.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
    d0=await ev(pg,"cam.dist");await pg.wait_for_timeout(400)
    for _ in range(3):
      await pg.mouse.wheel(0,-250);await pg.wait_for_timeout(350)
    top=await ev(pg,"logEl.scrollTop");d1=await ev(pg,"cam.dist")
    check(R,'the mouse wheel over the chat scrolls back through it (and does not zoom the camera)',top<await ev(pg,"logEl.scrollHeight-logEl.clientHeight-50") and d0==d1,[top,d0,d1])
    await pg.wait_for_timeout(500);top=await ev(pg,"logEl.scrollTop");await ev(pg,"msg('a new line arrives')");await pg.wait_for_timeout(200)
    t2=await ev(pg,"logEl.scrollTop")
    check(R,'reading older lines is not interrupted by a new message',abs(t2-top)<2,[top,t2])
    await pg.screenshot(path='p10_chat_scrolled.png',clip={'x':0,'y':768-260,'width':460,'height':260})
    check(R,'chat keeps up to 200 lines',await ev(pg,"(()=>{for(let i=0;i<300;i++)msg('x'+i);return logEl.children.length===200})()"))
    # 3. bridges
    br=json.loads(await ev(pg,"JSON.stringify(DECKS.filter(d=>d.yL!==undefined).map(d=>{const z=(d.z0+d.z1)/2;return {n:d.n,l:+(deckY(d,d.x0,z)-H(d.x0,z)).toFixed(2),r:+(deckY(d,d.x1,z)-H(d.x1,z)).toFixed(2),mid:+(deckY(d,(d.x0+d.x1)/2,z)+1.2).toFixed(2)}}))"))
    for d in br: check(R,f"{d['n']}: both ends of the deck meet the ground, and the middle stays above the water",abs(d['l'])<.12 and abs(d['r'])<.12 and d['mid']>.4,d)
    # 4. town wall
    gaps=json.loads(await ev(pg,"""(()=>{const g=.5,X0=-100,Z0=-80,NX=400,NZ=320,seen=new Uint8Array(NX*NZ),q=[],out=[];
      const id=(x,z)=>Math.round((z-Z0)/g)*NX+Math.round((x-X0)/g);
      const gateCell=(x,z)=>(Math.abs(Math.abs(x)-TWX)<1.5&&inGate(x<0?'W':'E',z))||(Math.abs(Math.abs(z)-TWZ)<1.5&&inGate(z<0?'N':'S',x));
      const push=(x,z)=>{if(x<X0||x>=X0+NX*g||z<Z0||z>=Z0+NZ*g)return;const k=id(x,z);if(seen[k])return;seen[k]=1;if(gateCell(x,z)||!walkable(x,z,.6))return;seen[k]=2;q.push(x,z);if(Math.abs(x)>TWX+5||Math.abs(z)>TWZ+5)out.push([x,z])};
      push(0,9);while(q.length){const z=q.pop(),x=q.pop();push(x+g,z);push(x-g,z);push(x,z+g);push(x,z-g)}return JSON.stringify(out.slice(0,10))})()"""))
    check(R,'the town wall is closed: with the gates shut, nobody can walk out of town',not gaps,gaps)
    gw=json.loads(await ev(pg,"JSON.stringify(GATES.map(([s,c])=>{const x=s==='W'?-TWX:s==='E'?TWX:c,z=s==='N'?-TWZ:s==='S'?TWZ:c;return [s,c,walkable(x,z,.6)]}))"))
    check(R,f'all {len(gw)} gates are open',all(g[2] for g in gw),gw)
    # walking through a gate and into the wall
    st=json.loads(await ev(pg,"""(()=>{const walk=(tx,tz)=>{for(let i=0;i<900;i++){const dx=tx-P.x,dz=tz-P.z,l=Math.hypot(dx,dz);if(l<.15)return true;tryMove(P,dx/l*Math.min(.12,l),dz/l*Math.min(.12,l),.6)}return false};
      P.x=-74;P.z=-16;const a=walk(-86,-16);P.x=-74;P.z=0;const c=walk(-86,0);return JSON.stringify({gate:a,wall:c,x:P.x})})()"""))
    check(R,'walking out through the west gate works; walking into the wall beside it does not',st['gate'] and not st['wall'] and st['x']>-80,st)
    # 5. river water faces up and covers the channel
    st=json.loads(await ev(pg,"""(()=>{let m=null;scene.traverse(o=>{if(o.isMesh&&o.geometry&&o.geometry.attributes.position&&o.geometry.attributes.position.count>300&&o.material&&o.material.transparent&&Math.abs(o.position.y)<.01&&Math.abs(o.geometry.attributes.position.array[1]+1.2)<.01)m=o});if(!m)return JSON.stringify({found:false});
      const g=m.geometry.clone();g.computeVertexNormals();const n=g.attributes.normal.array;let up=0,down=0;for(let i=1;i<n.length;i+=3)n[i]>0?up++:down++;return JSON.stringify({found:true,up,down,visible:m.visible})})()"""))
    check(R,'the river has a water surface facing up (visible from above)',st.get('found') and st['up']>0 and st['down']==0 and st['visible'],st)
    # 6. farms
    st=json.loads(await ev(pg,"""(()=>{const bad=[];for(const[n,x0,z0,w,d]of RG.F){if(!/bed/.test(n))continue;const x=x0+(FARMSHIFT[n]?FARMSHIFT[n][0]:0),z0s=z0+(FARMSHIFT[n]?FARMSHIFT[n][1]:0);for(let i=0;i<=10;i++)for(let j=0;j<=10;j++){const px=x-w/2+w*i/10,pz=z0s-d/2+d*j/10;for(let a=0;a<12;a++){const qx=px+Math.cos(a)*4,qz=pz+Math.sin(a)*4;if(water(qx,qz)){bad.push([n,x,z0]);i=j=99;break}}}}return JSON.stringify(bad)})()"""))
    check(R,'every crop and flax bed stays at least 4 m from the water',not st,st)
    st=json.loads(await ev(pg,"""(()=>{const bad=[];for(const[n,x0,z0,w,d]of RG.F){if(!/bed/.test(n))continue;const x=x0+(FARMSHIFT[n]?FARMSHIFT[n][0]:0),zz=z0+(FARMSHIFT[n]?FARMSHIFT[n][1]:0);for(const b of BLD)if(Math.abs(x-b.x)<(w+b.w)/2+.5&&Math.abs(zz-b.z)<(d+b.d)/2+.5)bad.push([n,b.id])}return JSON.stringify(bad)})()"""))
    check(R,'moved beds do not overlap any building',not st,st)
    # 7. roofs
    st=json.loads(await ev(pg,"""(()=>{const bad=[];for(const f of BFX){const b=f.b;if(b.col==='tower')continue;const bb=new THREE.Box3();(f.farR||f.roof).updateMatrixWorld(true);bb.setFromObject(f.farR||f.roof);
      const ox=(bb.max.x-bb.min.x)-b.w,oz=(bb.max.z-bb.min.z)-b.d,cx=(bb.max.x+bb.min.x)/2-b.x,cz=(bb.max.z+bb.min.z)/2-b.z,base=bb.min.y-(b.base+b.WH);
      if(Math.abs(ox-.9)>.15||Math.abs(oz-.9)>.15||Math.abs(cx)>.05||Math.abs(cz)>.05||Math.abs(base)>.2)bad.push([b.id,+ox.toFixed(2),+oz.toFixed(2),+cx.toFixed(2),+cz.toFixed(2),+base.toFixed(2)])}return JSON.stringify(bad)})()"""))
    check(R,'every roof is centred on its building, overhangs each wall by 45 cm and sits on top of the walls',not st,st[:6])
    st=await ev(pg,"(()=>{const g=hipRoof(8,5,2);const n=g.attributes.normal.array;let up=0;for(let i=1;i<n.length;i+=3)if(n[i]>0)up++;return up===18})()")
    check(R,'roof faces point outward (lit and visible from above)',st)
    # screenshots
    for nm,js in [('p10_bridge',"P.x=24;P.z=4;cam.yaw=-.4;cam.pitch=.5;cam.dist=14"),('p10_roofs',"P.x=8;P.z=-14;cam.yaw=.3;cam.pitch=.6;cam.dist=24"),('p10_wall_gate',"P.x=-66;P.z=-16;cam.yaw=-1.5;cam.pitch=.6;cam.dist=26"),('p10_farms',"P.x=40;P.z=32;cam.yaw=.4;cam.pitch=.7;cam.dist=20")]:
      await ev(pg,js);await pg.wait_for_timeout(900);await pg.screenshot(path=nm+'.png')
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
