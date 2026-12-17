import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatPct(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  return `${value.toFixed(1)}%`;
}

export function formatSimilarity(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  return value.toFixed(3);
}

/**
 * Estimates clause count using the same line/sentence heuristic previewed in the UI
 * (excluding blank lines and `## Heading` section markers).
 */
export function estimateClauseCount(text: string): number {
  if (!text.trim()) return 0;
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0 && !line.startsWith('##'));
  let count = 0;
  for (const line of lines) {
    const sentences = line
      .split(/(?<=[.!?।])\s+(?=[A-Z\u0B80-\u0BFF0-9])/)
      .map((s) => s.trim())
      .filter(Boolean);
    count += Math.max(1, sentences.length);
  }
  return count;
}
