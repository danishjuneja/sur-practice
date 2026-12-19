"use client";

import { useEffect, useRef } from "react";
import { Candidate, Passage, stamp } from "./studio-model";

export function PitchPlot({ values, duration, passage, marked }: {
  values: (number | null)[]; duration: number; passage: Passage; marked?: Candidate;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const plot = canvas.current;
    if (!plot || !duration) return;
    const ctx = plot.getContext("2d");
    if (!ctx) return;
    const graph = ctx;
    const target = plot;
    function draw() {
      const width = target.clientWidth;
      const height = target.clientHeight;
      const scale = window.devicePixelRatio;
      target.width = width * scale;
      target.height = height * scale;
      graph.setTransform(scale, 0, 0, scale, 0, 0);
      const left = passage[0] / duration * width;
      const right = passage[1] / duration * width;
      graph.fillStyle = "#f5e5d5";
      graph.fillRect(left, 0, right - left, height);
      if (marked) {
        const start = marked.start / duration * width;
        graph.fillStyle = "#d89c7e";
        graph.fillRect(start, 0, Math.max(3, marked.end / duration * width - start), height);
      }
      graph.strokeStyle = "#e6d9c7";
      graph.lineWidth = 1;
      graph.beginPath();
      for (let step = 1; step < 5; step++) {
        const y = step * height / 5;
        graph.moveTo(0, y);
        graph.lineTo(width, y);
      }
      graph.stroke();
      const voiced = values.filter((value): value is number => value !== null);
      if (!voiced.length) return;
      const low = Math.min(...voiced) - 2;
      const high = Math.max(...voiced) + 2;
      graph.beginPath();
      graph.lineWidth = 1.8;
      graph.strokeStyle = "#9d442a";
      let connected = false;
      values.forEach((pitch, index) => {
        if (pitch === null) {
          connected = false;
          return;
        }
        const x = index * width / Math.max(1, values.length - 1);
        const y = height - (pitch - low) / (high - low) * height;
        if (connected) graph.lineTo(x, y);
        else graph.moveTo(x, y);
        connected = true;
      });
      graph.stroke();
    }
    const resize = new ResizeObserver(draw);
    resize.observe(target);
    draw();
    return () => resize.disconnect();
  }, [duration, passage, marked, values]);

  return <figure className="plot">
    <canvas ref={canvas} role="img" aria-label={"Reference vocal pitch. Practice passage from " + stamp(passage[0]) + " to " + stamp(passage[1]) + (marked ? ". Marked part starts at " + stamp(marked.start) : "")} />
    <figcaption>{[0, 0.25, 0.5, 0.75, 1].map(fraction => <span key={fraction}>{stamp(duration * fraction)}</span>)}</figcaption>
  </figure>;
}
