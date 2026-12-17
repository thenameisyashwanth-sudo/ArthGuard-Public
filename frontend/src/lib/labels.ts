import type {
  AlignmentStatus,
  DocumentType,
  FindingSeverity,
  FindingType,
  LanguageCode,
  RightsImpact,
} from '@/types/api';

export const LANGUAGE_LABELS: Record<LanguageCode, string> = {
  en: 'English',
  ta: 'Tamil (தமிழ்)',
};

export const DOCUMENT_MODE_META: Record<
  DocumentType,
  {
    label: string;
    shortLabel: string;
    description: string;
    disclaimer: string;
  }
> = {
  government: {
    label: 'Government Notice',
    shortLabel: 'Government',
    description:
      'Find missing benefits, changed amounts and conflicting deadlines across two versions of a public notice.',
    disclaimer:
      'Advisory human-review output only. Rights impact categories indicate potential consequences for review, not legal determinations.',
  },
  wikipedia: {
    label: 'Wikipedia / Knowledge Articles',
    shortLabel: 'Wikipedia',
    description:
      'See what readers learn in each language and where one article adds context.',
    disclaimer:
      'Independently authored language editions are not translations. Coverage gaps are not classified as translation errors, bias, or proof of factual truth.',
  },
  general: {
    label: 'General Document Comparison',
    shortLabel: 'General',
    description:
      'Compare related texts across languages for missing details and changes in facts.',
    disclaimer:
      'Alignment reflects semantic proximity, not translation accuracy or factual certification.',
  },
};

export function getStatusLabel(
  status: AlignmentStatus,
  mode: DocumentType,
): string {
  if (mode === 'wikipedia') {
    switch (status) {
      case 'matched':
        return 'Aligned topic';
      case 'uncertain':
        return 'Uncertain alignment';
      case 'missing_target':
        return 'Knowledge coverage gap';
      case 'extra_target':
        return 'Additional knowledge';
    }
  }

  if (mode === 'government') {
    switch (status) {
      case 'matched':
        return 'Matched clause';
      case 'uncertain':
        return 'Review required';
      case 'missing_target':
        return 'Potential missing clause';
      case 'extra_target':
        return 'Additional information';
    }
  }

  switch (status) {
    case 'matched':
      return 'Matched';
    case 'uncertain':
      return 'Uncertain';
    case 'missing_target':
      return 'Unmatched reference';
    case 'extra_target':
      return 'Unmatched target';
  }
}

export function getFindingTypeLabel(
  type: FindingType,
  mode: DocumentType,
): string {
  if (mode === 'wikipedia') {
    switch (type) {
      case 'AMOUNT_MISMATCH':
      case 'DATE_MISMATCH':
      case 'NUMBER_MISMATCH':
      case 'ELIGIBILITY_MISMATCH':
        return 'Potential factual difference';
      case 'MISSING_CLAUSE':
        return 'Knowledge coverage gap';
      case 'EXTRA_CLAUSE':
        return 'Additional knowledge';
      case 'REVIEW_REQUIRED':
        return 'Needs editor review';
    }
  }

  if (mode === 'general') {
    switch (type) {
      case 'AMOUNT_MISMATCH':
      case 'DATE_MISMATCH':
      case 'NUMBER_MISMATCH':
      case 'ELIGIBILITY_MISMATCH':
        return 'Potential factual difference';
      case 'MISSING_CLAUSE':
        return 'Unmatched reference clause';
      case 'EXTRA_CLAUSE':
        return 'Unmatched target clause';
      case 'REVIEW_REQUIRED':
        return 'Review required';
    }
  }

  switch (type) {
    case 'AMOUNT_MISMATCH':
      return 'Amount discrepancy';
    case 'DATE_MISMATCH':
      return 'Deadline / date discrepancy';
    case 'NUMBER_MISMATCH':
      return 'Numerical discrepancy';
    case 'ELIGIBILITY_MISMATCH':
      return 'Eligibility discrepancy';
    case 'MISSING_CLAUSE':
      return 'Potential missing clause';
    case 'EXTRA_CLAUSE':
      return 'Additional target information';
    case 'REVIEW_REQUIRED':
      return 'Review required';
  }
}

export const SEVERITY_META: Record<
  FindingSeverity,
  { label: string }
> = {
  high: {
    label: 'High priority',
  },
  medium: {
    label: 'Medium',
  },
  info: {
    label: 'Informational',
  },
};

export const RIGHTS_IMPACT_META: Record<
  RightsImpact,
  {
    label: string;
    summary: string;
  }
> = {
  BENEFIT: {
    label: 'Benefit / Entitlement',
    summary:
      'May affect awareness or accuracy of financial assistance, fee waivers, stipends, or refunds.',
  },
  OPPORTUNITY: {
    label: 'Deadline / Opportunity',
    summary:
      'May affect timely submission, application windows, or access to a time-bound scheme.',
  },
  ELIGIBILITY: {
    label: 'Eligibility Condition',
    summary:
      'May alter who appears qualified or excluded under scheme criteria.',
  },
  OBLIGATION_SAFETY: {
    label: 'Obligation / Compliance',
    summary:
      'Indicates required documentation, verification steps, or compliance cautions.',
  },
};
