const $ = (s) => document.getElementById(s),
  frames = 5760,
  rate = 48000,
  clamp = (n) => Math.max(-4, Math.min(4, n));
function makeCourse(seed) {
  function random(n) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return Math.floor((n * seed) / 4294967296);
  }
  const gates = [];
  let lane = 0;
  for (let j = 0; j < 12; j++) {
    // A displacement of <= 3 leaves one extra move for a cross-current.
    const choices = [-3, -2, -1, 1, 2, 3].filter(
      (d) => Math.abs(lane + d) <= 4,
    );
    lane += choices[random(choices.length)];
    const vents = [-4, -3, -2, -1, 0, 1, 2, 3, 4].filter(
      (v) => Math.abs(lane - v) >= 3,
    );
    gates.push({
      lane,
      vent: vents[random(vents.length)],
      drift: random(2) ? 1 : -1,
      strength: 0.11 + 0.04 * random(3),
      interference: 0.36 + 0.05 * random(3),
    });
  }

  return gates;
}
let gates,
  bank,
  ctx,
  source,
  quick = true,
  active = false,
  locked = false,
  serial = 0,
  turn,
  x,
  bx,
  score,
  bs,
  marks,
  clip,
  decision,
  events = [],
  replays = 0;

const course = $("course"),
  params = new URLSearchParams(location.search);
const utcDay = () => new Date().toISOString().slice(0, 10);
function validDay(d) {
  return (
    /^20[0-9]{2}-[0-9]{2}-[0-9]{2}$/.test(d) &&
    Number.isFinite(Date.parse(d)) &&
    new Date(d).toISOString().slice(0, 10) === d &&
    d <= utcDay()
  );
}
function daySeed(d) {
  // A stable integer for each UTC day, spread across the generator's full range.
  return Math.imul(Date.parse(d) / 86400000, 2654435761) >>> 0;
}
let liveDay = utcDay(),
  pinned = validDay(params.get("day")) ? params.get("day") : null;
function choices() {
  course.replaceChildren(new Option("Today", liveDay));
  if (pinned && pinned !== liveDay) course.add(new Option(pinned, pinned));
  for (let i = 81001; i <= 81012; i++) course.add(new Option(i, i));
}
function label() {
  const today = course.value === liveDay;
  $("dayLabel").textContent = today
    ? "DAILY  /  " + liveDay + " UTC"
    : validDay(course.value)
      ? "REPLAY  /  " + course.value
      : "PRACTICE  /  " + course.value;
  $("today").hidden = today;
  $("start").textContent = today
    ? "Play today’s challenge →"
    : "Start challenge →";
}
function refresh() {
  if (active || !$("end").hidden) return;
  if (liveDay !== utcDay()) {
    const old = course.value;
    liveDay = utcDay();
    choices();
    if (old === pinned || !validDay(old)) course.value = old;
  }
  label();
}
choices();
if (pinned) course.value = pinned;
else if (/^810(0[1-9]|1[0-2])$/.test(params.get("course")))
  course.value = params.get("course");
course.onchange = () => {
  pinned = null;
  label();
};
$("today").onclick = () => {
  pinned = null;
  course.value = liveDay;
  label();
};
setInterval(refresh, 15000);
document.addEventListener("visibilitychange", refresh);
let courseSeed;
function challengeURL() {
  const url = new URL("./", location.href);
  url.searchParams.set(validDay(course.value) ? "day" : "course", course.value);
  url.searchParams.set("mode", quick ? "sprint" : "race");
  return url.href;
}
async function mix(turn, x) {
  const ctx = new OfflineAudioContext(2, frames, rate);
  const gate = gates[Math.floor(turn / 4)];
  function route(buffer, location, level) {
    const source = ctx.createBufferSource(),
      mono = ctx.createGain(),
      pan = ctx.createStereoPanner();
    source.buffer = buffer;
    mono.channelCount = 1;
    mono.channelCountMode = "explicit";
    mono.gain.value = level;
    pan.pan.value = Math.tanh((location - x) / 4);
    source.connect(mono).connect(pan).connect(ctx.destination);
    source.start(0, 0.12 * (turn % 10));
  }
  route(bank[0], gate.lane, gate.strength);
  route(bank[1], gate.vent, gate.interference);
  return await ctx.startRendering();
}

const src = ["1000Hz.ogg", "440_Hz.ogg"];
async function ready() {
  ctx ??= new AudioContext({ sampleRate: rate });
  await ctx.resume();
  bank ??= await Promise.all(
    src.map(async (s) => {
      const r = await fetch(s);
      if (!r.ok) throw new Error("Recording unavailable");
      return ctx.decodeAudioData(await r.arrayBuffer());
    }),
  );
}
function play(b, pan = 0) {
  if (source) source.stop();
  source = ctx.createBufferSource();
  source.buffer = b;
  let gain = ctx.createGain(),
    p = ctx.createStereoPanner();
  p.pan.value = pan;
  source.connect(gain).connect(p).connect(ctx.destination);
  let t = ctx.currentTime;
  gain.gain.setValueAtTime(0, t);
  gain.gain.linearRampToValueAtTime(pan ? 0.042 : 0.27, t + 0.003);
  gain.gain.setValueAtTime(pan ? 0.042 : 0.27, t + 0.117);
  gain.gain.linearRampToValueAtTime(0, t + 0.12);
  source.start(t, 0, 0.12);
}
function pilot(b) {
  let levels = [0, 1].map((c) => {
    let a = b.getChannelData(c),
      r = 0,
      j = 0;
    for (let i = 0; i < frames; i++) {
      let v = a[i] * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (frames - 1))),
        ang = (2 * Math.PI * i) / 48;
      r += v * Math.cos(ang);
      j += v * Math.sin(ang);
    }
    return Math.hypot(r, j);
  });
  let [l, r] = levels,
    d = (r - l) / (r + l || 1);
  return d > 0.08 ? 1 : d < -0.08 ? -1 : 0;
}
function quant(b) {
  for (let ch = 0; ch < 2; ch++) {
    let a = b.getChannelData(ch);
    for (let i = 0; i < a.length; i++)
      a[i] = Math.round(32767 * Math.max(-1, Math.min(1, a[i]))) / 32768;
  }
  return b;
}
function step(pos, d, t) {
  return clamp(clamp(pos + d) + (t % 4 === 1 ? gates[t >> 2].drift : 0));
}
function setMode(q) {
  quick = q;
  $("sprint").ariaPressed = String(q);
  $("race").ariaPressed = String(!q);
  $("mode").textContent = q
    ? "Same sound for both of you. Follow the higher tone. Hold if it’s centered. One point per correct call."
    : "12 gates, four moves each. Your path changes what you hear. A current pushes you after move two. Match the gate’s lane on move four.";
}
setMode(params.get("mode") !== "race");
$("sprint").onclick = () => setMode(true);
$("race").onclick = () => setMode(false);
function fail(e) {
  reset();
  refresh();
  $("error").textContent =
    "Audio failed. Try this file in Brave or Chrome. " + e.message;
}
for (let side of [-1, 1])
  $("cal" + (side < 0 ? "L" : "R")).onclick = async () => {
    try {
      await ready();
      if (!active) play(bank[0], side);
    } catch (e) {
      fail(e);
    }
  };
function reset() {
  serial++;
  source?.stop();
  active = locked = false;
  for (let id of ["setup", "lobby"]) $(id).hidden = false;
  for (let id of ["stats", "play", "end"]) $(id).hidden = true;
  $("course").disabled = false;
  $("feedback").textContent = $("error").textContent = "";
  $("copy").textContent = "Copy score & challenge";
  $("start").disabled = false;
  paint("home");
}
function progress() {
  $("human").textContent = score;
  $("bot").textContent = bs;
  $("dots").innerHTML = Array.from(
    { length: 12 },
    (_, i) =>
      '<i style="background:' +
      (i < marks.length
        ? marks[i]
          ? "#7af7cf"
          : "#ffac7f"
        : i === marks.length
          ? "#7793a5"
          : "#214153") +
      '"></i>',
  ).join("");
  $("round").textContent =
    marks.length === 12
      ? "Final"
      : quick
        ? "Cue " + (turn + 1) + "/12"
        : "Gate " + (1 + (turn >> 2)) + " · " + (1 + (turn % 4)) + "/4";
}
async function cue(id) {
  let t = quick ? turn * 4 + ((turn * 7 + courseSeed) % 4) : turn;
  let a = quant(await mix(t, bx)),
    d = pilot(a),
    b = a;
  if (!quick && bx !== x) b = quant(await mix(t, x));
  if (id !== serial) return;
  clip = b;
  decision = d;
  progress();
  paint("blind");
  play(clip);
  locked = false;
}
async function start() {
  if (active) return;
  if ($("end").hidden) refresh();
  reset();
  active = locked = true;
  let id = serial;
  $("start").disabled = true;
  $("course").disabled = true;
  courseSeed = validDay(course.value)
    ? daySeed(course.value)
    : Number(course.value);
  gates = makeCourse(courseSeed);
  turn = score = bs = x = bx = replays = 0;
  marks = [];
  events = [];
  $("lobby").hidden = $("setup").hidden = true;
  $("stats").hidden = $("play").hidden = false;
  $("prompt").textContent = "Where is the higher tone?";
  progress();
  try {
    await ready();
    if (id !== serial) return;
    await nextCue(id);
  } catch (e) {
    fail(e);
  }
}
async function nextCue(id) {
  if (quick) {
    let wanted = (turn * 7 + courseSeed) % 4;
    for (let k = 0; k < wanted; k++) {
      let t = turn * 4 + k;
      let d = pilot(quant(await mix(t, bx)));
      if (id !== serial) return;
      bx = step(bx, d, t);
    }
  }
  await cue(id);
}
const dir = (d) => ["Left", "Hold", "Right"][d + 1];
async function move(d) {
  if (!active || locked) return;
  locked = true;
  let id = serial,
    t = quick ? turn * 4 + ((turn * 7 + courseSeed) % 4) : turn,
    g = gates[t >> 2],
    right = Math.sign(g.lane - (quick ? bx : x));
  events.push([t, d, decision, right]);
  let msg = "";
  if (quick) {
    let ok = d === right;
    marks.push(ok);
    score += ok;
    bs += decision === right;
    msg =
      (ok ? "Correct. " : "Miss. ") +
      "Gate " +
      (right === 0 ? "centered" : dir(right).toLowerCase()) +
      " · Pilot chose " +
      dir(decision).toLowerCase() +
      ".";
    bx = step(bx, decision, t);
    for (let k = t + 1; k % 4; k++) {
      let a = pilot(quant(await mix(k, bx)));
      if (id !== serial) return;
      bx = step(bx, a, k);
    }
  } else {
    x = step(x, d, t);
    bx = step(bx, decision, t);
    if (t % 4 === 3) {
      let ok = x === g.lane;
      score += ok;
      bs += bx === g.lane;
      marks.push(ok);
      msg =
        "Gate " +
        marks.length +
        (ok ? " cleared." : " missed.") +
        " Pilot " +
        (bx === g.lane ? "cleared it." : "missed it.");
    } else if (t % 4 === 1) msg = "Cross-current. Listen again for the gate.";
  }
  if (id !== serial) return;
  turn++;
  $("feedback").textContent = msg;
  progress();
  if (marks.length === 12) {
    finish();
    return;
  }
  try {
    await nextCue(id);
  } catch (e) {
    fail(e);
  }
}
function finish() {
  active = false;
  locked = true;
  $("play").hidden = true;
  $("end").hidden = false;
  paint("done");
  $("verdict").textContent =
    score === bs
      ? "You matched the pilot."
      : score > bs
        ? "You beat the pilot."
        : bs -
          score +
          " point" +
          (bs - score === 1 ? "" : "s") +
          " behind the pilot.";
  $("link").textContent = $("link").href = challengeURL();
  $("share").hidden = !navigator.share;
  $("export").textContent =
    "Abyss Relay · " +
    (quick ? "12 sounds" : "Full race") +
    " · Course " +
    $("course").value +
    "\n" +
    marks.map((m) => (m ? "🟩" : "🟧")).join("") +
    "\nI scored " +
    score +
    "/12. The pilot scored " +
    bs +
    "/12. " +
    replays +
    (replays === 1 ? " replay." : " replays.") +
    " Can you match it?";
}
$("card").onclick = () => {
  let img = document.createElement("canvas");
  img.width = 1200;
  img.height = 788;
  let g = img.getContext("2d");
  g.fillStyle = "#051624";
  g.fillRect(0, 0, 1200, 788);
  g.drawImage(document.querySelector("canvas"), 0, 100);
  g.fillStyle = "#86ffda";
  g.font = "bold 36px monospace";
  g.fillText("◉ ABYSS RELAY", 50, 65);
  g.textAlign = "right";
  g.font = "30px monospace";
  g.fillStyle = "#cdeafa";
  g.fillText(
    (quick ? "12 SOUNDS" : "FULL RACE") + "   /   " + $("course").value,
    1150,
    65,
  );
  marks.forEach((h, i) => {
    g.fillStyle = h ? "#7af7cf" : "#ffac7f";
    g.fillRect(52 + i * 92, 568, 84, 26);
  });
  g.textAlign = "center";
  g.font = "bold 42px system-ui";
  g.fillStyle = "#eefaff";
  g.fillText("Can you match the pilot by ear?", 600, 680);
  g.font = "28px monospace";
  g.fillStyle = "#86ffda";
  g.fillText(challengeURL().replace(/^https?:\/\//, ""), 600, 746, 1120);
  let a = document.createElement("a");
  a.href = img.toDataURL();
  a.download = "abyss-" + $("course").value + ".png";
  a.click();
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(
      $("export").textContent + "\n" + challengeURL(),
    );
    $("copy").textContent = "Copied ✓";
  } catch {
    const r = document.createRange();
    r.setStartBefore($("export"));
    r.setEndAfter($("link"));
    getSelection().removeAllRanges();
    getSelection().addRange(r);
    $("copy").textContent = "Selected · Copy manually";
  }
};
$("share").onclick = async () => {
  try {
    await navigator.share({
      title: "Abyss Relay",
      text: $("export").textContent,
      url: challengeURL(),
    });
  } catch (e) {
    if (e.name !== "AbortError")
      $("error").textContent = "Use Copy score or Save PNG instead.";
  }
};
$("another").onclick = () => {
  let n = Number(course.value);
  reset();
  pinned = null;
  refresh();
  course.value = String(n >= 81001 && n < 81012 ? n + 1 : 81001);
  label();
};
$("exit").onclick = () => {
  reset();
  refresh();
};
$("start").onclick = $("retry").onclick = start;
$("listen").onclick = () => {
  if (active && !locked) {
    replays++;
    play(clip);
  }
};
for (let b of document.querySelectorAll("[data-step]"))
  b.onclick = () => move(+b.dataset.step).catch(fail);
document.addEventListener("keydown", (e) => {
  if (!active || e.repeat) return;
  let d = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: 0 }[e.key];
  if (d != null) {
    e.preventDefault();
    move(d).catch(fail);
  }
});
function paint(mode) {
  let c = document.querySelector("canvas").getContext("2d");
  c.save();
  c.scale(2, 2);
  let bg = c.createLinearGradient(0, 0, 0, 210);
  bg.addColorStop(0, "#134450");
  bg.addColorStop(1, "#041321");
  c.fillStyle = bg;
  c.fillRect(0, 0, 600, 210);
  function circle(x, y, r, f, stroke = false) {
    c.beginPath();
    c.arc(x, y, r, 0, Math.PI * 2);
    if (stroke) {
      c.strokeStyle = f;
      c.stroke();
    } else {
      c.fillStyle = f;
      c.fill();
    }
  }
  function rect(x, y, w, h, r, f) {
    c.fillStyle = f;
    c.beginPath();
    c.roundRect(x, y, w, h, r);
    c.fill();
  }
  for (let i = 0; i < 95; i++)
    circle(
      (i * 353) % 600,
      (i * i * 13) % 206,
      (i % 3) * 0.6 + 0.35,
      "#c5f7ff55",
    );
  for (let i = 0; i < 3; i++) {
    c.beginPath();
    c.moveTo(0, 210);
    for (let x = 0; x <= 600; x += 6)
      c.lineTo(
        x,
        150 + i * 22 + Math.sin(x / 39 + i) * 14 + Math.cos(x / 16 + i) * 5,
      );
    c.lineTo(600, 210);
    c.fillStyle = ["#0c3242", "#082435", "#051827"][i];
    c.fill();
  }
  for (let i = 1; i <= 6; i++) circle(300, 102, 35 * i, "#82ffe532", true);
  c.textAlign = "center";
  c.font = "bold 15px monospace";
  c.fillStyle = "#a3d5dc";
  if (mode === "blind") {
    c.fillText("SONAR ONLY", 300, 48);
    for (let i = -30; i <= 30; i++) {
      let h =
        3 + Math.abs(Math.cos(i * 0.72)) * Math.exp(-Math.abs(i) / 9) * 85;
      rect(298 + i * 8, 105 - h / 2, 4, h, 2, "#74f7cd");
    }
    c.fillStyle = "#ecffff";
    c.fillText("HIGH TONE  /  1 kHz", 300, 176);
  } else {
    c.save();
    c.translate(300, 105);
    c.rotate(-0.11);
    for (let i = 0; i < 10; i++)
      circle(-129 - i * 12, Math.sin(i) * 6, 2 + (i % 4), "#85f9d6aa", true);
    rect(-35, -56, 49, 34, 12, "#fe9858");
    rect(-18, -71, 9, 19, 4, "#a2ccd4");
    rect(-19, -73, 23, 9, 4, "#c7f3ed");
    rect(-121, -15, 45, 30, 8, "#708c99");
    rect(-131, -34, 13, 68, 7, "#7bf6d0");
    rect(-99, -38, 198, 78, 42, "#c75c36");
    rect(-99, -42, 198, 71, 41, "#ffb958");
    rect(-76, -34, 124, 7, 5, "#ffe7a4");
    for (let i of [-54, -22, 10]) {
      circle(i, -3, 11, "#f5eab9");
      circle(i, -3, 8, "#1e5162");
    }
    circle(59, -4, 30, "#fff1c4");
    circle(59, -4, 25, "#0d384e");
    circle(65, -11, 10, "#76dacc");
    rect(-51, 21, 52, 9, 4, "#d87837");
    c.restore();
    if (mode === "home") {
      c.shadowBlur = 24;
      c.shadowColor = "#7efed3";
      for (let i of [435, 531]) rect(i, 56, 6, 67, 3, "#76ffdb");
      rect(435, 86, 102, 5, 3, "#76ffdb");
      c.shadowBlur = 0;
      c.fillText("1 kHz", 486, 41);
      c.fillStyle = "#ffaa86";
      c.fillText("440 Hz", 93, 44);
      circle(93, 86, 24, "#ff977a", true);
      c.font = "bold 32px monospace";
      c.fillText("×", 93, 97);
    } else {
      c.fillStyle = "#78ffcf";
      c.font = "bold 32px monospace";
      c.fillText(score + "/12", 99, 106);
      c.fillStyle = "#efffff";
      c.fillText(bs + "/12", 501, 106);
      c.font = "bold 16px monospace";
      c.fillText("YOU", 99, 137);
      c.fillText("PILOT", 501, 137);
    }
  }
  c.restore();
}
reset();
refresh();
