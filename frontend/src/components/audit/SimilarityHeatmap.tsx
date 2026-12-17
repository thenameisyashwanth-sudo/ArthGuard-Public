import { useState } from 'react';
import {
  Card,
  CardContent,
  CardHeader,
  Metadata,
} from '@/components/ui/primitives';
import { cn, formatSimilarity } from '@/lib/utils';
import type { AlignmentRow, Clause } from '@/types/api';

interface SimilarityHeatmapProps {
  sourceLanguage: string;
  targetLanguage: string;
  sourceClauses: Clause[];
  targetClauses: Clause[];
  matrix: number[][];
  alignments: AlignmentRow[];
}

function cellTone(score: number): string {
  if (score >= 0.85) return 'bg-[#233D60] text-white';
  if (score >= 0.8) return 'bg-[#4A6586] text-white';
  if (score >= 0.65) return 'bg-[#CBD9E8] text-[#222222]';
  if (score >= 0.45) return 'bg-[#EAEAEA] text-[#232323]';
  return 'bg-[#FAFAFA] text-[#4A6586]';
}

export function SimilarityHeatmap({
  sourceLanguage,
  targetLanguage,
  sourceClauses,
  targetClauses,
  matrix,
  alignments,
}: SimilarityHeatmapProps) {
  const [selectedCell, setSelectedCell] = useState<{
    sIdx: number;
    tIdx: number;
  } | null>(() => {
    // Default to first matched or highest scoring pair if available
    const firstPaired = alignments.find((a) => a.source_id && a.target_id);
    if (firstPaired) {
      const sIdx = sourceClauses.findIndex(
        (c) => c.id === firstPaired.source_id,
      );
      const tIdx = targetClauses.findIndex(
        (c) => c.id === firstPaired.target_id,
      );
      if (sIdx >= 0 && tIdx >= 0) return { sIdx, tIdx };
    }
    return sourceClauses.length > 0 && targetClauses.length > 0
      ? { sIdx: 0, tIdx: 0 }
      : null;
  });

  if (sourceClauses.length === 0 || targetClauses.length === 0) {
    return null;
  }

  const pairMap = new Map<string, AlignmentRow>();
  for (const row of alignments) {
    if (row.source_id && row.target_id) {
      pairMap.set(`${row.source_id}:${row.target_id}`, row);
    }
  }

  const activeScore =
    selectedCell &&
    matrix[selectedCell.sIdx] &&
    typeof matrix[selectedCell.sIdx][selectedCell.tIdx] === 'number'
      ? matrix[selectedCell.sIdx][selectedCell.tIdx]
      : null;
  const activeSource = selectedCell ? sourceClauses[selectedCell.sIdx] : null;
  const activeTarget = selectedCell ? targetClauses[selectedCell.tIdx] : null;
  const activeAlignment =
    activeSource && activeTarget
      ? (pairMap.get(`${activeSource.id}:${activeTarget.id}`) ?? null)
      : null;

  return (
    <Card className="print-break-inside-avoid">
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-ink">
            Semantic Similarity Matrix ({sourceClauses.length} ×{' '}
            {targetClauses.length})
          </h3>
          <p className="text-xs text-muted">
            Cosine similarity in [-1, 1] from Param 2 embeddings. High
            similarity does not certify factual or numerical equivalence.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <span className="inline-flex items-center gap-1">
            <span className="h-3 w-3 rounded-sm bg-[#4A6586]" /> ≥ 0.80
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-3 w-3 rounded-sm bg-[#CBD9E8]" /> 0.65–0.79
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-3 w-3 rounded-sm bg-neutral-200" /> &lt; 0.65
          </span>
          <span className="inline-flex items-center gap-1">
            {' '}
            ✓ Matched
          </span>
          <span>? Uncertain</span>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="overflow-x-auto">
          <table className="matrix w-full border-collapse text-sm">
            <thead>
              <tr>
                <th className="border border-border bg-subtle px-2.5 py-1.5 text-left font-semibold text-muted">
                  Ref \ Tgt
                </th>
                {targetClauses.map((tc) => (
                  <th
                    key={tc.id}
                    scope="col"
                    title={tc.text}
                    className="min-w-[64px] border border-border bg-subtle px-2 py-1.5 text-center font-semibold text-ink"
                  >
                    {tc.id}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sourceClauses.map((sc, sIdx) => (
                <tr key={sc.id}>
                  <th
                    scope="row"
                    title={sc.text}
                    className="border border-border bg-subtle px-2.5 py-1.5 text-left font-semibold text-ink"
                  >
                    {sc.id}
                  </th>
                  {targetClauses.map((tc, tIdx) => {
                    const score = matrix[sIdx]?.[tIdx];
                    const paired = pairMap.get(`${sc.id}:${tc.id}`);
                    const isSelected =
                      selectedCell?.sIdx === sIdx &&
                      selectedCell?.tIdx === tIdx;

                    return (
                      <td
                        key={`${sc.id}-${tc.id}`}
                        className="border border-border p-0.5"
                      >
                        <button
                          type="button"
                          onFocus={() => setSelectedCell({ sIdx, tIdx })}
                          onClick={() => setSelectedCell({ sIdx, tIdx })}
                          aria-pressed={isSelected}
                          title={`${sc.id} × ${tc.id} · ${formatSimilarity(score)} · ${paired?.status ?? 'unpaired'}`}
                          aria-label={`Inspect similarity between ${sc.id} and ${tc.id}: ${formatSimilarity(score)}, ${paired?.status ?? "unpaired"}`}
                          className={cn(
                            'flex h-9 w-full min-w-[60px] items-center justify-center rounded-sm text-xs tabular-nums transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                            typeof score === 'number'
                              ? cellTone(score)
                              : 'bg-subtle text-muted',
                            isSelected && 'selected',
                          )}
                        >
                          {formatSimilarity(score)}
                          {paired && <span aria-hidden="true">{paired.status === 'matched' ? '✓' : '?'}</span>}
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {activeSource && activeTarget && (
          <div className="inspection">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold text-ink">
                  {activeSource.id} ↔ {activeTarget.id}
                </span>
                <Metadata>
                  Cosine: {formatSimilarity(activeScore)}
                </Metadata>
                {activeAlignment ? (
                  <Metadata>
                    {activeAlignment.status === 'matched'
                      ? 'Selected 1-to-1 Match'
                      : 'Paired (Uncertain)'}
                  </Metadata>
                ) : (
                  <Metadata>
                    Not paired in optimal assignment
                  </Metadata>
                )}
              </div>
            </div>
            <div className="pair">
              <div>
                <div className="mb-0.5 text-xs font-semibold text-muted">
                  Reference ({activeSource.id})
                </div>
                <p lang={sourceLanguage}>{activeSource.text}</p>
              </div>
              <div>
                <div className="mb-0.5 text-xs font-semibold text-muted">
                  Target ({activeTarget.id})
                </div>
                <p lang={targetLanguage}>{activeTarget.text}</p>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
