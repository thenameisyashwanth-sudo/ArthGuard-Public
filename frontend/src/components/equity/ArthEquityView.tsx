import { Info, Layers } from 'lucide-react';

import {
  Metadata,
  Disclosure,
  CardContent,
  CardHeader,
} from '@/components/ui/primitives';
import { formatPct } from '@/lib/utils';
import type { AuditResponse } from '@/types/api';

interface ArthEquityViewProps {
  result: AuditResponse;
}

export function ArthEquityView({ result }: ArthEquityViewProps) {
  const { coverage } = result;
  const isWikipedia = result.document_type === 'wikipedia';

  const extraClauses = result.alignments.filter(
    (a) => a.status === 'extra_target',
  );

  return (
    <div className="space-y-5">
      <div className="directions">
        {(['source', 'target'] as const).map((side) => {
          const source = side === 'source';
          const clauses = source
            ? result.source_clauses
            : result.target_clauses;
          const lang = source ? result.source_language : result.target_language;
          const pct = source ? coverage.reference_pct : coverage.target_pct;
          return (
            <section key={side}>
              <div className="caption">{source ? 'Reference' : 'Target'} · {lang === 'ta' ? 'Tamil' : 'English'}</div>
              <h3>{source ? 'Language Equity Index' : 'Reverse coverage'}</h3>
              <div className="reading">
                <strong>{formatPct(pct)}</strong>
                <span>
                  {coverage.matched_count} of{' '}
                  {clauses.length} clauses matched
                </span>
              </div>
              <div className="strip">
                {clauses.map((c) => {
                  const row = result.alignments.find(
                    (a) => (source ? a.source_id : a.target_id) === c.id,
                  );
                  const description =
                    c.id +
                    ' · ' +
                    row?.status.replaceAll('_', ' ') +
                    ' · ' +
                    c.text;
                  return (
                    <span
                      tabIndex={0}
                      key={c.id}
                      className={row?.status}
                      aria-label={description}
                    >
                      <span role="tooltip">{description}</span>
                    </span>
                  );
                })}
              </div>
              <div className="key">
                <span>Matched {coverage.matched_count}</span>
                <span>Uncertain {coverage.uncertain_count}</span>
                <span>
                  {source
                    ? isWikipedia
                      ? 'Knowledge gaps'
                      : 'Missing'
                    : isWikipedia
                      ? 'Additional knowledge'
                      : 'Extra'}{' '}
                  {source
                    ? coverage.missing_source_counterpart_count
                    : coverage.extra_target_count}
                </span>
              </div>
            </section>
          );
        })}
      </div>
      <div
        role="note"
        className="flex items-start gap-3  text-sm text-ink"
      >
        <Info
          className="mt-0.5 h-4 w-4 shrink-0 text-accent"
          aria-hidden="true"
        />
        <div className="space-y-1">
          <p className="font-semibold">
            Alignment-based coverage estimate — not translation accuracy
          </p>
          <Disclosure title="How coverage is calculated">
          <p className="text-xs leading-relaxed text-muted">
            Language Equity Index equals{' '}
            <code className="text-ink">100 × M / S</code> (matched
            one-to-one clauses divided by total reference clauses). Uncertain
            alignments are excluded from <code>M</code>{' '}
            but included in denominators <code>S</code>{' '}
            and <code>T</code>. Matched clauses containing
            conflicting amounts or dates remain counted in{' '}
            <code>M</code> and are flagged separately in
            ArthAudit.
          </p>
          </Disclosure>
        </div>
      </div>

      {/* Section-level coverage (ONLY when present in response) */}
      <Disclosure className="supplement" title={`Coverage by section (${coverage.sections.length})`}>
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-accent" aria-hidden="true" />
            <div>
              <h3 className="text-base font-semibold text-ink">
                Reference Section Coverage
              </h3>
              <p className="text-xs text-muted">
                Derived strictly from explicit{' '}
                <code>## Heading</code> markers in the
                reference document—never AI-generated topics.
              </p>
            </div>
          </div>
          <Metadata>
            {coverage.sections.length} marked sections
          </Metadata>
        </CardHeader>

        <CardContent>
          {coverage.sections.length === 0 ? (
            <div className="rounded-md border border-dashed border-border bg-canvas p-5 text-sm text-muted">
              No reference section headings were marked in this document. Per
              ArthGuard specification, section coverage is omitted when headings
              are absent rather than inventing topic categories.
            </div>
          ) : (
            <table className="coverage">
              <thead><tr><th>Section</th><th>Matched</th><th>Coverage</th></tr></thead>
              <tbody>
                {coverage.sections.map(sec => (
                  <tr key={sec.section}>
                    <th scope="row">{sec.section}</th>
                    <td>{sec.matched_count} / {sec.source_total}</td>
                    <td>
                      <div className="measure">
                        {sec.reference_pct != null && <meter min={0} max={100} value={sec.reference_pct} aria-label={sec.section} />}
                        {formatPct(sec.reference_pct)}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Disclosure>

      {/* Target-only content separated */}
      {extraClauses.length > 0 && (
        <Disclosure className="supplement" title={`Additional ${isWikipedia ? 'knowledge' : 'target clauses'} (${extraClauses.length})`}>
          <CardHeader>
            <h3 className="text-base font-semibold text-ink">
              {isWikipedia
                ? 'Additional Knowledge in Target Article'
                : 'Additional Target-Only Content'}
            </h3>
            <p className="text-xs text-muted">
              Clauses present only in the target document ({extraClauses.length}
              ). Shown separately from reference coverage.
            </p>
          </CardHeader>
          <CardContent className="space-y-2">
            {extraClauses.map((row, idx) => (
              <div
                key={`extra-${row.target_id ?? idx}`}
                className="border-t border-border py-3 text-sm"
              >
                <div className="mb-1 text-xs font-semibold text-muted">
                  Target Clause {row.target_id}
                </div>
                <p
                  className={
                    result.target_language === 'ta'
                      ? 'font-tamil text-ink'
                      : 'text-ink'
                  }
                >
                  {row.target_text}
                </p>
              </div>
            ))}
          </CardContent>
        </Disclosure>
      )}
    </div>
  );
}
