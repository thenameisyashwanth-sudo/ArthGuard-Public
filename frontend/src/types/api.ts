export type LanguageCode = 'en' | 'ta';

export type DocumentType = 'government' | 'wikipedia' | 'general';

export type AlignmentStatus =
  | 'matched'
  | 'uncertain'
  | 'missing_target'
  | 'extra_target';

export type FindingType =
  | 'AMOUNT_MISMATCH'
  | 'DATE_MISMATCH'
  | 'NUMBER_MISMATCH'
  | 'ELIGIBILITY_MISMATCH'
  | 'MISSING_CLAUSE'
  | 'EXTRA_CLAUSE'
  | 'REVIEW_REQUIRED';

export type FindingSeverity = 'high' | 'medium' | 'info';

export type RightsImpact =
  | 'BENEFIT'
  | 'OPPORTUNITY'
  | 'ELIGIBILITY'
  | 'OBLIGATION_SAFETY';

export interface HealthResponse {
  status: string;
}

export interface ExtractResponse {
  text: string;
  warnings: string[];
}

export interface AuditRequest {
  source_text: string;
  target_text: string;
  source_language: LanguageCode;
  target_language: LanguageCode;
  document_type?: DocumentType;
  source_title?: string | null;
  target_title?: string | null;
  source_url?: string | null;
  target_url?: string | null;
  source_revision?: string | null;
  target_revision?: string | null;
}

export interface Clause {
  id: string;
  text: string;
  section: string | null;
}

export interface Finding {
  type: FindingType;
  severity: FindingSeverity;
  source_value: string | null;
  target_value: string | null;
  explanation: string;
  rights_impact: RightsImpact | null;
}

export interface AlignmentRow {
  source_id: string | null;
  target_id: string | null;
  source_text: string | null;
  target_text: string | null;
  similarity: number | null;
  status: AlignmentStatus;
  findings: Finding[];
}

export interface SectionCoverage {
  section: string;
  source_total: number;
  matched_count: number;
  reference_pct: number | null;
}

export interface CoverageSummary {
  matched_count: number;
  uncertain_count: number;
  missing_source_counterpart_count: number;
  extra_target_count: number;
  source_total: number;
  target_total: number;
  reference_pct: number | null;
  target_pct: number | null;
  sections: SectionCoverage[];
}

export interface AuditResponse {
  document_type: DocumentType;
  source_language: LanguageCode;
  target_language: LanguageCode;
  source_clauses: Clause[];
  target_clauses: Clause[];
  similarity_matrix: number[][];
  alignments: AlignmentRow[];
  coverage: CoverageSummary;
  warnings: string[];
  source_title?: string | null;
  target_title?: string | null;
  source_url?: string | null;
  target_url?: string | null;
  source_revision?: string | null;
  target_revision?: string | null;
}

export interface EvaluationMethodMetrics {
  method: 'lexical' | 'embedding_only' | 'hybrid';
  label: string;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  omission_recall?: number | null;
  false_flag_rate?: number | null;
  tp?: number | null;
  fp?: number | null;
  fn?: number | null;
  latency_ms?: number | null;
  tokens_used?: number | null;
  notes?: string;
}

export interface EvaluationResultArtifact {
  task: 'alignment' | 'verification';
  dataset_id: string;
  sample_counts: {
    total_cases: number;
    calibration_cases?: number;
    held_out_cases: number;
    ambiguous_cases?: number;
  };
  calibration_description?: string;
  held_out_description?: string;
  methods: EvaluationMethodMetrics[];
  per_type_counts?: Record<string, number>;
  limitations: string[];
  measured_at?: string;
}

export interface EvaluationBundle {
  alignment: EvaluationResultArtifact | null;
  verification: EvaluationResultArtifact | null;
}

export type OperatingMode = 'demo' | 'live';
export type WorkspaceTab = 'audit' | 'equity' | 'rights' | 'lab' | 'report';
