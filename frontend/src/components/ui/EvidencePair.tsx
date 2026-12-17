import type { AlignmentRow, AuditResponse, Finding } from '@/types/api';

export function EvidencePair({ row, result }: { row: AlignmentRow; result: AuditResponse }) {
  const wiki = result.document_type === 'wikipedia';
  return (
    <div className="pair">
      {(['source', 'target'] as const).map(side => {
        const source = side === 'source';
        const language = result[side === 'source' ? 'source_language' : 'target_language'];
        const text = source ? row.source_text : row.target_text;
        const clause = (source ? result.source_clauses : result.target_clauses)
          .find(c => c.id === (source ? row.source_id : row.target_id));
        const missing = source
          ? wiki ? 'Additional knowledge in the target article.' : 'No counterpart in the reference document.'
          : wiki ? 'No corresponding knowledge found in the target extract.' : 'No corresponding clause found in the target document.';
        return (
          <div key={side}>
            <div className="caption">
              {source ? 'Reference' : 'Target'} · {language === 'ta' ? 'Tamil' : 'English'}
              {clause?.section && <span> / {clause.section}</span>}
            </div>
            {text ? <p lang={language}>{text}</p> : <p className="absent">{missing}</p>}
          </div>
        );
      })}
    </div>
  );
}

export function FindingValues({ finding }: { finding: Finding }) {
  const { source_value: source, target_value: target } = finding;
  if (!source && !target) return null;
  return (
    <div className="values">
      {source && target ? (
        <><span>{source}</span> → <span className={finding.severity === 'high' ? 'text-crimson' : ''}>{target}</span></>
      ) : (
        <>{source ? 'Reference' : 'Target'} · {source || target}</>
      )}
    </div>
  );
}
