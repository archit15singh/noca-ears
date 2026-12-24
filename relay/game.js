// Course generation and scoring stay in the browser. No position or score in the audio channel.
const args = new URLSearchParams(location.search);
const robot = args.has("robot"), frames = 5760, rate = 48000;
const clamp = n => Math.max(-4, Math.min(4, n));
let seed = Number(args.get("course") || Date.now()) >>> 0;
function random(n) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return Math.floor(n * seed / 4294967296);
}
const gates = [];
let lane = 0;
for (let j=0;j<12;j++) {
  // A displacement of <= 3 leaves one extra move for a cross-current.
  const choices = [-3,-2,-1,1,2,3].filter(d => Math.abs(lane+d)<=4);
  lane += choices[random(choices.length)];
  const vents = [-4,-3,-2,-1,0,1,2,3,4].filter(v=>Math.abs(lane-v)>=3);
  gates.push({lane,vent:vents[random(vents.length)],drift:random(2)?1:-1,
              strength:.11+.04*random(3), interference:.36+.05*random(3)});
}

let bank, clip, speaker, busy=true, x=0, turn=0, hits=0;
const log=[], trail=[0];
const state=()=>({x,turn,hits,gate:gates[Math.min(11,Math.floor(turn/4))],trail:[...trail],log:[...log]});
const display = !robot || args.has('show');
if (robot) document.querySelector('footer').hidden=true;
const canvas=document.querySelector('canvas');
if (!display) canvas.style.visibility='hidden';

async function record() {
  const ctx = new OfflineAudioContext(2,frames,rate);
  const gate = gates[Math.floor(turn/4)];
  function route(buffer,location,level) {
    const source=ctx.createBufferSource(), mono=ctx.createGain(), pan=ctx.createStereoPanner();
    source.buffer=buffer;
    mono.channelCount=1;
    mono.channelCountMode='explicit';
    mono.gain.value=level;
    pan.pan.value=Math.tanh((location-x)/4);
    source.connect(mono).connect(pan).connect(ctx.destination);
    source.start(0, .12*(turn%10));
  }
  route(bank[0],gate.lane,gate.strength);
  route(bank[1],gate.vent,gate.interference);
  clip=await ctx.startRendering();
  if (speaker) listen();
  if (robot) {
    const pcm=new Int16Array(frames*2);
    for(let c=0;c<2;c++) {
      const samples=clip.getChannelData(c);
      for(let i=0;i<frames;i++) pcm[i*2+c]=Math.round(32767*Math.max(-1,Math.min(1,samples[i])));
    }
    window.block=btoa(String.fromCharCode(...new Uint8Array(pcm.buffer)));
  }
  busy=false;
}

function listen() {
  if (!clip) return;
  const player=speaker.createBufferSource(), gain=speaker.createGain();
  player.buffer=clip;
  gain.gain.value=.14;
  player.connect(gain).connect(speaker.destination);
  player.start();
}

let previous=state();
document.addEventListener('keydown', async event=>{
  const delta={ArrowLeft:-1,ArrowDown:0,ArrowRight:1}[event.key];
  if (delta===undefined || event.repeat || busy || turn>=48) return;
  event.preventDefault();
  busy=true;
  previous=state();
  const gate=previous.gate;
  x=clamp(x+delta);
  const current=turn%4===1?gate.drift:0;
  x=clamp(x+current);
  turn++;
  trail.push(x);
  const verdict=turn%4===0?x===gate.lane:null;
  if(verdict) hits++;
  log.push({delta,current,x,target:gate.lane,vent:gate.vent,verdict});
  if(display) draw(previous,state(),1);
  if(turn===48) window.finish={hits,log};
  else await record();
});
if (robot && display) window.preview=t=>draw(previous,state(),t);

document.querySelector('#play').onclick=async event=>{
  speaker ||= new AudioContext();
  await speaker.resume();
  event.target.textContent="Repeat cue";
  listen();
};
document.querySelector('#blind').onclick=event=>{
  const hide=canvas.style.visibility!=='hidden';
  canvas.style.visibility=hide?'hidden':'visible';
  event.target.textContent=hide?'Reveal view':'Hide view';
};
document.querySelector('#restart').onclick=()=>location.href=location.pathname;

(async ()=>{
  const ctx=new OfflineAudioContext(2,frames,rate);
  bank=await Promise.all(['1000Hz.ogg','440_Hz.ogg'].map(async file=>{
    const response=await fetch(file);
    return ctx.decodeAudioData(await response.arrayBuffer());
  }));
  if(display) draw(previous,state(),1);
  await record();
})();
