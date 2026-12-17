import { EvidencePair } from '@/components/ui/EvidencePair';
import { Printer } from 'lucide-react';
import { Disclosure, Metadata, Button } from '@/components/ui/primitives';
import {
  getRowKey,
  type ReviewDisposition,
} from '@/components/audit/ArthAuditView';
import {
  DOCUMENT_MODE_META,
  getFindingTypeLabel,
  getStatusLabel,
  LANGUAGE_LABELS,
  RIGHTS_IMPACT_META,
} from '@/lib/labels';
import { formatPct, formatSimilarity } from '@/lib/utils';
import type { AuditRequest, AuditResponse, OperatingMode } from '@/types/api';

interface PrintReportViewProps {
  result: AuditResponse;
  request: AuditRequest;
  operatingMode: OperatingMode;
  isDemoFixture: boolean;
  dispositions: Record<string, ReviewDisposition>;
  onPrint: () => void;
}

export function PrintReportView({
  result,
  request,
  operatingMode,
  isDemoFixture,
  dispositions,
  onPrint,
}: PrintReportViewProps) {
  const modeMeta = DOCUMENT_MODE_META[result.document_type];
  const sourceTitle =
    result.source_title ??
    request.source_title ??
    'Untitled Reference Document';
  const targetTitle =
    result.target_title ?? request.target_title ?? 'Untitled Target Document';
  const sourceUrl = result.source_url ?? request.source_url;
  const targetUrl = result.target_url ?? request.target_url;
  const sourceRev = result.source_revision ?? request.source_revision;
  const targetRev = result.target_revision ?? request.target_revision;

  return (
    <div className="space-y-5">
      <div className="no-print flex flex-wrap items-center justify-between gap-3 ">
        <div>
          <h2 className="text-base font-semibold text-ink">
            Evidence report
          </h2>
          <p className="text-xs text-muted">
            Includes document provenance, coverage metrics, original
            side-by-side evidence, reviewer dispositions, and system
            limitations.
          </p>
        </div>
        <Button variant="primary" onClick={onPrint}>
          <Printer className="h-4 w-4" aria-hidden="true" />
          <span>Print / Save as PDF</span>
        </Button>
      </div>

      <article className="publication">
        {/* Report Header */}
        <header className="border-b border-border pb-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs text-muted">
                ArthGuard   /   Evidence dossier
              </p>
              <h1 className="mt-1 text-2xl font-semibold text-ink">
                {modeMeta.label} Audit Report
              </h1>
            </div>
            <div className="flex flex-wrap gap-2">
              <Metadata>
                {isDemoFixture
                  ? 'Synthetic demo fixture'
                  : operatingMode === 'live'
                    ? 'Live API audit'
                    : 'Demo fixture'}
              </Metadata>
              <Metadata>
                {result.source_language.toUpperCase()} →{' '}
                {result.target_language.toUpperCase()}
              </Metadata>
            </div>
          </div>
          <p className="mt-2 text-xs text-muted">{modeMeta.disclaimer}</p>
        </header>

        {/* Provenance Table */}
        <Disclosure className="chapter" title="1. Document Provenance">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className=" text-xs">
              <div className="font-semibold text-ink">
                Reference ({LANGUAGE_LABELS[result.source_language]})
              </div>
              <div className="mt-1 text-ink">{sourceTitle}</div>
              {sourceRev && (
                <div className="mt-0.5 text-muted">
                  Revision/Date: {sourceRev}
                </div>
              )}
              {sourceUrl && (
                <div className="mt-0.5 break-all text-xs text-muted">
                  URL: {sourceUrl}
                </div>
              )}
            </div>
            <div className=" text-xs">
              <div className="font-semibold text-ink">
                Target ({LANGUAGE_LABELS[result.target_language]})
              </div>
              <div className="mt-1 text-ink">{targetTitle}</div>
              {targetRev && (
                <div className="mt-0.5 text-muted">
                  Revision/Date: {targetRev}
                </div>
              )}
              {targetUrl && (
                <div className="mt-0.5 break-all text-xs text-muted">
                  URL: {targetUrl}
                </div>
              )}
            </div>
          </div>
        </Disclosure>

        {/* Coverage Summary */}
        <Disclosure className="chapter" title="2. Directional coverage estimates" initial>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div className=" text-xs">
              <div className="text-muted">Language Equity Index</div>
              <div className="mt-0.5 text-lg font-semibold text-ink">
                {formatPct(result.coverage.reference_pct)}
              </div>
              <div className="text-xs text-muted">
                {result.coverage.matched_count}/{result.coverage.source_total}
              </div>
            </div>
            <div className=" text-xs">
              <div className="text-muted">Target Coverage</div>
              <div className="mt-0.5 text-lg font-semibold text-ink">
                {formatPct(result.coverage.target_pct)}
              </div>
              <div className="text-xs text-muted">
                {result.coverage.matched_count}/{result.coverage.target_total}
              </div>
            </div>
            <div className=" text-xs">
              <div className="text-muted">Uncertain (Excluded from M)</div>
              <div className="mt-0.5 text-lg font-semibold text-saffron">
                {result.coverage.uncertain_count}
              </div>
            </div>
            <div className=" text-xs">
              <div className="text-muted">Missing / Extra</div>
              <div className="mt-0.5 text-lg font-semibold text-ink">
                {result.coverage.missing_source_counterpart_count} /{' '}
                {result.coverage.extra_target_count}
              </div>
            </div>
          </div>

          {result.coverage.sections.length > 0 && (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-subtle">
                    <th className="px-2.5 py-1.5 font-semibold">
                      Marked Reference Section
                    </th>
                    <th className="px-2.5 py-1.5 font-semibold">Matched</th>
                    <th className="px-2.5 py-1.5 font-semibold">Total</th>
                    <th className="px-2.5 py-1.5 font-semibold">Coverage</th>
                  </tr>
                </thead>
                <tbody>
                  {result.coverage.sections.map((s) => (
                    <tr key={s.section} className="border-b border-border">
                      <td className="px-2.5 py-1.5">{s.section}</td>
                      <td className="px-2.5 py-1.5">
                        {s.matched_count}
                      </td>
                      <td className="px-2.5 py-1.5">
                        {s.source_total}
                      </td>
                      <td className="px-2.5 py-1.5">
                        {formatPct(s.reference_pct)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Disclosure>

        {/* Evidence Table */}
        <Disclosure className="chapter" title="3. Original evidence &amp; findings">
          <div className="space-y-2.5">
            {result.alignments.map((row, idx) => {
              const key = getRowKey(row, idx);
              const disp = dispositions[key] ?? 'pending';
              return (
                <div
                  key={key}
                  className="print-break-inside-avoid record text-xs"
                >
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 border-b border-border pb-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">
                        {row.source_id ?? '—'} ↔ {row.target_id ?? '—'}
                      </span>
                      <span className="font-semibold text-ink">
                        {getStatusLabel(row.status, result.document_type)}
                      </span>
                      {row.similarity !== null && (
                        <span className="text-muted">
                          Cosine {formatSimilarity(row.similarity)}
                        </span>
                      )}
                    </div>
                    <span className="text-xs text-muted">
                      Reviewer: {disp}
                    </span>
                  </div>

                  <EvidencePair row={row} result={result} />
                  {row.findings.length > 0 && (
                    <ul className="mt-2 space-y-1 border-t border-border pt-2">
                      {row.findings.map((f, fIdx) => (
                        <li key={fIdx} className="text-ink">
                          <span className="font-semibold">
                            {f.severity} ·{' '}
                            {getFindingTypeLabel(f.type, result.document_type)}:
                          </span>{' '}
                          {f.explanation}
                          {(f.source_value || f.target_value) && (
                            <span className="ml-1 text-xs text-muted">
                              ({f.source_value ?? '—'} vs{' '}
                              {f.target_value ?? '—'})
                            </span>
                          )}
                          {result.document_type === 'government' &&
                            f.rights_impact && (
                              <span className="ml-1 font-semibold text-accent">
                                · Potential impact:{' '}
                                {RIGHTS_IMPACT_META[f.rights_impact].label}
                              </span>
                            )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              );
            })}
          </div>
        </Disclosure>

        {/* Warnings & Limitations */}
        <Disclosure className="chapter" title="4. Warnings &amp; Methodological Limitations">
          <ul className="list-inside list-disc space-y-1">
            {result.warnings.map((w, idx) => (
              <li key={idx} className="text-ink">
                {w}
              </li>
            ))}
            <li>
              Coverage is a directional one-to-one alignment estimate, not a
              measure of translation accuracy, human comprehension, or factual
              truth.
            </li>
            <li>
              Rows without findings indicate no supported deterministic rule
              triggered; they do not certify equivalence.
            </li>
            <li>
              One-to-one clause matching in V2 MVP may mark split or merged
              sentences as uncertain or unmatched; human review is required.
            </li>
            <li>
              Rights-impact tags (government mode only) are advisory indicators
              and never legal determinations.
            </li>
          </ul>
        </Disclosure>
      </article>
    </div>
  );
}
