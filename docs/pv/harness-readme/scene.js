// Uses the original Horon README snail and pencil renderer from ../snail/anim.js.
'use strict';
const hw=960, hh=480, floorY=352, hInk='#332d29', soft='#857969', gold='#a36724',
  pGold='#f4dfaf', pWhite='#faf5e8', pWire='#b1a18a', stopX=591, goX=669;
const lengthSec=11.4;
const EN=location.search.includes('lang=en');
const TXT=EN?{rule:"Read Lin's notes first",record:'Notes on Lin',next:'Next reply'}
            :{rule:'回信前先看沟通记录',record:'小林的记录',next:'下次回信'};
let firstShot=null;
const hs=(t,a,b)=>eio(seg(t,a,b));
const hmix=(a,b,k)=>lerp(a,b,k);
const hair=(p,color=hInk,w=2.0,j=.52)=>sk(p,{w,raw:color,j,d:0,s:7});
function fillShape(pts,fc,edge=hInk,w=2.1){fl(pts,fc,{j:.22}); sk(pts,{w,raw:edge,j:.52,d:0,c:true,s:8});}
function hr(x,y,w,h,r,fc,edge='#927d61',th=1.6){
  ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fillStyle=fc;ctx.fill();ctx.strokeStyle=edge;ctx.lineWidth=th;ctx.stroke();
}
function dotH(x,y,r,f=pWhite,s=hInk,k=2){
  ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.fillStyle=f;ctx.fill();if(s){ctx.strokeStyle=s;ctx.lineWidth=k;ctx.stroke();}
}
function hText(s,x,y,px,{ink=hInk,weight=600,align='left'}={}){
  ctx.font=weight+' '+px+'px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
  ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillStyle=ink;ctx.fillText(s,x,y);
}
function fitPx(s,px,maxW,weight){
  ctx.font=weight+' '+px+'px "Noto Sans CJK SC","Microsoft YaHei",sans-serif';
  const w=ctx.measureText(s).width;return w>maxW?Math.floor(px*maxW/w):px;
}
function withFade(a,draw){ctx.save();ctx.globalAlpha*=a;draw();ctx.restore();}
function ruleCard(x,y,{f=1,placed=false}={}){
  withFade(f,()=>{
    const shape=[[x-108,y-31],[x+86,y-32],[x+106,y-14],[x+106,y+30],[x-108,y+30]];
    fl(shape,'#af886a30',{ox:2,oy:4,j:0});
    fillShape(shape,pGold,'#9a773c',1.8);
    hair([[x+86,y-31],[x+87,y-14],[x+105,y-14]],'#ae8b50',1.3);
    hText(TXT.rule,x-84,y+1,fitPx(TXT.rule,20,184,700),{weight:700});
    if(placed){dotH(x-94,y,2.2,'#a87635',null);dotH(x+94,y,2.2,'#a87635',null);}
  });
}
function mailEnvelope(x,bob=0){
  ctx.save();ctx.translate(x,floorY-1+bob);
  fl(ell(3,-1,58,4),'#c4b59b55');
  const p=[[-54,-65],[54,-65],[53,-2],[-53,-2]];
  fillShape(p,'#fff8e7',hInk,2.1);
  hair([[-51,-61],[0,-26],[51,-61]],hInk,1.75);
  hair([[-50,-5],[-18,-35]],soft,1.25);
  hair([[50,-5],[18,-35]],soft,1.25);
  ctx.restore();
}
function route(points,u,c,w){
  let total=0;
  for(let i=1;i<points.length;i++)total+=Math.hypot(points[i][0]-points[i-1][0],points[i][1]-points[i-1][1]);
  let rem=u*total;
  for(let i=1;i<points.length && rem>0;i++){
    const a=points[i-1],b=points[i],L=Math.hypot(b[0]-a[0],b[1]-a[1]);
    hair([a,P2(a,b,Math.min(1,rem/L))],c,w,.25);rem-=L;
  }
}
function fixture(u,shut=0){
  if(u<=0)return;
  const base=floorY;
  route([[501,base],[stopX,base]],u,soft,2);
  route([[goX,base],[857,base]],u,pWire,2);
  withFade(hs(u,.30,.70),()=>{
    // The rail-mounted switch is a separate object; its lever never follows the snail.
    dotH(stopX,base,7,pWhite,'#936d3e',2.5);
    dotH(goX,base,7,pWhite,shut>.88?gold:'#8d8171',2.4);
    const end=[hmix(641,goX,shut),hmix(310,base,shut)];
    hair([[stopX,base],end],gold,5,.33);dotH(end[0],end[1],4,gold,null);
  });
  withFade(hs(u,.65,1),()=>{
    dotH(857,base,4,pWhite,pWire,1.7);
    hText('send_email',857,base+24,14,{weight:400,ink:soft,align:'right'});
  });
}
function deskRecord(open=0,found=0){
  const x=238,y=301;
  hair([[x-67,floorY],[x-53,y+19],[x+50,y+19],[x+64,floorY]],soft,2.1,.44);
  hair([[x-68,y+18],[x+65,y+18]],'#81745e',3.5,.40);
  if(open<.97){
    const top=y-45*(1-open);
    fillShape([[x-52,top],[x+51,top-2],[x+50,y+17],[x-53,y+17]],'#dfc598','#8d795b',1.8);
    if(open<.45)hText(TXT.record,x,top+24,fitPx(TXT.record,19,94,600),{align:'center'});
  }
  if(open>.05){
    const l=hmix(y+5,y-10,open), r=hmix(y+5,y-16,open);
    fillShape([[x-62,y+15],[x-60,l],[x-1,y+2],[x+57,r],[x+62,y+11],[x+2,y+17]],'#fbf5e6','#8b795e',1.6);
    hair([[x-1,y+2],[x+2,y+16]],'#a8977c',1.2);
    if(open>.8){
      for(let i=0;i<3;i++){
        hair([[x-51,l+5+i*4],[x-12,y+4+i*3]],'#b0a18a',.9);
        hair([[x+11,y+4+i*3],[x+47,r+7+i*4]],i===1&&found>.2?gold:'#b0a18a',i===1&&found>.2?1.75:.9);
      }
    }
  }
}
function paperH(){
  if(!TEX)makeTexture();
  ctx.fillStyle='#F3ECDD';ctx.fillRect(0,0,hw,hh);
  ctx.save();ctx.globalCompositeOperation='multiply';ctx.globalAlpha=.49;
  ctx.drawImage(TEX,380,220,1160,650,0,0,hw,hh);ctx.restore();
}
function sceneFrame(t){
  t=clamp(t,0,lengthSec-.001); T=t; BOIL=Math.floor(t*6); N=0; SC=1; cam={x:0,y:0,z:1};
  ctx.setTransform(1,0,0,1,0,0);ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';
  paperH();
  hair([[90,floorY],[591,floorY]],'#b8aa91',1.7,.40);
  const next=t>=3.08;
  if(!next){
    const carry=hs(t,.55,1.82), fit=hs(t,1.80,2.06), built=hs(t,1.98,2.82);
    const bx=hmix(321,568,carry), by=hmix(244,226,fit);
    withFade(.32,()=>hr(458,194,219,65,5,'#eee5d4','#a8987c',1.2));
    fixture(built);
    if(built>0) route([[568,255],[568,286],[613,286],[613,305]],built,'#a9875a',1.7);
    drawSnail({x:hmix(134,379,carry)-7*hs(t,2.50,2.80),y:floorY,rot:0,dir:1,sc:1.42,
      crawl:carry*4,st:.45+.18*Math.sin(carry*TAU*4),sq:1-.04*Math.sin(carry*TAU*4),mouth:built>.88?'smile':'flat',
      pu:[[.8,-.5],[.8,-.4]],eA:[-1.48,-1.05]});
    ruleCard(bx,by,{placed:fit>.85});
    if(t>1.85 && t<2.27){
      const q=1-Math.abs(2*seg(t,1.85,2.27)-1);
      withFade(q,()=>hair([[679,211],[689,205]],gold,1.8,.3));
    }
  } else {
    // The tool rail and its rule stay put across this cut. The character moves.
    const enter=eo(seg(t,3.45,4.76)), hit=seg(t,4.76,5.19), impact=Math.sin(hit*Math.PI)*Math.pow(1-hit,1.5);
    const turn=hs(t,5.22,5.60), back=hs(t,5.65,6.95);
    const open=hs(t,7.04,7.60), read=hs(t,7.65,8.55);
    const pulse=hs(t,8.57,9.25), close=hs(t,9.24,9.54), go=ei(seg(t,9.67,10.85));
    const mailX=hmix(350,531,enter)-3*impact+hmix(0,500,go);
    const walkX=hmix(214,399,enter);
    const snX=hmix(walkX+17*impact,347,back);
    const headReach=-26*open+8*hs(t,8.57,8.87);
    const dir=t<5.42?1:-1;
    const squash=1+.26*impact+.05*(1-Math.abs(2*turn-1))-.06*Math.sin(back*TAU*4);
    const routePts=[[238,319],[238,399],[623,399],[623,365]];
    route(routePts,1,'#cab99d',1.2);
    if(pulse>0)route(routePts,pulse,gold,2.15);
    fixture(1,close);
    if(go>0)route([[goX+7,floorY],[857,floorY]],Math.min(1,go*3),gold,2);
    route([[568,255],[568,286],[613,286],[613,305]],1,'#a9875a',1.65);
    ruleCard(568,226,{placed:true});
    deskRecord(open,read);
    if(t<10.85)mailEnvelope(mailX,-5*Math.sin(Math.PI*go));
    // Shoulder and eye stalks tip toward the actual page just before the cover moves.
    drawSnail({x:snX+headReach,y:floorY,rot:0,dir,fx:(t>=5.22&&t<=5.60?Math.sign(.5-turn)*(.34+.66*Math.abs(1-2*turn)):dir),
      sc:1.42,crawl:t<4.76?enter*4:back*5,sq:squash,st:.36+.5*impact+.22*open,floppy:1+impact*.5,
      eA:open>.05?[-1.62+.45*open,-.98+1.07*open]:[-1.98,-1.43+.2*impact],
      eL:open>.05?[24,31]:[29,34],pu:t>7.0?[[.45,.8],[.45,.9]]:[[.76,-.06],[.78,.0]],
      mouth:(t<4.76?'flat':t<5.25?'open':t>9.64?'smile':'flat'),
      happy:t>10.28,blink:t>7.27&&t<7.50?.6:0});
    if(impact>.065){
      withFade(impact*1.9,()=>{hair([[585,308],[593,297]],gold,2.1,.4);hair([[589,318],[601,314]],gold,1.8,.4);});
    }
    if(t<3.89)withFade(1-hs(t,3.68,3.89),()=>hText(TXT.next,94,150,19,{ink:soft,weight:500}));
  }
  // Static composition at the end, then a paper dissolve before the WebP loops.
  if(t>10.95 && firstShot)withFade(hs(t,10.95,11.40),()=>ctx.drawImage(firstShot,0,0));
}
// README edit: start in motion, then protect the stop and the visible page turn.
const shortDuration=5;
const shortCuts=[[0,3.93],[.84,4.76],[1.26,5.30],[2.06,7.02],[3.08,8.57],[3.73,9.67],[4.51,10.86],[4.71,10.94]];
let shortFirst=null;
function shortFrame(t){
 t=clamp(t,0,shortDuration-.001);
 let j=1;while(j<shortCuts.length-1&&t>=shortCuts[j][0])j++;
 const [a,u]=shortCuts[j-1],[b,v]=shortCuts[j];
 sceneFrame(lerp(u,v,seg(t,a,b)));
 if(t>4.71 && shortFirst)withFade(hs(t,4.71,5),()=>ctx.drawImage(shortFirst,0,0));
}
sceneFrame(0);
firstShot=document.createElement('canvas');firstShot.width=hw;firstShot.height=hh;
firstShot.getContext('2d').drawImage(cv,0,0);
shortFrame(0);
shortFirst=document.createElement('canvas');shortFirst.width=hw;shortFirst.height=hh;
shortFirst.getContext('2d').drawImage(cv,0,0);
const fullCut=location.search.includes('full=1');
const exportFrame=fullCut?sceneFrame:shortFrame;
window.harnessFrame=exportFrame;
window.harnessDuration=fullCut?lengthSec:shortDuration;
exportFrame(0);
if(!location.search.includes('render=1')){
 const z=performance.now();const tick=now=>{exportFrame(((now-z)/1000)%window.harnessDuration);requestAnimationFrame(tick);};requestAnimationFrame(tick);
}
