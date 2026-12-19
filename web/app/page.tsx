"use client";

import { useEffect, useRef, useState } from "react";
import { Circle, History, Mic, Music2, Square, Upload, Volume2 } from "lucide-react";
import { cueCopy, CueLanguage } from "./cue-copy";
import { api, Attempt, Candidate, message, nextPassage, Passage, Settings, Song, SongDetail, stamp } from "./studio-model";
import { Library, ListenIcon, PlayIcon, ReferenceDialog, SummaryArrow } from "./studio-ui";
import { PitchPlot } from "./pitch-plot";
import { useTake } from "./use-take";

const storageKey = "sur.lastSong";
const defaultSettings: Settings = { shift: "0", referenceSa: "", learnerSa: "", agents: false };

export default function Studio() {
  const [songs, setSongs] = useState<Song[]>([]);
  const [detail, setDetail] = useState<SongDetail>();
  const [passage, setPassage] = useState<Passage>([0, 0]);
  const [settings, setSettings] = useState(defaultSettings);
  const [busy, setBusy] = useState("Loading your library…");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [initialLoadFailed, setInitialLoadFailed] = useState(false);
  const [cueLanguage, setCueLanguage] = useState<CueLanguage>("en");
  const [speechStatus, setSpeechStatus] = useState("");
  const [playedCue, setPlayedCue] = useState("");
  const speaking = useRef<SpeechSynthesisUtterance | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const guide = useRef<HTMLAudioElement>(null);
  const guideEnd = useRef<number | null>(null);
  const workspace = useRef<HTMLElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const take = useTake(setError);
  const locked = Boolean(busy || adding || take.state !== "idle");
  const song = detail?.song;
  const latest = detail?.attempts[0];
  const copy = cueCopy(latest?.cue, cueLanguage);
  const cueKey = [song?.id, latest?.id, latest?.cue.cue_id, copy.language].join("/");
  const marked = latest && ["pitch", "transition", "rhythm", "retry"].includes(latest.cue.kind) && latest.cue.end > latest.cue.start
    ? latest.cue : undefined;

  function resetTake() {
    take.setFile(null);
    if (fileInput.current) fileInput.current.value = "";
  }

  function showSong(result: SongDetail) {
    const item = result.attempts[0];
    guide.current?.pause();
    guideEnd.current = null;
    setDetail(result);
    setPassage(nextPassage(result.song, item));
    setSettings({
      shift: String(item?.shift ?? 0),
      referenceSa: item?.referenceSa || "",
      learnerSa: item?.learnerSa || "",
      agents: settings.agents,
    });
    resetTake();
    try { localStorage.setItem(storageKey, result.song.id); } catch {}
  }

  async function loadLibrary() {
    setError("");
    setInitialLoadFailed(false);
    setBusy("Loading your library…");
    try {
      const library = await api<Song[]>("/api/songs");
      setSongs(library);
      let remembered = "";
      try { remembered = localStorage.getItem(storageKey) || ""; } catch {}
      const selected = library.find(entry => entry.id === remembered) ?? library[0];
      if (selected) showSong(await api<SongDetail>("/api/songs/" + selected.id));
    } catch (failure) {
      setError(message(failure));
      setInitialLoadFailed(true);
    } finally {
      setBusy("");
    }
  }

  useEffect(() => { void loadLibrary(); }, []); // Load once per studio visit.
  useEffect(() => {
    window.speechSynthesis?.getVoices();
    return () => {
      if (!speaking.current) return;
      speaking.current = null;
      window.speechSynthesis.cancel();
    };
  }, []);

  async function openSong(id: string) {
    stopCue();
    setSpeechStatus("");
    setBusy("Opening reference…");
    setError("");
    setNotice("");
    try {
      showSong(await api<SongDetail>("/api/songs/" + id));
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy("");
    }
  }

  function stopCue() {
    if (!speaking.current) return;
    speaking.current = null;
    window.speechSynthesis.cancel();
  }

  function pauseAudio(except?: HTMLAudioElement) {
    stopCue();
    workspace.current?.querySelectorAll("audio").forEach(audio => {
      if (audio !== except) audio.pause();
    });
  }

  function playCue() {
    const synthesis = window.speechSynthesis;
    setSpeechStatus("");
    if (!synthesis || typeof window.SpeechSynthesisUtterance !== "function") {
      setSpeechStatus("Spoken cues are unavailable in this browser.");
      return;
    }
    const voice = synthesis.getVoices().find(candidate =>
      candidate.localService && candidate.lang.toLowerCase().split("-")[0] === copy.language);
    if (!voice) {
      setSpeechStatus(copy.language === "hi" ? "No on-device Hindi voice is available." : "No on-device English voice is available.");
      return;
    }
    pauseAudio();
    const title = /[?.!।]$/.test(copy.title) ? copy.title : copy.title + (copy.language === "hi" ? "।" : ".");
    const utterance = new SpeechSynthesisUtterance([title, copy.detail, copy.progress].filter(Boolean).join(" "));
    utterance.voice = voice;
    utterance.lang = voice.lang;
    utterance.onstart = () => {
      if (speaking.current === utterance) setPlayedCue(cueKey);
    };
    utterance.onend = () => {
      if (speaking.current === utterance) speaking.current = null;
    };
    utterance.onerror = () => {
      if (speaking.current !== utterance) return;
      speaking.current = null;
      setSpeechStatus("The cue could not play. Try again or read it above.");
    };
    speaking.current = utterance;
    synthesis.speak(utterance);
  }

  async function listen(range: Passage = passage) {
    const audio = guide.current;
    if (!audio || !song) return;
    const [start, end] = range;
    if (!(start >= 0 && end > start && end <= song.duration + .01)) {
      setError("Choose a valid passage within the reference.");
      return;
    }
    setError("");
    pauseAudio(audio);
    try {
      guideEnd.current = end;
      audio.currentTime = start;
      await audio.play();
    } catch {
      guideEnd.current = null;
      setError("The reference audio could not play. Please retry.");
    }
  }

  async function submit(candidate?: Candidate, file = take.file) {
    if (!detail || locked || (candidate ? !latest : !file)) return;
    const body = new FormData();
    body.set("agents", settings.agents ? "on" : "off");
    if (candidate && latest) {
      body.set("previousAttemptId", latest.id);
      body.set("choiceStart", String(candidate.start));
      body.set("choiceEnd", String(candidate.end));
    } else if (file) {
      body.set("audio", file);
      body.set("start", String(passage[0]));
      body.set("end", String(passage[1]));
      body.set("shift", settings.shift);
      body.set("referenceSa", settings.referenceSa);
      body.set("learnerSa", settings.learnerSa);
    }
    setError("");
    setNotice("");
    setSpeechStatus("");
    pauseAudio();
    setBusy("Listening to your take and preparing feedback…");
    try {
      const item = await api<Attempt>("/api/songs/" + detail.song.id + "/attempts", body);
      setDetail({ ...detail, attempts: [item, ...detail.attempts.filter(prior => prior.id !== item.id)].slice(0, 50) });
      if (!candidate) resetTake();
      setPassage(nextPassage(detail.song, item));
      setNotice("Take saved.");
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy("");
    }
  }

  function record() {
    setNotice("");
    setError("");
    if (take.state === "idle") pauseAudio();
    void take.record(file => { void submit(undefined, file); });
  }

  return <div className="shell">
    <Library songs={songs} selected={song?.id} locked={locked} onOpen={openSong} onCreate={() => dialog.current?.showModal()} />
    <main ref={workspace} className="workspace" onPlayCapture={event => {
      if (event.target instanceof HTMLAudioElement) {
        if (take.state === "idle") pauseAudio(event.target);
        else event.target.pause();
      }
    }}>
      <div className="workspace-inner">
        <header className="eyebrow">VOCAL PRACTICE</header>
        {!song || !detail ? <section className="empty card">
          <Music2 size={30} />
          <h1>{initialLoadFailed ? "Could not open the studio" : busy ? "Opening your studio" : "Start with a song"}</h1>
          {!busy && <button className="primary" onClick={() => initialLoadFailed ? void loadLibrary() : dialog.current?.showModal()}>
            {initialLoadFailed ? "Retry" : "Add reference"}
          </button>}
        </section> : <>
          <h1>{song.title}</h1>
          <p className="song-meta">{song.source === "mix" ? "Estimated vocal" : "Solo voice"} <span>·</span> {stamp(song.duration)}</p>
          <section className="card cue" aria-labelledby="cue-title">
            <p className="eyebrow">YOUR NEXT STEP</p>
            <div lang={copy.language}>
              <h2 id="cue-title">{copy.title}</h2>
              <p className="cue-detail">{copy.detail}</p>
              {copy.progress && <p className="cue-progress">{copy.progress}</p>}
            </div>
            <div className="cue-options actions">
              <label>Cue language <select value={cueLanguage} onChange={event => {
                stopCue();
                setSpeechStatus("");
                setCueLanguage(event.currentTarget.value as CueLanguage);
              }}>
                <option value="en">English</option>
                <option value="hi" lang="hi">हिन्दी</option>
              </select></label>
              <button className="secondary" disabled={locked} onClick={playCue}>
                <Volume2 size={16} /> {playedCue === cueKey ? "Replay cue" : "Play cue"}
              </button>
            </div>
            {cueLanguage !== copy.language && <p className="cue-status">This saved cue is available in English.</p>}
            <p className="cue-status speech-status" role="status">{speechStatus}</p>
            <div className="actions">
              <button className="secondary" disabled={take.state !== "idle"} onClick={() => void listen()}><ListenIcon /> Listen</button>
              <button className="primary" disabled={Boolean(busy || adding || take.state === "requesting" || take.state === "stopping")} onClick={record}>
                {take.state === "recording" ? <><Square size={15} /> Stop recording</> : <><Mic size={17} /> {latest ? "Record again" : "Record take"}</>}
              </button>
              <label className={"upload" + (locked ? " disabled" : "")}><Upload size={16} /> Upload take
                <input key={song.id} ref={fileInput} type="file" disabled={locked} accept="audio/*,video/mp4,.webm,.m4a,.ogg,.flac,.wav,.mp3"
                  onChange={event => { take.setFile(event.currentTarget.files?.[0] ?? null); setError(""); setNotice(""); }} />
              </label>
            </div>
            {marked && <button className="secondary marked" disabled={take.state !== "idle"}
              onClick={() => void listen([marked.start, marked.end])}><PlayIcon /> {marked.kind === "pitch" ? "Listen to the marked note" : "Listen to the marked part"}</button>}
            {busy && <p className="cue-status" role="status">{busy}</p>}
            {error && <p className="error" role="alert">{error}</p>}
            {take.state !== "idle" && <p className="record-state" role="status"><Circle size={12} fill="currentColor" />
              {take.state === "recording" ? "Recording…" : take.state === "requesting" ? "Opening microphone…" : "Finishing recording…"}
            </p>}
            {take.file && <div className="take-preview"><strong>{take.file.name}</strong>
              {take.preview && <audio aria-label="Preview your take" controls src={take.preview} />}
              <button className="primary" disabled={locked} onClick={() => void submit()}>Analyze take</button>
            </div>}
            {latest?.report.status === "ambiguous" && Boolean(latest.report.candidates?.length) && <div className="candidate-list">
              {latest.report.candidates?.map((candidate, index) => <div className="candidate" key={candidate.start}>
                <span>Passage {index + 1} <strong>{stamp(candidate.start)}–{stamp(candidate.end)}</strong></span>
                <button className="secondary" disabled={take.state !== "idle"} aria-label={"Listen to passage " + (index + 1)}
                  onClick={() => void listen([candidate.start, candidate.end])}><PlayIcon /> Listen</button>
                <button className="secondary" disabled={locked} aria-label={"Choose passage " + (index + 1)}
                  onClick={() => void submit(candidate)}>Use passage</button>
              </div>)}
            </div>}
          </section>
          <section className="card reference" aria-labelledby="ref-title">
            <div className="section-heading"><h2 id="ref-title">Reference audio</h2><span>{stamp(passage[0])} – {stamp(passage[1])}</span></div>
            <PitchPlot values={detail.contour} duration={song.duration} passage={passage} marked={marked} />
            <audio key={song.id} aria-label="Reference audio" ref={guide} controls preload="metadata" src={"/audio/" + song.id}
              onTimeUpdate={event => {
                if (guideEnd.current !== null && event.currentTarget.currentTime >= guideEnd.current) {
                  event.currentTarget.pause();
                  guideEnd.current = null;
                }
              }} onPause={() => { guideEnd.current = null; }} />
            <details className="settings">
              <summary>Passage and key settings <SummaryArrow /></summary>
              <div className="settings-grid">
                <label>From (seconds)<input disabled={locked} type="number" min={0} max={song.duration} step="any" value={passage[0]}
                  onChange={event => setPassage([Number(event.target.value), passage[1]])} /></label>
                <label>To (seconds)<input disabled={locked} type="number" min={0} max={song.duration} step="any" value={passage[1]}
                  onChange={event => setPassage([passage[0], Number(event.target.value)])} /></label>
                <label>Key offset (semitones)<input disabled={locked} type="number" min={-24} max={24} step="any" value={settings.shift}
                  onChange={event => setSettings({ ...settings, shift: event.target.value })} /></label>
                <label>Reference Sa (Hz)<input disabled={locked} type="number" min={50} max={1000} step="any" value={settings.referenceSa}
                  onChange={event => setSettings({ ...settings, referenceSa: event.target.value })} /></label>
                <label>Your Sa (Hz)<input disabled={locked} type="number" min={50} max={1000} step="any" value={settings.learnerSa}
                  onChange={event => setSettings({ ...settings, learnerSa: event.target.value })} /></label>
              </div>
              <div className="actions"><button className="secondary" disabled={locked} onClick={() => setPassage([0, song.duration])}>Use full song</button>
                <label className="checkbox"><input type="checkbox" disabled={locked} checked={settings.agents}
                  onChange={event => setSettings({ ...settings, agents: event.target.checked })} /> Use local AI coach if available</label></div>
            </details>
          </section>
          <details className="card history" key={song.id}>
            <summary><History size={18} /> History <span>{detail.attempts.length} {detail.attempts.length === 1 ? "take" : "takes"}</span><SummaryArrow /></summary>
            {!detail.attempts.length && <p>Saved takes will appear here.</p>}
            {detail.attempts.map((item, index) => {
              const historyCue = cueCopy(item.cue, cueLanguage);
              return <details className="history-item" key={item.id}>
                <summary>{index === 0 ? "Latest · " : ""}<strong lang={historyCue.language}>{historyCue.title}</strong>
                  <span>{stamp(item.cue.start)}</span><SummaryArrow />
                </summary>
                <p lang={historyCue.language}>{historyCue.detail}</p>
                {historyCue.progress && <p lang={historyCue.language}>{historyCue.progress}</p>}
                {!historyCue.progress && item.progress && <p lang="en">{item.progress}</p>}
                {typeof item.report.median_cents === "number" && <p>Median pitch difference: {item.report.median_cents} cents</p>}
                <audio aria-label="Saved vocal take" controls preload="none" src={"/audio/" + item.id} />
              </details>;
            })}
          </details>
        </>}
        <p className="status" role="status" aria-live="polite">{song ? notice : busy}</p>
        {!song && error && <p className="error" role="alert">{error}</p>}
      </div>
    </main>
    <ReferenceDialog dialog={dialog} onBusy={setAdding} onSaved={async created => {
      setSongs(list => [created, ...list]);
      await openSong(created.id);
    }} />
  </div>;
}
