// Spectator renderer. The hidden evaluation never calls draw().
const c=document.querySelector('canvas').getContext('2d');
const ink='#e2f8fc', turquoise='#73ffce', red='#ff8362', soft='#81aaba';
function box(x,y,w,h,fill,r=0) {
  c.fillStyle=fill;c.beginPath();c.roundRect(x,y,w,h,r);c.fill();
}
function line(points,color,w=1) {
  c.strokeStyle=color;c.lineWidth=w;c.beginPath();
  points.forEach(([x,y])=>c.lineTo(x,y));c.stroke();
}
function label(text,x,y,color=ink,size=14,bold=500) {
  c.fillStyle=color;c.font=bold+' '+size+'px '+(size>21?'system-ui':'monospace');c.fillText(text,x,y);
}
function ring(x,y,r,color,w=1) {
  c.strokeStyle=color;c.lineWidth=w;c.beginPath();c.arc(x,y,r,0,2*Math.PI);c.stroke();
}
const X=x=>330+64*x;
function draw(a,b,f) {
  const progress=a.turn+f*(b.turn-a.turn);
  const stage=progress%4;
  const gate=f<1?a.gate:b.gate;
  const sub=X(a.x+(b.x-a.x)*f), base=428, y=base-320+80*stage;
  const gx=X(gate.lane), vent=X(gate.vent), done=progress===48;
  box(0,0,960,600,'#081622');
  const field=c.createLinearGradient(0,0,0,600);
  field.addColorStop(0,'#0b3647');field.addColorStop(1,'#071824');
  box(0,0,660,600,field);
  c.save();c.beginPath();c.rect(0,0,660,600);c.clip();
  for(let i=-4;i<=4;i++)line([[X(i),0],[X(i),600]],'#32637555');
  for(let i=0;i<9;i++){
    const h=i*80+(progress%1)*80;
    line([[0,h],[660,h]],'#32637555');
  }
  for(let i=0;i<125;i++){
    const x=(i*827)%659, y=(i*i*5.26+progress*26)%600;
    box(x,y,1+i%2,1+i%2,'#99cbd355');
  }
  // Sonar sweeps and the trail from completed turns.
  for(let i=1;i<=4;i++)ring(sub,base,72*i+18*(progress%4),'#69dcde2b');
  const path=[[sub,base]];
  a.trail.slice(-5).reverse().forEach((x,i)=>path.push([X(x),base+80*(f+i)]));
  line(path,'#67ffe326',17);line(path,'#67ffe37a',4);
  if (!done) {
    for (let i=0;i<3;i++)ring(vent,y,17+i*9+stage*3,'#ff846850',2);
    box(vent-14,y-14,28,28,'#7c3436',7);
    line([[vent-7,y-7],[vent+7,y+7]],red,3);
    line([[vent-7,y+7],[vent+7,y-7]],red,3);
    label('440',vent-14,y+34,red,14);
    const cone=c.createLinearGradient(0,y,0,y+82);
    cone.addColorStop(0,'#36ffc84d');cone.addColorStop(1,'#36ffc800');
    box(gx-32,y,64,82,cone);
    c.shadowColor=turquoise;c.shadowBlur=12;
    line([[gx-32,y],[gx+32,y]],turquoise,2);
    for(const x of [gx-32,gx+32])box(x-4,y-15,8,30,turquoise,4);
    c.shadowBlur=0;
    label('1 kHz',gx-21,y-26,turquoise,14);
  }
  // Submersible viewed from above.
  c.save();c.translate(sub,base);
  c.rotate(.32*Math.sign(b.x-a.x)*Math.sin(Math.PI*f));
  box(-24,7,48,16,'#2d6980',7);
  for (const x of [-23,13]){
    box(x,0,10,29,'#83b9cc',5);
    box(x+2,22,6,6,turquoise,3);
  }
  box(-12,-32,24,64,'#d8edf1',12);
  box(-10,-30,20,44,'#ffc768',10);
  box(-8,-20,16,18,'#102f47',8);
  box(-6,-18,12,8,'#7fdfdf',5);
  box(-5,21,10,9,'#386784',4);
  c.restore();
  box(0,0,660,49,'#071824d9');
  label('◉  ABYSS RELAY',22,31,turquoise,17,700);
  label(robot?'SPECTATOR   /   AUDIO ONLY':'DIVE   /   MANUAL',392,30,ink,15);
  c.restore();
  label('NOCA  /  EARS',688,40,soft,14);
  label('Gates cleared',688,98,ink,25,600);
  label(String(b.hits).padStart(2,'0'),684,182,turquoise,78,650);
  label('/ 12',802,177,soft,28);
  for(let k=0;k<12;k++){
    const tick=b.log[k*4+3];
    box(688+20*k,206,15,8,tick?(tick.verdict?turquoise:red):'#30495b',3);
  }
  label('BEACON',688,269,turquoise,14);
  label('INTERFERENCE',813,269,red,14);
  label('1,000 Hz',688,299,ink,23,600);label('440 Hz',814,299,ink,23,600);
  line([[688,336],[929,336]],'#294152');
  const last=b.log.at(-1);
  label(robot?'PILOT INPUT':'YOUR INPUT',688,376,soft,14);
  ['←','↓','→'].forEach((arr,i)=>{
    const active=last&&last.delta===i-1;
    box(688+i*83,397,74,59,active?turquoise:'#172e40',10);
    label(arr,709+i*83,438,active?'#081622':soft,34,600);
  });
  label(done?'COURSE COMPLETE':last?.current?'CURRENT   '+(last.current>0?'→':'←'):last?.verdict?'GATE CLEARED':last?.verdict===false?'GATE MISSED':'TRACKING',688,497,last?.current?'#ffc768':turquoise,17,700);
  label('MOVE   '+String(b.turn).padStart(2,'0')+' / 48',688,549,soft);
  box(688,566,240,4,'#30495b',2);box(688,566,b.turn*5,4,turquoise,2);
  if(done){
    box(95,196,470,140,'#081622ed',20);
    label('DIVE COMPLETE',151,246,soft,18);
    label(b.hits+' of 12 gates',148,303,turquoise,46,600);
  }
}
