"""Measures sustained damage per second for each class against a training dummy (60 s of game time, simulated)."""
import asyncio,json,sys
from playwright.async_api import async_playwright
from harness import *
SIM=r"""(L,SP)=>{const W={10:{warrior:'iron_sword',mage:'oak_staff',ranger:'oak_bow',priest:'iron_mace',assassin:'iron_dagger',necromancer:'oak_staff'},
 30:{warrior:'emberfall_blade',mage:'emberfall_staff',ranger:'emberfall_bow',priest:'emberfall_mace',assassin:'emberfall_dagger',necromancer:'emberfall_staff'},
 55:{warrior:'adamant_sword',mage:'charwood_staff',ranger:'charwood_bow',priest:'adamant_mace',assassin:'adamant_dagger',necromancer:'charwood_staff'}};
 const SKIP=['Blink','Disengage','Vanish','Shield Wall','Divine Shield','Heal','Charge','Shadowstep'],out={};
 const realRandom=Math.random;let seed=1;Math.random=()=>{seed=(seed*16807)%2147483647;return seed/2147483647};
 for(const cls of Object.keys(CLASSES)){S.cls=cls;S.spec[cls]=SP===null?'':SPECS[cls][SP][0];S.tal[cls]=[];S.cx[cls]=XPT[L];for(const k in S.sx)S.sx[k]=XPT[L];S.eq.weapon=ITEMS[W[L][cls]]?W[L][cls]:CLASSES[cls].starter;S.ench={};
  const d=spawnMonster('slime',P.x+(CL().melee?1.5:6),P.z,{});d.max=d.hp=1e9;d.stun=1e9;d.root=1e9;d.d=Object.assign({},d.d,{n:'Dummy',xp:0});
  P.target=d;P.attacking=true;P.res=cls==='warrior'?0:100;P.cds=[0,0,0,0];P.gcd=0;P.autoT=0;P.stealth=0;P.might=0;P.moving=false;P.dead=false;P.hp=maxHP();
  removeMinion&&removeMinion();const dt=.05;let t=0,heal=0;
  while(t<60){updateStats(dt);autoAttack(dt);for(let i=3;i>=0;i--){const a=ABIL[cls][i];if(SKIP.includes(a.n))continue;if(P.cds[i]<=0&&P.res>=a.cost&&P.gcd<=0){useAbility(i);break}}
   updateFX(dt);tickDots(d,dt);if(typeof minion!=='undefined'&&minion)updateMinion(dt);d.stun=1e9;d.x=d.sx;d.z=d.sz;t+=dt}
  const dmg=1e9-d.hp;out[cls]={dps:Math.round(dmg/60),wpn:S.eq.weapon,spec:S.spec[cls]};d.dead=true;d.g.visible=false;scene.remove(d.g);mons.splice(mons.indexOf(d),1);P.target=null}
 Math.random=realRandom;return out}"""
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,800,600);await start(pg,'warrior');await ev(pg,"S.tut='done';travel(40,40)")
    res={}
    import sys as _s
    specs=[None,0,1] if '--specs' in _s.argv else [None]
    for SP in specs:
     for L in ([30] if SP is not None else [10,30,55]):
      r=await pg.evaluate("a=>window.__ev('('+%s+')')(a[0],a[1])"%json.dumps(SIM),[L,SP]);res[f'{L}-{SP}']=r
      avg=sum(v['dps'] for v in r.values())/6
      print(f"level {L} spec {SP}: "+', '.join(f"{c}{('/'+v['spec']) if v['spec'] else ''} {v['dps']} ({v['dps']/avg*100:.0f}%)" for c,v in r.items()))
    json.dump(res,open('balance.json','w'))
    print(pg.errs[:3]);await b.close()
asyncio.run(main())
