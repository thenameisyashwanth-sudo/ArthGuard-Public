import { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { EvidencePair, FindingValues } from '@/components/ui/EvidencePair';
import {
  Button,
  Card,
  Disclosure,
  CardContent,
  CardHeader,
} from '@/components/ui/primitives';
import { SimilarityHeatmap } from '@/components/audit/SimilarityHeatmap';
import {
  getFindingTypeLabel,
  getStatusLabel,
  RIGHTS_IMPACT_META,
  SEVERITY_META,
} from '@/lib/labels';
import { formatSimilarity } from '@/lib/utils';
import type {
  AlignmentRow,
  AlignmentStatus,
  AuditResponse,
  FindingSeverity,
  FindingType,
} from '@/types/api';

export type ReviewDisposition = 'pending' | 'confirmed' | 'dismissed';

interface ArthAuditViewProps {
  result: AuditResponse;
  dispositions: Record<string, ReviewDisposition>;
  onSetDisposition: (rowKey: string, value: ReviewDisposition) => void;
}

export function getRowKey(row: AlignmentRow, index: number): string {
  return `${row.source_id ?? 'none'}-${row.target_id ?? 'none'}-${index}`;
}

export function ArthAuditView({
  result,
  dispositions,
  onSetDisposition,
}: ArthAuditViewProps) {
  const [statusFilter, setStatusFilter] = useState<AlignmentStatus | 'all'>(
    'all',
  );
  const [severityFilter, setSeverityFilter] = useState<FindingSeverity | 'all'>(
    'all',
  );
  const [typeFilter, setTypeFilter] = useState<FindingType | 'all'>('all');
  const [searchQuery, setSearchQuery] = useState('');

  const findingSummary = useMemo(() => {
    const counts: Record<FindingType, number> = {
      AMOUNT_MISMATCH: 0,
      DATE_MISMATCH: 0,
      NUMBER_MISMATCH: 0,
      ELIGIBILITY_MISMATCH: 0,
      MISSING_CLAUSE: 0,
      EXTRA_CLAUSE: 0,
      REVIEW_REQUIRED: 0,
    };
    for (const row of result.alignments) {
      for (const finding of row.findings) {
        counts[finding.type] += 1;
      }
    }
    return counts;
  }, [result.alignments]);

  const filteredAlignments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return result.alignments
      .map((row, index) => ({ row, key: getRowKey(row, index) }))
      .filter(({ row }) => {
        if (statusFilter !== 'all' && row.status !== statusFilter) return false;
        if (
          severityFilter !== 'all' &&
          !row.findings.some((f) => f.severity === severityFilter)
        ) {
          return false;
        }
        if (
          typeFilter !== 'all' &&
          !row.findings.some((f) => f.type === typeFilter)
        ) {
          return false;
        }
        if (query) {
          const haystack = [
            row.source_id,
            row.target_id,
            row.source_text,
            row.target_text,
            ...row.findings.map(
              (f) =>
                `${f.explanation} ${f.source_value ?? ''} ${f.target_value ?? ''}`,
            ),
          ]
            .filter(Boolean)
            .join(' ')
            .toLowerCase();
          if (!haystack.includes(query)) return false;
        }
        return true;
      });
  }, [
    result.alignments,
    statusFilter,
    severityFilter,
    typeFilter,
    searchQuery,
  ]);

  const findingOptions: Array<{
    type: FindingType;
    label: string;
    count: number;
  }> = [
    {
      type: 'AMOUNT_MISMATCH',
      label:
        result.document_type === 'government'
          ? 'Amount discrepancy'
          : 'Amount difference',
      count: findingSummary.AMOUNT_MISMATCH,
    },
    {
      type: 'DATE_MISMATCH',
      label:
        result.document_type === 'government'
          ? 'Deadline / date discrepancy'
          : 'Date difference',
      count: findingSummary.DATE_MISMATCH,
    },
    {
      type: 'ELIGIBILITY_MISMATCH',
      label:
        result.document_type === 'government'
          ? 'Eligibility discrepancy'
          : 'Scope / condition difference',
      count: findingSummary.ELIGIBILITY_MISMATCH,
    },
    {
      type: 'NUMBER_MISMATCH',
      label:
        result.document_type === 'government'
          ? 'Numerical discrepancy'
          : 'Numerical difference',
      count: findingSummary.NUMBER_MISMATCH,
    },
    {
      type: 'MISSING_CLAUSE',
      label: getFindingTypeLabel('MISSING_CLAUSE', result.document_type),
      count: findingSummary.MISSING_CLAUSE,
    },
    {
      type: 'EXTRA_CLAUSE',
      label: getFindingTypeLabel('EXTRA_CLAUSE', result.document_type),
      count: findingSummary.EXTRA_CLAUSE,
    },
    {
      type: 'REVIEW_REQUIRED',
      label: getFindingTypeLabel('REVIEW_REQUIRED', result.document_type),
      count: findingSummary.REVIEW_REQUIRED,
    },
  ];

  const [showFilters, setShowFilters] = useState(false);
  const filterCount = [statusFilter, typeFilter, severityFilter].filter(value => value !== 'all').length
    + Number(Boolean(searchQuery));
  const [technical, setTechnical] = useState(false);
  const conflicts = result.alignments.flatMap(row =>
    row.findings.filter(f => row.status === 'matched' && f.source_value && f.target_value && f.source_value !== f.target_value)
      .map(finding => ({ row, finding })),
  );
  const featured = conflicts.find(c => c.finding.type === 'AMOUNT_MISMATCH') ?? conflicts[0];
  const displayValue = (value: string | null) => value?.replace(
    /^(\d+) INR$/, (_, digits: string) => 'Rs. ' + BigInt(digits).toLocaleString('en-IN'),
  );
  const rank = (row: AlignmentRow) => row === featured?.row ? 0
    : row.findings.some(f => f.severity === 'high') ? 1
    : row.findings.length ? 2 : 3;
  const isWikipedia = result.document_type === 'wikipedia';

  return (
    <div className="audit">
      <section aria-label="Finding summary" className="summary">
        <div className="totals">
          <div><b>{result.alignments.length}</b>Evidence rows</div>
          <div><b>{result.coverage.matched_count}</b>Matched clauses</div>
          <div><b>{Object.values(findingSummary).reduce((a, b) => a + b, 0)}</b>Findings</div>
        </div>
        {featured && (
          <div className="highlight">
            <span>{getFindingTypeLabel(featured.finding.type, result.document_type)}</span>
            <strong>{displayValue(featured.finding.source_value)} → <em>{displayValue(featured.finding.target_value)}</em></strong>
            <span>Matched meaning, different values</span>
          </div>
        )}
      </section>
      <div className="analysis-switch" role="group" aria-label="Audit view">
        <button aria-pressed={!technical} onClick={() => setTechnical(false)}>Evidence review</button>
        <button aria-pressed={technical} onClick={() => setTechnical(true)}>Similarity matrix</button>
      </div>
      <div hidden={technical} className="review-sheet">
      <button className="mobile-filter" aria-expanded={showFilters} aria-controls="review-filters"
        onClick={() => setShowFilters(value => !value)}>
        <Search size={15} aria-hidden />
        Search and filter{filterCount > 0 && ' (' + filterCount + ')'}
        <span>{showFilters ? 'Hide' : 'Show'}</span>
      </button>
      <Card id="review-filters" className="filters">
        <CardContent>
          <div className="tabs" role="group" aria-label="Alignment status">
            {(
              [
                ['all', 'All'],
                ['matched', 'Matched'],
                ['uncertain', 'Uncertain'],
                ['missing_target', isWikipedia ? 'Knowledge gap' : 'Missing'],
                [
                  'extra_target',
                  isWikipedia ? 'Additional knowledge' : 'Extra',
                ],
              ] as Array<[AlignmentStatus | 'all', string]>
            ).map(([value, label]) => (
              <button
                key={value}
                aria-pressed={statusFilter === value}
                type="button"
                onClick={() => setStatusFilter(value)}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="criteria">
            <select
              aria-label="Filter by finding type"
              value={typeFilter}
              onChange={e => setTypeFilter(e.target.value as FindingType | 'all')}
            >
              <option value="all">All findings</option>
              {findingOptions.map(card => (
                <option key={card.type} value={card.type}>{card.label} ({card.count})</option>
              ))}
            </select>
            <label className="text-xs font-medium text-muted">
              <select
                aria-label="Filter by severity"
                value={severityFilter}
                onChange={(e) =>
                  setSeverityFilter(e.target.value as FindingSeverity | 'all')
                }
              >
                <option value="all">All severities</option>
                <option value="high">High priority</option>
                <option value="medium">Medium</option>
                <option value="info">Informational</option>
              </select>
            </label>

            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-3 h-3.5 w-3.5 text-muted"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search evidence…"
                aria-label="Search clauses or findings"
                className="pl-8"
              />
            </div>

            {filterCount > 0 && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setStatusFilter('all');
                  setSeverityFilter('all');
                  setTypeFilter('all');
                  setSearchQuery('');
                }}
              >
                Reset filters
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="review-heading">
          <span>Showing {filteredAlignments.length} of {result.alignments.length} rows</span>
          {isWikipedia && (
            <span className="metadata">
              Wikipedia Mode: Gaps ≠ Translation Errors
            </span>
          )}
        </CardHeader>

        <CardContent className="evidence space-y-3">
          {filteredAlignments.length === 0 ? (
            <div className="rounded-md border border-dashed border-border p-8 text-center text-sm text-muted">
              No alignment rows match the active filters.
            </div>
          ) : (
            [...filteredAlignments].sort((a, b) => rank(a.row) - rank(b.row)).map(({ row, key }) => {
              const disposition = dispositions[key] ?? 'pending';
              const first = row === featured?.row ? featured.finding : row.findings.find(f => f.severity === 'high') ?? row.findings[0];
              const status = getStatusLabel(row.status, result.document_type);
              return (
                <article key={key}>
                  <Disclosure title={
                    <span className="finding-line">
                      <strong className={first?.severity === 'high' ? 'critical' : ''}>
                        {first ? getFindingTypeLabel(first.type, result.document_type) : status}
                        {row.findings.length > 1 && ' +' + (row.findings.length - 1)}
                      </strong>
                      <span className="preview">
                        {first?.source_value && first.target_value
                          ? displayValue(first.source_value) + ' → ' + displayValue(first.target_value)
                          : first?.source_value || first?.target_value || row.source_text || row.target_text}
                      </span>
                      <small>{disposition !== 'pending' ? disposition : first ? SEVERITY_META[first.severity].label : 'No flags'}</small>
                    </span>
                  }>
                  <div className="caption">
                    {[row.source_id, row.target_id].filter(Boolean).join(' ↔ ')}
                    {row.similarity !== null && ' · Cosine ' + formatSimilarity(row.similarity)}
                    {first && row.status === 'matched' && ' · ' + status}
                  </div>
                  <EvidencePair row={row} result={result} />
                  {row.findings.map((finding, index) => (
                    <div className="finding" key={index}>
                      {finding !== first && <h4>{getFindingTypeLabel(finding.type, result.document_type)}</h4>}
                      <FindingValues finding={finding} />
                      <p>{finding.explanation}</p>
                      <div className="caption">
                        {SEVERITY_META[finding.severity].label}
                        {result.document_type === 'government' && finding.rights_impact &&
                          ' · Potential impact · ' + RIGHTS_IMPACT_META[finding.rights_impact].label}
                      </div>
                    </div>
                  ))}
                  <footer>
                    <span>{!first && row.status === 'matched' && 'No discrepancy flagged · '}
                      {disposition === 'pending' ? 'Pending review' : disposition === 'confirmed' ? 'Confirmed' : 'Dismissed'}
                    </span>
                    <div role="group" aria-label="Local reviewer disposition">
                      {(['dismissed', 'confirmed'] as const).map(value => (
                        <button key={value} aria-pressed={disposition === value}
                          onClick={() => onSetDisposition(key, disposition === value ? 'pending' : value)}>
                          {disposition === value ? 'Undo' : value === 'confirmed' ? 'Confirm' : 'Dismiss'}
                        </button>
                      ))}
                    </div>
                  </footer>
                  </Disclosure>
                </article>
              );
            })
          )}
        </CardContent>
      </Card>

      <p className="caption review-note">A match without a flagged difference does not certify equivalence.</p>
      </div>
      <div hidden={!technical} className="matrix-sheet">
      <SimilarityHeatmap
        sourceLanguage={result.source_language}
        targetLanguage={result.target_language}
        sourceClauses={result.source_clauses}
        targetClauses={result.target_clauses}
        matrix={result.similarity_matrix}
        alignments={result.alignments}
      />
      </div>
    </div>
  );
}
