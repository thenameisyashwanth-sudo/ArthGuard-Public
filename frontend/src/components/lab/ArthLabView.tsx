import { Beaker, Clock, FileCheck2 } from 'lucide-react';
import { lazy, Suspense } from 'react';
import {
  Metadata,
  Card,
  Disclosure,
  CardContent,
  CardHeader,
} from '@/components/ui/primitives';
import type { EvaluationBundle, EvaluationResultArtifact } from '@/types/api';

const BenchmarkChart = lazy(() => import('./BenchmarkChart'));

interface ArthLabViewProps {
  evaluation: EvaluationBundle;
  isLoading: boolean;
}

const PRELIMINARY_COSINE_OBSERVATIONS: Array<{
  comparison: string;
  cosine: string;
  takeaway: string;
}> = [
  {
    comparison: 'INR 50,000 vs INR 5,000',
    cosine: '0.99792',
    takeaway:
      'Near-identical embedding despite 10× benefit drop; motivates hybrid rules.',
  },
  {
    comparison: 'Education right EN–Tamil',
    cosine: '0.96006',
    takeaway: 'Strong cross-lingual topic proximity for related clauses.',
  },
  {
    comparison: 'Opposite Tamil eligibility',
    cosine: '0.94664',
    takeaway: 'Negated eligibility remains high cosine; rules required.',
  },
  {
    comparison: 'Jan 31 vs Jan 15 (English)',
    cosine: '0.93023',
    takeaway: '16-day deadline shift scores 0.930 in embedding space.',
  },
  {
    comparison: 'Jan 31 vs Jan 15 (Tamil)',
    cosine: '0.91506',
    takeaway: 'Calendar date conflict retains high semantic similarity.',
  },
  {
    comparison: 'Opposite English eligibility',
    cosine: '0.88302',
    takeaway: 'No single cosine cutoff separates equivalent vs opposite.',
  },
  {
    comparison: 'EN vs unrelated weather',
    cosine: '0.49190',
    takeaway: 'Unrelated text falls well below candidate alignment gate.',
  },
];

function formatMetric(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  return value.toFixed(3);
}

function EvaluationArtifactPanel({
  title,
  artifact,
}: {
  title: string;
  artifact: EvaluationResultArtifact | null;
}) {
  if (!artifact || artifact.methods.length === 0) {
    return (
      <Card className="pending">
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-saffron" aria-hidden="true" />
            <h3 className="text-base font-semibold text-ink">
              {title}
            </h3>
          </div>
          <Metadata>Evaluation pending</Metadata>
        </CardHeader>
        <CardContent className="text-sm text-muted">
          {title.startsWith('Alignment')
            ? 'Lexical overlap compared with Param 2 embeddings.'
            : 'Embeddings alone compared with embeddings plus deterministic rules.'}{' '}
          Held-out measurements are unavailable.
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileCheck2 className="h-4 w-4 text-emerald" aria-hidden="true" />
          <div>
            <h3 className="text-base font-semibold text-ink">
              {title}
            </h3>

          </div>
        </div>
        <Metadata>Measured results</Metadata>
      </CardHeader>

      <CardContent className="space-y-4">
        <Disclosure title="Dataset and methodology">
            <p className="text-xs text-muted">
              Dataset: <code>{artifact.dataset_id}</code>{' '}
              · Held-out samples: {artifact.sample_counts.held_out_cases}{' '}
              (Total: {artifact.sample_counts.total_cases})
            </p>
        {(artifact.held_out_description || artifact.calibration_description) && (
          <div className="method-note">
            {artifact.held_out_description && <p>Held-out set · {artifact.held_out_description}</p>}
            {artifact.calibration_description && <p>Calibration · {artifact.calibration_description}</p>}
          </div>
        )}
        </Disclosure>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-subtle text-muted">
                <th className="px-3 py-2 font-semibold">Approach</th>
                <th className="px-3 py-2 font-semibold">Precision</th>
                <th className="px-3 py-2 font-semibold">Recall</th>
                <th className="px-3 py-2 font-semibold">F1</th>
                <th className="px-3 py-2 font-semibold">Omission Recall</th>
                <th className="px-3 py-2 font-semibold">TP / FP / FN</th>
              </tr>
            </thead>
            <tbody>
              {artifact.methods.map((m) => (
                <tr key={m.method} className="border-b border-border">
                  <td className="px-3 py-2 font-medium text-ink">{m.label}</td>
                  <td className="px-3 py-2 tabular-nums">
                    {formatMetric(m.precision)}
                  </td>
                  <td className="px-3 py-2 tabular-nums">
                    {formatMetric(m.recall)}
                  </td>
                  <td className="px-3 py-2 font-semibold tabular-nums text-accent">
                    {formatMetric(m.f1)}
                  </td>
                  <td className="px-3 py-2 tabular-nums">
                    {formatMetric(m.omission_recall)}
                  </td>
                  <td className="px-3 py-2 tabular-nums text-muted">
                    {m.tp ?? '—'} / {m.fp ?? '—'} / {m.fn ?? '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {artifact.methods.length > 0 && (
          <div className="chart overflow-x-auto"><div className="h-56 min-w-[540px]">
            <Suspense fallback={<p role="status">Loading chart…</p>}>
              <BenchmarkChart artifact={artifact} />
            </Suspense>
          </div></div>
        )}

        {artifact.limitations.length > 0 && (
          <Disclosure title="Limitations">
            <ul className="mt-1 list-inside list-disc space-y-0.5 text-muted">
              {artifact.limitations.map((lim, idx) => (
                <li key={idx}>{lim}</li>
              ))}
            </ul>
          </Disclosure>
        )}
      </CardContent>
    </Card>
  );
}

export function ArthLabView({ evaluation, isLoading }: ArthLabViewProps) {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2 lab-heading">
        <div className="flex items-start gap-2.5">
          <Beaker className="mt-0.5 h-4 w-4 text-accent" aria-hidden="true" />
          <div>
            <h2 className="text-base font-semibold text-ink">
              Research &amp; evaluation
            </h2>
            <p className="text-xs text-muted">
              Compares lexical baseline, Param 2 embedding-only cutoff, and
              hybrid Param 2 + deterministic verification rules on held-out
              labelled cases.
            </p>
          </div>
        </div>
        {isLoading && <Metadata>Loading artifacts…</Metadata>}
      </div>

      <div className="benchmarks">
        <EvaluationArtifactPanel
          title="Alignment benchmark"
          artifact={evaluation.alignment}
        />
        <EvaluationArtifactPanel
          title="Verification benchmark"
          artifact={evaluation.verification}
        />
      </div>

      {/* Preliminary measured cosine table from PROJECT_SPEC.md Section 8 */}
      <Card className="preliminary">
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-ink">
              Preliminary Param 2 cosine similarity
            </h3>
            <p className="text-xs text-muted">
              Source · Project specification, §8. Cosine similarity measures
              proximity between embeddings. These observations do not measure
              translation accuracy or benchmark performance.
            </p>
          </div>
        </CardHeader>
        <Disclosure title={`Explore ${PRELIMINARY_COSINE_OBSERVATIONS.length} measured pairs`}>
          <div className="overflow-x-auto">
            <table className="experiments w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-subtle text-muted">
                  <th className="px-3 py-2 font-semibold">Pair comparison</th>
                  <th className="px-3 py-2 font-semibold">Cosine</th>
                  <th className="px-3 py-2 font-semibold">Interpretation</th>
                </tr>
              </thead>
              <tbody>
                {PRELIMINARY_COSINE_OBSERVATIONS.map((item) => (
                  <tr key={item.comparison} className="border-b border-border">
                    <td className="px-3 py-2 font-medium text-ink">
                      {item.comparison}
                    </td>
                    <td className="px-3 py-2 font-semibold tabular-nums text-accent">
                      <div className="cosine">
                        {item.cosine}
                        <span>
                          <i
                            style={{ width: Number(item.cosine) * 100 + '%' }}
                          />
                        </span>
                      </div>
                    </td>
                    <td className="px-3 py-2 text-muted">{item.takeaway}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Disclosure>
      </Card>
    </div>
  );
}
