# v0.12.8 Phase 6 part 9: the Cinder Fields battleground, offline parts. The Battlemaster needs the online world; a match
# start puts you in your team's camp; brazier colours and the score banner follow the world server; only players of the
# other team can be attacked there; falling sends you back to your camp; the end of a match pays marks, gold and
# experience; achievements, items and recipes.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    o=json.loads(await ev(pg,"""(()=>{S.cx.warrior=XPT[30];LOGH.length=0;inter.find(x=>x.id==='bgm').act();return JSON.stringify({said:LOGH.some(l=>/need the online world/.test(l)),door:walkable(...BG_DOOR,.6)&&walkable(...BG_EXIT,.6),n:dunAt(3000).n,pts:BG_PTS.every(([x,z])=>walkable(x+8,z,.6))})})()"""))
    check(R,'the Battlemaster in west Ashford needs the online world; the Cinder Fields exist with three braziers',o['said'] and o['door'] and o['n']=='The Cinder Fields' and o['pts'],o)
    s=json.loads(await ev(pg,"""(()=>{bgNet({t:'bgstart',id:'bg1',team:'b',teams:{[myId()||'me']:'b',u2:'r',u3:'b'},names:{u2:'Foe',u3:'Friend'},x:3000,z:-30,end:wbNow()+600000,win:600});BGM.teams.me=BGM.team;
      const at=[P.x,P.z];bgNet({t:'bgst',s:{r:40,b:75},own:['b',null,'r'],cap:[null,['r',.4],null],end:wbNow()+300000});bgTick();
      return JSON.stringify({at,team:BGM.team,bar:$('#wbbar').textContent,col:BGF.map(f=>f.material.color.getHex())})})()"""))
    check(R,'a match start puts you in your team\'s camp',s['at']==[3000,-30] and s['team']=='b',s)
    check(R,'the banner shows your team, the score, the braziers (and a capture under way) and the time left','you are Blue' in s['bar'] and 'Red 40 – Blue 75' in s['bar'] and 'W:B' in s['bar'] and 'C:– (R 40%)' in s['bar'] and 'E:R' in s['bar'] and ':' in s['bar'][-5:],s)
    check(R,'brazier colours follow their owners',s['col']==[0x2a6ac8,0x888070,0xc8302a],s)
    v=json.loads(await ev(pg,"""(()=>{const mk=id=>({kind:'pc',id,dead:false,x:3000,z:-60});const foe=pvpOK(mk('u2')),mate=pvpOK(mk('u3'));const out=(P.x=0,P.z=6,pvpOK(mk('u2')));P.x=3000;P.z=-60;
      const sent=[];const os=mpSend;mpSend=x=>sent.push(x);P.hp=5;pvpHurt({from:'u2',n:'Foe',d:500});mpSend=os;return JSON.stringify({foe,mate,out,at:[P.x,P.z],hp:P.hp===maxHP(),sent})})()"""))
    check(R,'only players of the other team can be attacked, and only on the field',v['foe'] and not v['mate'] and not v['out'],v)
    check(R,'falling sends you back to your camp at full health and tells the world server who won the fight',v['at']==[3000,-30] and v['hp'] and any(x.get('t')=='pdown' and x.get('by')=='u2' for x in v['sent']),v)
    e=json.loads(await ev(pg,"""(()=>{S.inv={};S.bgw=0;S.bgl=0;const g0=S.gold;bgNet({t:'bgend',win:'b',s:{r:410,b:600},team:'b',k:3});const r={marks:haveAll('valor_mark'),gold:S.gold-g0,w:S.bgw,gone:!BGM};
      bgNet({t:'bgstart',id:'bg2',team:'r',teams:{},names:{},x:3000,z:-104,end:wbNow()+600000});bgNet({t:'bgend',win:'b',s:{r:100,b:600},team:'r'});r.marks2=haveAll('valor_mark');r.l=S.bgl;S.bgw=10;achCheck();
      r.ach=['bg_play','bg_win','bg_10'].map(a=>!!S.ach[a]);r.title=(ACH.find(a=>a[0]==='bg_10')||[])[4];r.rec=['valor_ring','valor_banner'].every(k=>RECIPES.find(x=>x.id===k)&&ITEMS[k]&&!HIDE.has(k));buildSources();r.src=(ISRC.valor_ring||[''])[0];return JSON.stringify(r)})()"""))
    check(R,'a win pays 3 marks of valor and 200 gold; a loss 1 mark',e['marks']==3 and e['gold']==200 and e['w']==1 and e['gone'] and e['marks2']==4 and e['l']==1,e)
    check(R,'battleground achievements (the Valiant at 10 wins), the valor ring and banner recipes',e['ach']==[True,True,True] and e['title']=='the Valiant' and e['rec'] and 'Crafted' in e['src'],e)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
