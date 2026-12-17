import { EvidencePair, FindingValues } from '@/components/ui/EvidencePair';
import { getRowKey, type ReviewDisposition } from '@/components/audit/ArthAuditView';
import { Scale, ShieldAlert } from 'lucide-react';
import {
  Metadata,
  Card,
  Disclosure,
  CardContent,
  CardHeader,
} from '@/components/ui/primitives';
import {
  getFindingTypeLabel,
  RIGHTS_IMPACT_META,
  SEVERITY_META,
} from '@/lib/labels';

import type {
  AlignmentRow,
  AuditResponse,
  Finding,
  RightsImpact,
} from '@/types/api';

interface ArthRightsViewProps {
  result: AuditResponse;
  dispositions: Record<string, ReviewDisposition>;
}

interface ImpactEntry {
  row: AlignmentRow;
  finding: Finding;
}

const IMPACT_ORDER: RightsImpact[] = [
  'BENEFIT',
  'ELIGIBILITY',
  'OPPORTUNITY',
  'OBLIGATION_SAFETY',
];

export function ArthRightsView({ result, dispositions }: ArthRightsViewProps) {
  if (result.document_type !== 'government') {
    return (
      <Card>
        <CardHeader className="flex items-center gap-2">
          <Scale className="h-4 w-4 text-muted" aria-hidden="true" />
          <h3 className="text-base font-semibold text-ink">
            ArthRights — Disabled in{' '}
            {result.document_type === 'wikipedia' ? 'Wikipedia' : 'General'}{' '}
            Mode
          </h3>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-muted">
          <p>
            Per ArthGuard V2 specification, potential rights-impact labels (
            <code className="text-ink">BENEFIT</code>,{' '}
            <code className="text-ink">OPPORTUNITY</code>,{' '}
            <code className="text-ink">ELIGIBILITY</code>,{' '}
            <code className="text-ink">OBLIGATION_SAFETY</code>) are
            computed and displayed exclusively for{' '}
            <strong className="text-ink">Government Notice</strong> audits.
          </p>
          <p className="text-xs">
            In Wikipedia and General modes,{' '}
            <code>rights_impact</code> is strictly{' '}
            <code>null</code> so coverage gaps and
            encyclopedic differences are never framed as legal or welfare
            entitlement harms.
          </p>
        </CardContent>
      </Card>
    );
  }

  const grouped = new Map<RightsImpact, ImpactEntry[]>();
  for (const impact of IMPACT_ORDER) {
    grouped.set(impact, []);
  }

  const uncertainRows: AlignmentRow[] = [];

  for (const row of result.alignments) {
    if (row.status === 'uncertain') {
      uncertainRows.push(row);
    }
    for (const finding of row.findings) {
      if (finding.rights_impact) {
        grouped.get(finding.rights_impact)?.push({ row, finding });
      }
    }
  }

  const populatedCategories = IMPACT_ORDER.filter(
    (cat) => (grouped.get(cat)?.length ?? 0) > 0,
  );

  return (
    <div className="space-y-5">
      {/* Legal boundary disclaimer */}
      <div
        role="note"
        className="flex items-start gap-3  text-sm text-ink"
      >
        <ShieldAlert
          className="mt-0.5 h-4 w-4 shrink-0 text-saffron"
          aria-hidden="true"
        />
        <div className="space-y-1">
          <p className="font-semibold">
            Potential impact indicators — not legal determinations
          </p>
          <Disclosure title="How impact is assessed">
          <p className="text-xs leading-relaxed text-muted">
            These indicators highlight where discrepancies or missing clauses involve
            benefits, deadlines, eligibility rules, or compliance steps based on
            reviewed bilingual phrase rules applied to original evidence. They
            do not certify legal eligibility, predict actual monetary loss, or
            replace official legal review.
          </p>
          </Disclosure>
        </div>
      </div>

      {populatedCategories.length === 0 ? (
        <Card>
          <CardContent className="py-8 text-center text-sm text-muted">
            No supported government rights-impact categories were flagged in
            this audit response.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {populatedCategories.map((category) => {
            const entries = grouped.get(category) ?? [];
            const meta = RIGHTS_IMPACT_META[category];

            return (
              <Card className={`impact ${category}`} key={category}>
                <CardHeader className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3>{meta.label}</h3>
                    </div>
                    <p className="mt-1 text-xs text-muted">{meta.summary}</p>
                  </div>

                  <Metadata>
                    {entries.length} {entries.length === 1 ? 'item' : 'items'}
                  </Metadata>
                </CardHeader>

                <CardContent className="evidence space-y-3">
                  {entries.map(({ row, finding }, idx) => (
                    <article key={idx}>
                      <Disclosure title={<span className="impact-line">
                        <strong>{getFindingTypeLabel(finding.type, result.document_type)}</strong>
                        <span>{finding.source_value || finding.target_value}
                          {finding.source_value && finding.target_value && ' → ' + finding.target_value}
                        </span>
                      </span>}>
                      <div className="caption">
                        {row.source_id ?? '—'} ↔ {row.target_id ?? '—'} · {SEVERITY_META[finding.severity].label}
                        {' · Review '}{dispositions[getRowKey(row, result.alignments.indexOf(row))] ?? 'pending'}
                      </div>

                      <EvidencePair row={row} result={result} />
                      <div className="finding">
                        <FindingValues finding={finding} />
                      <p>{finding.explanation}</p>
                      </div>
                      </Disclosure>
                    </article>
                  ))}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {uncertainRows.length > 0 && (
        <Disclosure className="supplement" title={`Uncertain alignments excluded from impact review (${uncertainRows.length})`}>
            <p className="text-xs text-muted">
              Rows below the confident alignment threshold are not assigned a
              rights impact unless explicitly supported; confirm alignment in
              ArthAudit first.
            </p>
          <CardContent className="space-y-2">
            {uncertainRows.map((row, idx) => (
              <div
                key={`uncertain-rights-${idx}`}
                className="border-t border-border py-4 text-xs"
              >
                <span className="font-semibold text-saffron">
                  {row.source_id} ↔ {row.target_id}
                </span>
                <EvidencePair row={row} result={result} />
              </div>
            ))}
          </CardContent>
        </Disclosure>
      )}
    </div>
  );
}
