# v0.9.7 Ashford rebuild: every building can be walked into and out of, walls are solid,
# every indoor station works from inside and never through a wall.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
WALK="""(()=>{
 const out=[];P.mount=null;
 // walk the player with the real collision code, in small steps, toward a point
 const walk=(tx,tz,max=400)=>{for(let i=0;i<max;i++){const dx=tx-P.x,dz=tz-P.z,l=Math.hypot(dx,dz);if(l<.15)return true;const s=Math.min(.12,l);tryMove(P,dx/l*s,dz/l*s,.6);pushOut(P,.6)}return Math.hypot(tx-P.x,tz-P.z)<.3};
 for(const b of BLD){
  const f=b.f,o={x:b.door.x+f[0]*2.4,z:b.door.z+f[1]*2.4},i={x:b.door.x-f[0]*2.2,z:b.door.z-f[1]*2.2};
  const r={id:b.id,n:b.n};
  P.x=o.x;P.z=o.z;r.startOk=walkable(o.x,o.z,.6)&&!roomOf(o.x,o.z);
  walk(b.door.x+f[0]*.9,b.door.z+f[1]*.9);r.atDoor=Math.hypot(P.x-b.door.x,P.z-b.door.z)<1.1;
  walk(i.x,i.z);r.inside=roomOf(P.x,P.z)===b;
  // reach the far corners of the floor (furniture is walked around, not through)
  const back={x:b.x-f[0]*(b.d/2-1.4)*Math.abs(f[1])-f[0]*(b.w/2-1.4)*Math.abs(f[0]),z:b.z-f[1]*(b.d/2-1.4)*Math.abs(f[1])-f[1]*(b.w/2-1.4)*Math.abs(f[0])};
  r.floorY=Math.abs(gy(P.x,P.z)-b.base)<.35;
  walk(b.door.x+f[0]*.9,b.door.z+f[1]*.9);walk(o.x,o.z);r.out=!roomOf(P.x,P.z)&&Math.hypot(P.x-o.x,P.z-o.z)<.5;
  // walls are solid: walking at the middle of each other wall from outside never gets in
  const sides=b.id==='H07'&&S.house<2?[]:[[1,0],[-1,0],[0,1],[0,-1]].filter(s=>!(s[0]===f[0]&&s[1]===f[1]));r.solid=true;
  for(const s of sides){const ex=b.x+s[0]*(b.w/2+2.5),ez=b.z+s[1]*(b.d/2+2.5);if(!walkable(ex,ez,.6))continue;P.x=ex;P.z=ez;walk(b.x,b.z,200);if(roomOf(P.x,P.z)===b)r.solid=false}
  out.push(r)}
 return JSON.stringify(out)})()"""
REACH="""(()=>{const g=.5,X0=-163,Z0=-145,NX=652,NZ=580,seen=new Uint8Array(NX*NZ),q=[];
 const id=(x,z)=>Math.round((z-Z0)/g)*NX+Math.round((x-X0)/g);const push=(x,z)=>{if(x<X0||x>=X0+NX*g||z<Z0||z>=Z0+NZ*g)return;const k=id(x,z);if(seen[k])return;seen[k]=1;if(!walkable(x,z,.6))return;seen[k]=2;q.push(x,z)};
 push(0,9);push(10,86);while(q.length){const z=q.pop(),x=q.pop();push(x+g,z);push(x-g,z);push(x,z+g);push(x,z-g)}
 const ok=(x,z)=>{for(let a=-1;a<=1;a++)for(let c=-1;c<=1;c++)if(seen[id(x+a*g,z+c*g)]===2)return true;return false};
 const near=(x,z,r)=>{for(let a=-r;a<=r;a+=g)for(let c=-r;c<=r;c+=g)if(a*a+c*c<=r*r&&seen[id(x+a,z+c)]===2)return true;return false};
 window.__OK=ok;window.__RX={nodes:nodes.filter(n=>n.x>-400&&n.x<400&&!inDungeon(n.x)&&!near(n.x,n.z,(n.r||2.2)+.2)).map(n=>[n.type||n.id,+n.x.toFixed(1),+n.z.toFixed(1)]),
  mons:mons.filter(m=>m.x>-400&&m.x<400&&!inDungeon(m.x)&&!near(m.x,m.z,3)).map(m=>[m.type,+m.x.toFixed(1),+m.z.toFixed(1)]),
  qobj:Object.entries(QOBJ).filter(([k,o])=>o.x>-400&&o.x<400&&!near(o.x,o.z,(o.r||2.5))).map(([k,o])=>[k,o.x,o.z]),
  nodeCount:nodes.filter(n=>n.x>-400&&n.x<400&&!inDungeon(n.x)).length};
 return JSON.stringify(BLD.map(b=>[b.id,ok(b.door.x+b.f[0]*.8,b.door.z+b.f[1]*.8),ok(b.door.x-b.f[0]*1.5,b.door.z-b.f[1]*1.5)]).concat(inter.filter(e=>e.bld).map(e=>[e.bld+':'+e.id,true,(()=>{const b=BLDI[e.bld];const dx=b.x-e.x,dz=b.z-e.z,l=Math.hypot(dx,dz)||1;for(let k=1;k<=e.r;k+=.25)if(ok(e.x+dx/l*k,e.z+dz/l*k))return true;return false})()])))})()"""
STN="""(()=>{
 const out=[];
 for(const e of inter){if(!e.bld)continue;const b=BLDI[e.bld];
  // stand inside, 1.6 m from the station toward the middle of the room
  const dx=b.x-e.x,dz=b.z-e.z,l=Math.hypot(dx,dz)||1;let sx=e.x+dx/l*1.6,sz=e.z+dz/l*1.6;
  P.x=sx;P.z=sz;const inRoom=roomOf(P.x,P.z)===b;
  const use=canUse(e)&&Math.hypot(P.x-e.x,P.z-e.z)<=e.r;
  // the same distance, but on the other side of the nearest wall
  const wx=[[b.x0-1.2,e.z],[b.x1+1.2,e.z],[e.x,b.z0-1.2],[e.x,b.z1+1.2]].sort((a,c)=>Math.hypot(a[0]-e.x,a[1]-e.z)-Math.hypot(c[0]-e.x,c[1]-e.z))[0];
  P.x=wx[0];P.z=wx[1];const through=canUse(e);
  const dDoor=Math.hypot(e.x-b.door.x,e.z-b.door.z);
  out.push({id:e.id,name:e.name,b:b.id,inRoom,use,through,dDoor:+dDoor.toFixed(1)})}
 return JSON.stringify(out)})()"""
NEED={'W01':['forge'],'W02':['eng'],'W03':['jewel'],'W04':['bench'],'W05':['loom'],'W06':['lab'],'L05':['altar'],'S03':['fire'],'S02':['bank'],'S01':['stall'],'L06':['board','guilddesk'],'S04':['stablemaster']}
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow&&tutShow()")
    W=json.loads(await ev(pg,WALK));json.dump(W,open('/tmp/p8_walk.json','w'),indent=1)
    check(R,'35 buildings exist',len(W)==35,len(W))
    for r in W:
      ok=r['startOk'] and r['atDoor'] and r['inside'] and r['out'] and r['solid'] and r['floorY']
      check(R,f"{r['id']} {r['n']}: outside → door → inside → out, solid walls, level floor",ok,{k:v for k,v in r.items() if v is False})
    await ev(pg,"S.flags.grove=1;S.flags.island=1")
    RC=json.loads(await ev(pg,REACH))
    for i,a,c in RC: check(R,f"{i}: reachable on foot from the arrival point (door and inside)",a and c,[a,c])
    RX=await ev(pg,"JSON.stringify(window.__RX)");RX=json.loads(RX);print('overworld nodes:',RX['nodeCount'])
    check(R,'every gathering node in the region can be reached on foot',not RX['nodes'],RX['nodes'][:8])
    check(R,'every monster spawn can be reached on foot',not RX['mons'],RX['mons'][:8])
    check(R,'every quest object can be reached on foot',not RX['qobj'],RX['qobj'])
    check(R,'no monster spawns inside town',await ev(pg,"mons.filter(m=>m.x>-400&&m.x<400&&!inDungeon(m.x)&&inTown(m.x,m.z)).length===0"))
    # ferry both ways, and walking across all three bridges with the real collision code
    fr=await ev(pg,"""(()=>{const o=inter.find(e=>e.id==='boat_out'),k=inter.find(e=>e.id==='boat_back');P.x=o.x-1.5;P.z=o.z;o.act();const a=[P.x,P.z,walkable(P.x,P.z,.6),zoneOf(P.x,P.z)];P.x=k.x-1.5;P.z=k.z;k.act();const c=[P.x,P.z,walkable(P.x,P.z,.6)];return JSON.stringify({a,c})})()""")
    fr=json.loads(fr);check(R,'ferry to Glimmer Isle lands on solid ground',fr['a'][2] and 'Glimmer' in fr['a'][3],fr);check(R,'return boat lands on Wren’s jetty',fr['c'][2],fr)
    br=json.loads(await ev(pg,"""(()=>{const walk=(tx,tz)=>{for(let i=0;i<600;i++){const dx=tx-P.x,dz=tz-P.z,l=Math.hypot(dx,dz);if(l<.15)return true;tryMove(P,dx/l*Math.min(.12,l),dz/l*Math.min(.12,l),.6)}return false};
     return JSON.stringify(RG.BR.map(r=>{const [id,n,x,z,w,d]=r;const along=w>=d?[1,0]:[0,1],L=Math.max(w,d)/2-.3;P.x=x-along[0]*L;P.z=z-along[1]*L;const ok=walk(x+along[0]*L,z+along[1]*L)&&walk(x-along[0]*L,z-along[1]*L);const ends=window.__OK(x-along[0]*(L+.6),z-along[1]*(L+.6))&&window.__OK(x+along[0]*(L+.6),z+along[1]*(L+.6));return [id,ok&&ends,!!(onDeck(x,z))]}))})()"""))
    for i,ok,deck in br: check(R,f"bridge {i}: both banks reachable from town, deck walked end to end over the water",ok and deck,[ok,deck])
    # the player house can be entered at every construction stage
    for st in range(5):
      await ev(pg,f"S.house={st};updateHouse()");W2=json.loads(await ev(pg,WALK.replace('for(const b of BLD)','for(const b of [BLDI.H07])')))[0]
      check(R,f"player house, stage {st}: walk in and out",W2['inside'] and W2['out'] and W2['atDoor'],W2)
    await ev(pg,"S.house=0;updateHouse()")
    S=json.loads(await ev(pg,STN));json.dump(S,open('/tmp/p8_stn.json','w'),indent=1)
    ids={(s['b'],s['id']) for s in S}
    for bid,need in NEED.items():
      for n in need: check(R,f"{bid} has the {n} station indoors",(bid,n) in ids)
    for s in S:
      check(R,f"{s['b']} {s['name']}: usable from inside, not through the wall, clear of the door",s['inRoom'] and s['use'] and not s['through'] and s['dDoor']>=2.0,s)
    outdoor=await ev(pg,"inter.filter(e=>['bank','fire','board','forge','bench','stall','lab','loom','jewel','altar','eng'].includes(e.id)&&!e.bld).map(e=>e.id)")
    check(R,'no duplicate crafting stations, bank or board left outdoors',not outdoor,outdoor)
    # opening the services from inside
    for bid,eid,js in [('S02','bank',0),('W01','forge',0),('W02','eng',0),('W03','jewel',0),('W04','bench',0),('W05','loom',0),('W06','lab',0),('L05','altar',0),('S03','fire',0),('S01','stall',0),('L06','board',0),('L06','guilddesk',0),('S04','stablemaster',0),('H07','house',0)]:
      await ev(pg,f"(()=>{{closePanel();const e=inter.find(e=>e.id==='{eid}'&&e.bld==='{bid}');const b=BLDI['{bid}'];const dx=b.x-e.x,dz=b.z-e.z,l=Math.hypot(dx,dz);P.x=e.x+dx/l*1.6;P.z=e.z+dz/l*1.6}})()")
      await pg.wait_for_timeout(250);await pg.keyboard.press('e');await pg.wait_for_timeout(400)
      check(R,f"pressing E inside {bid} opens the {eid}",await ev(pg,"!!panelKind"),await ev(pg,"String(panelKind)+' near='+(near&&near.id)"))
      await pg.keyboard.press('Escape')
    check(R,'bank is reachable only from inside the bank',await ev(pg,"(()=>{const e=BANKE;const b=BLDI.S02;P.x=e.x+(b.x-e.x)*.4;P.z=e.z+(b.z-e.z)*.4;const a=nearBank();P.x=b.x0-1.2;P.z=e.z;return a&&!nearBank()})()"))
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
