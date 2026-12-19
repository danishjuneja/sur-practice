"use client";

import { useEffect, useRef, useState } from "react";

export function useTake(onError: (message: string) => void) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [state, setState] = useState<"idle" | "requesting" | "recording" | "stopping">("idle");
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const mounted = useRef(false);

  useEffect(() => {
    if (!file) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      clearTimeout(timer.current);
      stream.current?.getTracks().forEach(track => track.stop());
    };
  }, []);

  async function record(onCaptured: (file: File) => void) {
    if (recorder.current?.state === "recording") {
      setState("stopping");
      recorder.current.stop();
      return;
    }
    setState("requesting");
    try {
      const input = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mounted.current) {
        input.getTracks().forEach(track => track.stop());
        return;
      }
      stream.current = input;
      const capture = new MediaRecorder(input);
      recorder.current = capture;
      const chunks: Blob[] = [];
      let failed = false;
      capture.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      capture.onerror = () => {
        failed = true;
        if (mounted.current) onError("The microphone stopped recording. Try again or upload a take.");
      };
      capture.onstop = () => {
        clearTimeout(timer.current);
        input.getTracks().forEach(track => track.stop());
        stream.current = null;
        recorder.current = null;
        if (!mounted.current) return;
        setState("idle");
        if (!failed && chunks.length) {
          const extension = capture.mimeType.includes("mp4") ? "m4a" : capture.mimeType.includes("ogg") ? "ogg" : "webm";
          const recorded = new File(chunks, "Microphone take." + extension, { type: capture.mimeType });
          setFile(recorded);
          onCaptured(recorded);
        } else if (!failed) {
          onError("No microphone audio was captured. Try again or upload a take.");
        }
      };
      capture.start();
      timer.current = setTimeout(() => {
        if (capture.state === "recording") {
          setState("stopping");
          capture.stop();
        }
      }, 355_000);
      setState("recording");
    } catch {
      stream.current?.getTracks().forEach(track => track.stop());
      stream.current = null;
      if (mounted.current) {
        setState("idle");
        onError("Microphone access is unavailable. Check your browser permissions or upload a take.");
      }
    }
  }

  return { file, setFile, preview, state, record };
}
