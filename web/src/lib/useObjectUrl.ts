"use client";

import { useEffect, useMemo } from "react";

/** A temporary browser URL for a local file (to preview it), released when the file changes. */
export function useObjectUrl(file: File | null): string | null {
  const url = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => {
    if (url) URL.revokeObjectURL(url); // free the memory the preview held
  }, [url]);
  return url;
}
