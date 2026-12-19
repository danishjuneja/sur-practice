"use client";

import { ArrowDown, AudioLines, Headphones, Music2, Play, Plus } from "lucide-react";
import { FormEvent, useState } from "react";
import { api, message, Song, stamp } from "./studio-model";

export function Library({ songs, selected, locked, onOpen, onCreate }: {
  songs: Song[]; selected?: string; locked: boolean; onOpen: (id: string) => void; onCreate: () => void;
}) {
  return <aside className="library">
    <div className="brand"><span className="brand-icon"><AudioLines size={21} /></span><div>sur<span>.</span><small>Practice studio</small></div></div>
    <p className="library-heading">SONG LIBRARY</p>
    <nav aria-label="Song library">
      {songs.map(song => <button type="button" key={song.id} className="song-button"
        aria-current={song.id === selected ? "true" : undefined} disabled={locked} onClick={() => onOpen(song.id)}>
        <Music2 size={17} /><span>{song.title}<small>{stamp(song.duration)} · {song.source === "mix" ? "Vocal estimate" : "Solo voice"}</small></span>
      </button>)}
      {!songs.length && <p className="library-empty">Your reference songs appear here.</p>}
    </nav>
    <button type="button" className="add-button" disabled={locked} onClick={onCreate}><Plus size={17} /> Add reference</button>
  </aside>;
}

export function ReferenceDialog({ dialog, onSaved, onBusy }: {
  dialog: React.RefObject<HTMLDialogElement | null>; onSaved: (song: Song) => Promise<void>; onBusy: (busy: boolean) => void;
}) {
  const [status, setStatus] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setSaving(true);
    onBusy(true);
    setStatus("Preparing audio and tracking the melody…");
    try {
      const song = await api<Song>("/api/songs", new FormData(form));
      form.reset();
      dialog.current?.close();
      await onSaved(song);
    } catch (error) {
      setStatus(message(error));
    } finally {
      onBusy(false);
      setSaving(false);
    }
  }

  return <dialog ref={dialog} aria-labelledby="reference-title" onClose={() => setStatus("")}
    onCancel={event => { if (saving) event.preventDefault(); }}>
    <form onSubmit={submit}>
      <h2 id="reference-title">Add a reference song</h2>
      <label>Song title<input name="title" maxLength={160} placeholder="e.g. Kahin Door" /></label>
      <label>Reference recording<input type="file" name="audio" accept="audio/*,video/mp4,.webm,.m4a,.ogg,.flac,.wav,.mp3" required /></label>
      <label>Audio source<select name="source"><option value="solo">Solo voice</option><option value="mix">Full mix</option></select></label>
      <p className="dialog-status" role="status">{status}</p>
      <div className="actions">
        <button type="submit" className="primary" disabled={saving}><Plus size={16} /> Add reference</button>
        <button type="button" className="secondary" disabled={saving} onClick={() => dialog.current?.close()}>Cancel</button>
      </div>
    </form>
  </dialog>;
}

export function SummaryArrow() { return <ArrowDown size={16} aria-hidden="true" />; }
export function ListenIcon() { return <Headphones size={17} aria-hidden="true" />; }
export function PlayIcon() { return <Play size={15} aria-hidden="true" />; }
