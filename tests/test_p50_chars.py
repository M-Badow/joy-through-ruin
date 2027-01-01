# v0.14.1 Phase 8 part 2: characters - proportions with knees and elbows, faces, hairstyles and beards (creator and a
# barber in Settings), visible armour by type, and animations for walking, gathering, crafting, casting, bows and riding.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    await ev(pg,"S.tut='done';tutEl.hidden=true")
    f=json.loads(await ev(pg,"""(()=>{const u=PF.userData;PF.updateMatrixWorld(true);const hp=new THREE.Vector3();u.hand.getWorldPosition(hp);
      return JSON.stringify({keys:['kneeL','kneeR','elbL','elbR','head','hair','skirt','paulL','body'].every(k=>!!u[k]),hand:+(hp.y-PF.position.y).toFixed(2),inElbow:u.hand.parent===u.elbR,
       face:u.head.children.length,npcKnee:!!npcs.maren.g.userData.kneeL})})()"""))
    check(R,'characters have knees, elbows, a head with a face, hair and armour slots; NPCs share the body',f['keys'] and f['inElbow'] and f['npcKnee'] and f['face']>=1,f)
    check(R,'the weapon hand sits where it did before (about 1 m up at rest)',0.85<f['hand']<1.1,f)
    # looks
    l=json.loads(await ev(pg,"JSON.stringify({hs:HSTY.length,bd:BEARDS.length,rt:lkStr(lkParse('12344')),old:lkParse('11001').b,oldTrue:lookOf('warrior',{h:1,b:true}).beard,s:lkStr({s:1,h:2,p:0,y:7,b:4})})"))
    check(R,'8 hairstyles and 5 beard styles; looks survive the save and network format, and older saves keep their beard',l['hs']==8 and l['bd']==5 and l['rt']=='12344' and l['old']==1 and l['oldTrue']==1 and l['s']=='12074',l)
    cr=await ev(pg,"(()=>{const o=$('#o_y'),q=$('#o_b');return !o||!q?'none':o.children.length+'/'+q.children.length})()")
    await ev(pg,"openPanel('settings')")
    has=await ev(pg,"$('#pc').innerHTML.includes('Appearance')&&document.querySelectorAll('[data-act=look][data-k=y]').length===8")
    await pg.click('[data-act="look"][data-k="y"][data-v="6"]');await pg.click('[data-act="look"][data-k="b"][data-v="3"]');await pg.wait_for_timeout(200)
    bb=json.loads(await ev(pg,"JSON.stringify({look:S.look,saved:JSON.parse(localStorage.getItem(KEY)).look,on:document.querySelector('[data-act=look][data-k=y][data-v=\"6\"]').classList.contains('on')})"))
    check(R,'the Appearance section in Settings changes hairstyle and beard, rebuilds your character and saves it',has and bb['look']['y']==6 and bb['look']['b']==3 and bb['saved']['y']==6 and bb['on'],[cr,bb])
    await ev(pg,"closePanel()")
    # armour by type
    a=json.loads(await ev(pg,"""(()=>{const k=['iron_chest','leather_vest','fox_vest','silk_robe','linen_hood','leather_cowl','iron_helm'].map(armKind);const u=PF.userData;
      S.eq.body='iron_chest';S.eq.head='iron_helm';updateLook();const plate={paul:u.paulL.children.length,skirt:u.skirt.children.length,hair:u.hair.visible,helm:u.helm.children.length,metal:u.torso.material.metalness};
      S.eq.body='silk_robe';S.eq.head='silk_hood';updateLook();const cloth={paul:u.paulL.children.length,skirt:u.skirt.children.length,hair:u.hair.visible};
      S.eq.body='leather_vest';S.eq.head='leather_cowl';updateLook();const lea={paul:u.paulL.children.length,skirt:u.skirt.children.length,hair:u.hair.visible};
      S.eq.body='';S.eq.head='';updateLook();return JSON.stringify({k,plate,cloth,lea,bare:{paul:u.paulL.children.length,hair:u.hair.visible}})})()"""))
    check(R,'armour is recognised as plate, leather or cloth',a['k']==['plate','leather','leather','cloth','cloth','leather','plate'],a['k'])
    check(R,'plate shows pauldrons and a helm with a nose guard that hides the hair',a['plate']['paul']==1 and a['plate']['skirt']==0 and not a['plate']['hair'] and a['plate']['helm']>=2 and a['plate']['metal']>.4,a['plate'])
    check(R,'robes show a skirt and a hood; leather shows light pauldrons and a cap that keeps the hair; nothing worn shows nothing',a['cloth']['skirt']==1 and a['cloth']['paul']==0 and not a['cloth']['hair'] and a['lea']['paul']==1 and a['lea']['hair'] and a['bare']['paul']==0 and a['bare']['hair'],a)
    # other players dress the same way
    m=json.loads(await ev(pg,"""(()=>{const r={x:P.x+3,z:P.z,face:0};mpModel(r,{c:'mage',w:'pine_staff',h:'silk_hood',b:'silk_robe',o:'',lk:'12370'});const u=r.u,res={skirt:u.skirt.children.length,hair:u.hair.visible};scene.remove(r.g);unpick(r);return JSON.stringify(res)})()"""))
    check(R,'other players show the same armour (a robed mage in a hood)',m['skirt']==1 and not m['hair'],m)
    # animation
    an=json.loads(await ev(pg,"""(()=>{const u=PF.userData,g=o=>{poseFig(u,o);return{lL:+u.legL.rotation.x.toFixed(2),kL:+u.kneeL.rotation.x.toFixed(2),kR:+u.kneeR.rotation.x.toFixed(2),aL:+u.armL.rotation.x.toFixed(2),aR:+u.armR.rotation.x.toFixed(2),eR:+u.elbR.rotation.x.toFixed(2),by:+u.body.position.y.toFixed(2),tw:+u.body.rotation.y.toFixed(2)}};
      const r={walk1:g({ph:-Math.PI/2,mv:1}),walk2:g({ph:Math.PI/2,mv:1}),run:g({ph:Math.PI/2,mv:1,run:1}),idle0:g({t:0}),idle1:g({t:Math.PI/3.6}),chop:g({gat:'woodcutting',t:.6}),pick:g({gat:'herbalism',t:.3}),fish:g({gat:'fishing',t:1}),
       craft:g({craft:1,t:.11}),cast:g({sw:.175,kind:'cast'}),bow:g({sw:.175,kind:'bow'}),melee:g({sw:.175,kind:'melee'}),jump:g({jump:1}),ride:g({mount:1})};r.ts=[u.torso.scale.y,u.ts];poseFig(u,{});return JSON.stringify(r)})()"""))
    check(R,'walking bends the trailing knee and swaps legs each step; running swings wider',an['walk1']['kL']>.8 and an['walk2']['kR']>.8 and an['walk1']['lL']*an['walk2']['lL']<0 and abs(an['run']['lL'])>abs(an['walk2']['lL']),[an['walk1'],an['walk2'],an['run']])
    check(R,'standing still breathes (the chest rises and falls)',an['idle0']['aL']!=an['idle1']['aL'],[an['idle0'],an['idle1']])
    check(R,'gathering has its own poses: chopping overhead, fishing with arms forward, kneeling to pick',an['chop']['aR']<-.5 and -1.1<an['fish']['aR']<-.8 and an['pick']['by']<-.3 and an['pick']['kL']>1.5,[an['chop'],an['fish'],an['pick']])
    check(R,'crafting hammers, casters raise both hands, archers draw the bow, melee swings twist the body',an['craft']['eR']<-.8 and an['cast']['aL']<-1.4 and an['cast']['aR']<-1.4 and an['bow']['aL']<-1.5 and an['bow']['eR']<-1.5 and an['melee']['tw']>.3,[an['craft'],an['cast'],an['bow'],an['melee']])
    check(R,'jumping tucks the knees, riding sits',an['jump']['kL']>1.2 and an['ride']['lL']<-1.3 and an['ride']['kL']>1,[an['jump'],an['ride']])
    c=json.loads(await ev(pg,"(()=>{const r=RECIPES.find(x=>x.st==='forge');craft(r.id,1);return JSON.stringify({t:P.craftT})})()"))
    check(R,'crafting at a station starts the hammering animation',c['t']>1,c)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
