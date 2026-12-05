"use client";

import { useState } from "react";

import { checkFile } from "@/lib/api";

/**
 * Drag-and-drop video picker. Keyboard and screen-reader friendly: the real <input type="file"> stays
 * in the page (visually hidden but focusable), so Tab reaches it and Enter/Space opens the file picker.
 */
export default function Dropzone({ id, label, file, onFile, disabled, compact }: {
  id: string;
  label: string;
  file: File | null;
  onFile: (f: File | null, error: string | null) => void;
  disabled?: boolean;
  compact?: boolean;
}) {
  const [over, setOver] = useState(false);

  const take = (f: File | undefined) => {
    if (!f) return;
    const error = checkFile(f);
    onFile(error ? null : f, error);
  };

  return (
    <label
      htmlFor={id}
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        if (!disabled) take(e.dataTransfer.files?.[0]);
      }}
      className={`group relative flex cursor-pointer flex-col justify-between rounded-2xl border border-dashed p-6 transition-colors focus-within:border-accent focus-within:outline focus-within:outline-2 focus-within:outline-offset-4 focus-within:outline-accent ${
        compact ? "min-h-[150px]" : "min-h-[210px]"
      } ${over ? "border-accent bg-accent/5" : "border-paper/25 hover:border-paper/60"} ${disabled ? "pointer-events-none opacity-50" : ""}`}
    >
      <input
        id={id}
        type="file"
        accept="video/mp4,video/quicktime,.mp4,.mov"
        className="sr-only"
        disabled={disabled}
        onChange={(e) => take(e.target.files?.[0])}
      />
      <span className="label">{label}</span>
      {file ? (
        <span className="mt-6 block">
          <span className="block truncate text-xl">{file.name}</span>
          <span className="num mt-1 block text-sm text-muted">
            {(file.size / 1024 / 1024).toFixed(1)} MB · click or drop to replace
          </span>
        </span>
      ) : (
        <span className="mt-6 block">
          <span className="block text-2xl md:text-3xl">Drop a video here</span>
          <span className="mt-1 block text-muted">or press to choose · .mp4 or .mov · up to 100 MB · 5 to 90 s</span>
        </span>
      )}
    </label>
  );
}
