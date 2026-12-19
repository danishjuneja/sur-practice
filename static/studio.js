"use strict";
const el = id => document.getElementById(id);
let current, library = [], history = [], contour = [], shown, pending, recorder, previewUrl, busy = false;
const setStatus = message => { el("status").textContent = message; };
const stamp = n => Math.floor(n / 60) + ":" + String(Math.floor(n % 60)).padStart(2, "0");
async function api(url, options) {
  const res = await fetch(url, options);
  let data;
  try { data = await res.json(); } catch { data = {}; }
  if (!res.ok) throw Error(data.error || (res.status === 429 ? "Another analysis is running. Please retry shortly." : "Request failed (" + res.status + ")."));
  return data;
}
function lock(value) {
  busy = value;
  for (const id of ["record","takeFile","add","first","focus","from","to","shift","whole","agents"]) el(id).disabled = value;
  document.querySelectorAll(".libraryItem").forEach(b => b.disabled = value);
  el("compare").disabled = value || !pending;
}
function setTake(file) {
  pending = file;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = file ? URL.createObjectURL(file) : null;
  const audio = el("preview");
  audio.pause();
  audio.removeAttribute("src");
  if (previewUrl) audio.src = previewUrl;
  audio.hidden = !file;
  el("selected").textContent = file ? file.name : "";
  el("compare").disabled = !file;
}
function draw() {
  const canvas = el("trace"), g = canvas.getContext("2d"), w = canvas.width, h = canvas.height;
  g.clearRect(0,0,w,h);
  const values = contour.filter(x => x !== null);
  if (!current || !values.length) return;
  const min = Math.min(...values)-2, max = Math.max(...values)+2;
  const x = sec => w * sec / current.duration;
  g.fillStyle = "#b6d3c2";
  g.fillRect(x(+el("from").value),0,x(+el("to").value - +el("from").value),h);
  g.lineWidth = 1; g.strokeStyle = "#a5c1ad";
  for (let y=20;y<h;y+=25) { g.beginPath();g.moveTo(0,y);g.lineTo(w,y);g.stroke(); }
  g.lineWidth = 2.5;g.strokeStyle = "#155449";g.beginPath();
  let connected = false;
  contour.forEach((pitch,i) => {
    if (pitch === null) { connected = false; return; }
    const px = i*w/Math.max(1,contour.length-1), py = h-(pitch-min)/(max-min)*h;
    if (connected) g.lineTo(px,py); else g.moveTo(px,py);
    connected = true;
  });
  g.stroke();
}
function range(start, end) {
  el("from").value = start; el("to").value = end; draw();
}
function nextRange(item) {
  if (item?.cue.kind === "clear" && item.cue.context) return item.cue.context;
  return item?.practice || [0,current.duration];
}
function showCue(item) {
  shown = item;
  el("feedback").hidden = !item;
  el("historyAudio").pause(); el("historyAudio").hidden = true;
  if (!item) return;
  const choices = el("choices");
  choices.replaceChildren();
  if (item === history[0]) {
    for (const candidate of item.report.candidates || []) {
      const play = document.createElement("button"), choose = document.createElement("button");
      play.textContent = "Listen at " + stamp(candidate.start);
      play.onclick = () => { if (!busy) { range(candidate.start, candidate.end); playSection(); } };
      choose.textContent = "Use this passage";
      choose.onclick = () => {
        if (busy) return;
        const data = new FormData();
        data.set("previousAttemptId", item.id);
        data.set("choiceStart", candidate.start);
        data.set("choiceEnd", candidate.end);
        submitTake(data);
      };
      choices.append(play, choose);
    }
  }
  el("cueTitle").textContent = item.cue.title;
  el("cueDetail").textContent = item.cue.detail;
  el("progress").textContent = item.progress || "";
  el("mode").textContent = item.cue.mode;
  el("focus").textContent = item.cue.kind === "clear" ? "Continue in context" : "Practice the line · " + stamp(item.cue.start);
  el("focus").hidden = item.cue.kind === "uncertain";
}
function renderHistory() {
  el("takeCount").textContent = history.length ? history.length + " recent take" + (history.length === 1 ? "" : "s") : "";
  el("rows").replaceChildren();
  el("history").hidden = history.length === 0;
  history.forEach((item,i) => {
    const button = document.createElement("button");
    button.className = "row";
    button.textContent = (i === 0 ? "Latest" : "Earlier") + " · " + stamp(item.cue.start) + " · " + item.cue.title;
    button.onclick = () => showCue(item);
    el("rows").append(button);
  });
  showCue(history[0]);
}
async function openSong(id) {
  if (busy || recorder?.state === "recording") return;
  lock(true);
  try {
    const data = await api("/api/songs/" + id);
    current = data.song; history = data.attempts; contour = data.contour || [];
    localStorage.setItem("sur.lastSong", id);
    el("guide").src = "/audio/" + id; el("guide").ontimeupdate = null;
    el("title").textContent = current.title;
    el("meta").textContent = stamp(current.duration) + (current.source === "mix" ? " · Estimated vocal" : " · Solo voice");
    el("empty").hidden = true; el("studio").hidden = false;
    el("from").max = el("to").max = current.duration;
    range(...nextRange(history[0]));
    el("shift").value = Math.round(history[0]?.shift ?? 0);
    el("refSa").value = history[0]?.referenceSa || ""; el("userSa").value = history[0]?.learnerSa || "";
    el("takeFile").value = ""; setTake(null); renderHistory(); setStatus("");
    document.querySelectorAll(".libraryItem").forEach(b => b.classList.toggle("active", b.dataset.song === id));
  } catch(e) { setStatus(e.message); } finally { lock(false); }
}
async function refresh(preferred) {
  library = await api("/api/songs");
  el("library").replaceChildren();
  library.forEach(s => {
    const button = document.createElement("button");
    button.className = "libraryItem"; button.dataset.song = s.id; button.textContent = s.title;
    button.onclick = () => openSong(s.id); el("library").append(button);
  });
  const id = preferred || localStorage.getItem("sur.lastSong");
  if (library.length) await openSong(library.find(s=>s.id === id)?.id || library[0].id);
}
for (let k=-24;k<=24;k++) el("shift").add(new Option(k===0 ? "Same key" : (k>0 ? "+" : "") + k + " semitones",k));
el("from").oninput = el("to").oninput = draw;
el("whole").onclick = () => range(0,current.duration);
async function playSection() {
  const audio = el("guide"), start = +el("from").value, end = +el("to").value;
  if (!(start>=0 && end>start && end<=current.duration+.01)) { setStatus("Choose a valid section first.");return; }
  audio.currentTime = start;
  audio.ontimeupdate = () => { if (audio.currentTime >= end) { audio.pause();audio.ontimeupdate=null; } };
  try { await audio.play(); } catch(e) { setStatus(e.message); }
}
el("sectionPlay").onclick = playSection;
el("focus").onclick = () => {
  range(...(shown.cue.context || shown.practice || [0,current.duration]));
  playSection();
};
el("listen").onclick = () => {
  el("historyAudio").src="/audio/"+shown.id;el("historyAudio").hidden=false;
  el("historyAudio").play().catch(e=>setStatus(e.message));
};
el("add").onclick = el("first").onclick = () => { el("dialogStatus").textContent="";el("dialog").showModal(); };
el("close").onclick = () => el("dialog").close();
el("newSong").onsubmit = async event => {
  event.preventDefault();
  const data = new FormData();
  data.set("audio",el("referenceFile").files[0]);data.set("source",el("source").value);data.set("title",el("songName").value);
  el("save").disabled = el("close").disabled = true;
  el("dialog").oncancel = e => e.preventDefault();
  el("dialogStatus").textContent="Preparing audio and tracking the melody…";
  try { const s = await api("/api/songs",{method:"POST",body:data});el("dialog").close();el("newSong").reset();await refresh(s.id); }
  catch(e) { el("dialogStatus").textContent=e.message; }
  finally { el("save").disabled=el("close").disabled=false;el("dialog").oncancel=null; }
};
el("takeFile").onchange = e => setTake(e.target.files[0]);
el("record").onclick = async () => {
  if (recorder?.state === "recording") { recorder.stop();return; }
  let stream;
  try {
    lock(true);
    for (const audio of document.querySelectorAll("audio")) audio.pause();
    stream = await navigator.mediaDevices.getUserMedia({audio:true});
    recorder = new MediaRecorder(stream);
    const chunks = [];
    recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = () => {
      clearTimeout(timer);stream.getTracks().forEach(t=>t.stop());lock(false);
      const extension=recorder.mimeType.includes("mp4") ? ".m4a" : ".webm";
      setTake(new File(chunks,"Microphone take"+extension,{type:recorder.mimeType}));
      el("record").textContent="●   Record";setStatus("Take ready for analysis.");
    };
    recorder.start();const timer=setTimeout(()=>{if(recorder.state==="recording")recorder.stop();},355000);
    el("record").disabled=false;el("record").textContent="■   Stop";setStatus("Recording…");
  } catch(e) { stream?.getTracks().forEach(t=>t.stop());lock(false);setStatus("Microphone unavailable. You can upload a take instead."); }
};
el("compare").onclick = async () => {
  if (!pending || busy) return;
  const data = new FormData();
  data.set("audio",pending);data.set("start",el("from").value);data.set("end",el("to").value);
  data.set("shift",el("shift").value);
  data.set("referenceSa",el("refSa").value);data.set("learnerSa",el("userSa").value);
  submitTake(data);
};
async function submitTake(data) {
  data.set("agents",el("agents").checked ? "on" : "off");
  lock(true);setStatus("Listening to your take and preparing feedback…");
  try {
    const item = await api("/api/songs/"+current.id+"/attempts",{method:"POST",body:data});
    if (data.has("previousAttemptId")) history[0] = item;
    else { history.unshift(item);setTake(null);el("takeFile").value=""; }
    renderHistory();setStatus("Take saved.");
    range(...nextRange(item));
    el("feedback").scrollIntoView({behavior:"smooth",block:"nearest"});
  } catch(e) { setStatus(e.message); } finally { lock(false); }
};
refresh().catch(e=>setStatus(e.message));
