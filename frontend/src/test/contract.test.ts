import { describe, expect, it } from 'vitest';
import { DEMO_FIXTURES } from '@/data/fixtures';

describe('API_CONTRACT V2 fixture invariants', () => {
  it('enforces matrix dimensions, coverage invariants, and rights_impact rules on all demo fixtures', () => {
    expect(DEMO_FIXTURES.length).toBeGreaterThanOrEqual(2);

    for (const fixture of DEMO_FIXTURES) {
      const res = fixture.response;
      const S = res.source_clauses.length;
      const T = res.target_clauses.length;

      // Clause IDs s1..sN and t1..tM
      res.source_clauses.forEach((c, i) => {
        expect(c.id).toBe(`s${i + 1}`);
      });
      res.target_clauses.forEach((c, i) => {
        expect(c.id).toBe(`t${i + 1}`);
      });

      // Similarity matrix dimensions S x T and finite values in [-1, 1]
      expect(res.similarity_matrix.length).toBe(S);
      for (const row of res.similarity_matrix) {
        expect(row.length).toBe(T);
        for (const score of row) {
          expect(Number.isFinite(score)).toBe(true);
          expect(score).toBeGreaterThanOrEqual(-1);
          expect(score).toBeLessThanOrEqual(1);
        }
      }

      // Coverage invariants
      const matched = res.alignments.filter((a) => a.status === 'matched').length;
      const uncertain = res.alignments.filter((a) => a.status === 'uncertain').length;
      const missing = res.alignments.filter((a) => a.status === 'missing_target').length;
      const extra = res.alignments.filter((a) => a.status === 'extra_target').length;

      expect(res.coverage.matched_count).toBe(matched);
      expect(res.coverage.uncertain_count).toBe(uncertain);
      expect(res.coverage.missing_source_counterpart_count).toBe(missing);
      expect(res.coverage.extra_target_count).toBe(extra);
      expect(res.coverage.source_total).toBe(S);
      expect(res.coverage.target_total).toBe(T);
      expect(S).toBe(matched + uncertain + missing);
      expect(T).toBe(matched + uncertain + extra);

      const expectedRefPct = Math.round((1000 * matched) / S) / 10;
      const expectedTargetPct = Math.round((1000 * matched) / T) / 10;
      expect(res.coverage.reference_pct).toBe(expectedRefPct);
      expect(res.coverage.target_pct).toBe(expectedTargetPct);

      // Wikipedia and General must keep rights_impact strictly null
      if (res.document_type !== 'government') {
        for (const row of res.alignments) {
          for (const finding of row.findings) {
            expect(finding.rights_impact).toBeNull();
          }
        }
      }

      // Section coverage sums must match marked source clauses
      if (res.coverage.sections.length > 0) {
        const sectionSum = res.coverage.sections.reduce(
          (acc, s) => acc + s.source_total,
          0,
        );
        expect(sectionSum).toBeLessThanOrEqual(S);
      }
    }
  });
});
