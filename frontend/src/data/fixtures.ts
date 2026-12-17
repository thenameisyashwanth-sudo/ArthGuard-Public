import type { AuditRequest, AuditResponse, Clause } from '@/types/api';

export interface DemoFixture {
  id: string;
  label: string;
  badge: string;
  summary: string;
  request: AuditRequest;
  response: AuditResponse;
}

const govSourceClauses: Clause[] = [
  {
    id: 's1',
    section: 'Eligibility',
    text: 'Students whose annual family income is below Rs. 2,50,000 are eligible for the Post-Matric Scholarship.',
  },
  {
    id: 's2',
    section: 'Financial Benefits',
    text: 'The annual scholarship amount is Rs. 50,000 per selected student.',
  },
  {
    id: 's3',
    section: 'Financial Benefits',
    text: 'The examination and portal application fee is completely waived for eligible applicants.',
  },
  {
    id: 's4',
    section: 'Timeline & Obligations',
    text: 'Completed applications must be submitted online on or before January 31, 2027.',
  },
  {
    id: 's5',
    section: 'Timeline & Obligations',
    text: 'Applicants must attach an income certificate issued by a Revenue Officer.',
  },
];

const govTargetClauses: Clause[] = [
  {
    id: 't1',
    section: 'தகுதி',
    text: 'குடும்ப ஆண்டு வருமானம் ரூ. 2,50,000-க்கு மேல் உள்ள மாணவர்கள் போஸ்ட்-மெட்ரிக் உதவித்தொகைக்கு தகுதியுடையவர்கள்.',
  },
  {
    id: 't2',
    section: 'நிதியுதவி',
    text: 'தேர்ந்தெடுக்கப்பட்ட மாணவருக்கான வருடாந்திர உதவித்தொகை ரூ. 5,000 ஆகும்.',
  },
  {
    id: 't3',
    section: 'காலக்கெடு & ஆவணங்கள்',
    text: 'பூர்த்தி செய்யப்பட்ட விண்ணப்பங்களை ஜனவரி 15, 2027 அல்லது அதற்கு முன் இணையத்தில் சமர்ப்பிக்க வேண்டும்.',
  },
  {
    id: 't4',
    section: 'காலக்கெடு & ஆவணங்கள்',
    text: 'விண்ணப்பதாரர்கள் வருவாய்த் துறை அலுவலர் வழங்கிய சான்றிதழ் மற்றும் ஆவணங்களை இணைக்க வேண்டும்.',
  },
  {
    id: 't5',
    section: 'காலக்கெடு & ஆவணங்கள்',
    text: 'அனைத்து விண்ணப்பதாரர்களும் அருகிலுள்ள இ-சேவை மையத்தில் நேரில் பயோமெட்ரிக் சரிபார்ப்பு செய்ய வேண்டும்.',
  },
];

// 5x5 finite cosine matrix (illustrative synthetic fixture, inspired by spec 0.99792 amount case)
const govMatrix: number[][] = [
  [0.912, 0.441, 0.368, 0.415, 0.312],
  [0.462, 0.998, 0.391, 0.287, 0.219],
  [0.344, 0.512, 0.318, 0.275, 0.241],
  [0.395, 0.312, 0.931, 0.402, 0.354],
  [0.321, 0.248, 0.419, 0.724, 0.502],
];

const wikiSourceClauses: Clause[] = [
  {
    id: 's1',
    section: 'Period & Corpus',
    text: 'Sangam literature refers to the earliest known corpus of Tamil poetry, traditionally dated between 300 BCE and 300 CE.',
  },
  {
    id: 's2',
    section: 'Period & Corpus',
    text: 'The surviving corpus is grouped into Ettuthokai (Eight Anthologies) and Pattuppattu (Ten Idylls), totalling 2,381 poems.',
  },
  {
    id: 's3',
    section: 'Literary Conventions',
    text: 'Poems are classified into two overarching thematic modes: Akam (interior love poetry) and Puram (exterior public, war, and ethics poetry).',
  },
  {
    id: 's4',
    section: 'Preservation',
    text: 'U. V. Swaminatha Iyer and C. W. Thamotharampillai led the 19th-century print rediscovery of palm-leaf Sangam manuscripts.',
  },
];

const wikiTargetClauses: Clause[] = [
  {
    id: 't1',
    section: 'காலம் & தொகுப்பு',
    text: 'சங்க இலக்கியம் என்பது பொ.ஊ.மு 300 முதல் பொ.ஊ 300 வரையிலான காலத்தில் இயற்றப்பட்ட பழந்தமிழ் பாடல்களின் தொகுப்பாகும்.',
  },
  {
    id: 't2',
    section: 'காலம் & தொகுப்பு',
    text: 'எட்டுத்தொகை மற்றும் பத்துப்பாட்டு ஆகிய தொகுப்புகளில் சுமார் 2,381 பாடல்கள் இடம்பெற்றுள்ளன.',
  },
  {
    id: 't3',
    section: 'திணை மரபு',
    text: 'சங்கப் பாடல்கள் அகம் மற்றும் புறம் என இரு பெரும் பிரிவுகளாகப் பகுக்கப்பட்டுள்ளன.',
  },
  {
    id: 't4',
    section: 'திணை மரபு',
    text: 'அகத்திணைப் பாடல்கள் குறிஞ்சி, முல்லை, மருதம், நெய்தல், பாலை ஆகிய ஐந்து நிலப்பிரிவுகளின் உணர்வுகளைப் பாடுகின்றன.',
  },
];

const wikiMatrix: number[][] = [
  [0.928, 0.489, 0.412, 0.371],
  [0.503, 0.941, 0.468, 0.339],
  [0.427, 0.451, 0.934, 0.618],
  [0.312, 0.295, 0.288, 0.244],
];

const generalSourceClauses: Clause[] = [
  {
    id: 's1',
    section: 'Transit Advisory',
    text: 'தெற்கு ரயில்வே அறிவிப்பின்படி, பராமரிப்புப் பணிகள் காரணமாக டிசம்பர் 20 அன்று 4 புறநகர் ரயில்கள் ரத்து செய்யப்படுகின்றன.',
  },
  {
    id: 's2',
    section: 'Transit Advisory',
    text: 'பயணிகள் மாற்றுப் பேருந்து வசதிகளைப் பயன்படுத்திக் கொள்ளலாம்.',
  },
];

const generalTargetClauses: Clause[] = [
  {
    id: 't1',
    section: 'Transit Advisory',
    text: 'Per Southern Railway notice, 6 suburban trains are cancelled on December 20 due to track maintenance.',
  },
  {
    id: 't2',
    section: 'Transit Advisory',
    text: 'Passengers may use shuttle bus services operated between stations.',
  },
];

const generalMatrix: number[][] = [
  [0.918, 0.362],
  [0.354, 0.896],
];

export const DEMO_FIXTURES: DemoFixture[] = [
  {
    id: 'gov-scholarship-demo',
    label: 'Synthetic Govt Notice (EN → TA)',
    badge: 'SYNTHETIC DEMO FIXTURE',
    summary:
      'Controlled synthetic scholarship notice illustrating amount reduction (50,000 vs 5,000), inverted eligibility, earlier deadline, omitted fee waiver, extra compliance step, and uncertain clause alignment.',
    request: {
      source_text: govSourceClauses
        .reduce<string[]>((acc, c, idx) => {
          if (idx === 0 || govSourceClauses[idx - 1].section !== c.section) {
            acc.push(`## ${c.section}`);
          }
          acc.push(c.text);
          return acc;
        }, [])
        .join('\n'),
      target_text: govTargetClauses
        .reduce<string[]>((acc, c, idx) => {
          if (idx === 0 || govTargetClauses[idx - 1].section !== c.section) {
            acc.push(`## ${c.section}`);
          }
          acc.push(c.text);
          return acc;
        }, [])
        .join('\n'),
      source_language: 'en',
      target_language: 'ta',
      document_type: 'government',
      source_title: 'Synthetic Post-Matric Scholarship Notice (English Reference)',
      target_title: 'Synthetic Tamil Notice Variant (Controlled Edits)',
      source_url: null,
      target_url: null,
      source_revision: 'Synthetic Demo v2.0 (Fixture)',
      target_revision: 'Controlled Variant A (Fixture)',
    },
    response: {
      document_type: 'government',
      source_language: 'en',
      target_language: 'ta',
      source_title: 'Synthetic Post-Matric Scholarship Notice (English Reference)',
      target_title: 'Synthetic Tamil Notice Variant (Controlled Edits)',
      source_url: null,
      target_url: null,
      source_revision: 'Synthetic Demo v2.0 (Fixture)',
      target_revision: 'Controlled Variant A (Fixture)',
      source_clauses: govSourceClauses,
      target_clauses: govTargetClauses,
      similarity_matrix: govMatrix,
      alignments: [
        {
          source_id: 's1',
          target_id: 't1',
          source_text: govSourceClauses[0].text,
          target_text: govTargetClauses[0].text,
          similarity: 0.912,
          status: 'matched',
          findings: [
            {
              type: 'ELIGIBILITY_MISMATCH',
              severity: 'high',
              source_value: 'below Rs. 2,50,000',
              target_value: 'ரூ. 2,50,000-க்கு மேல் (above Rs. 2,50,000)',
              explanation:
                'Eligibility threshold direction differs ("below" in reference vs "above / மேல்" in target); verify original notice wording.',
              rights_impact: 'ELIGIBILITY',
            },
          ],
        },
        {
          source_id: 's2',
          target_id: 't2',
          source_text: govSourceClauses[1].text,
          target_text: govTargetClauses[1].text,
          similarity: 0.998,
          status: 'matched',
          findings: [
            {
              type: 'AMOUNT_MISMATCH',
              severity: 'high',
              source_value: '50000 INR',
              target_value: '5000 INR',
              explanation:
                'High embedding similarity (0.998) co-occurs with a 10× numerical difference (Rs. 50,000 vs ரூ. 5,000); hybrid verification flagged this discrepancy.',
              rights_impact: 'BENEFIT',
            },
          ],
        },
        {
          source_id: 's3',
          target_id: null,
          source_text: govSourceClauses[2].text,
          target_text: null,
          similarity: null,
          status: 'missing_target',
          findings: [
            {
              type: 'MISSING_CLAUSE',
              severity: 'medium',
              source_value: 'Application fee waived',
              target_value: null,
              explanation:
                'No confident counterpart found in target notice for the application fee waiver clause; inspect complete source and target notices.',
              rights_impact: 'BENEFIT',
            },
          ],
        },
        {
          source_id: 's4',
          target_id: 't3',
          source_text: govSourceClauses[3].text,
          target_text: govTargetClauses[2].text,
          similarity: 0.931,
          status: 'matched',
          findings: [
            {
              type: 'DATE_MISMATCH',
              severity: 'high',
              source_value: '2027-01-31',
              target_value: '2027-01-15',
              explanation:
                'Comparable submission deadline differs by 16 days (January 31, 2027 vs ஜனவரி 15, 2027).',
              rights_impact: 'OPPORTUNITY',
            },
          ],
        },
        {
          source_id: 's5',
          target_id: 't4',
          source_text: govSourceClauses[4].text,
          target_text: govTargetClauses[3].text,
          similarity: 0.724,
          status: 'uncertain',
          findings: [
            {
              type: 'REVIEW_REQUIRED',
              severity: 'info',
              source_value: 'income certificate',
              target_value: 'சான்றிதழ் மற்றும் ஆவணங்கள் (certificate and documents)',
              explanation:
                'Alignment similarity (0.724) falls below the 0.80 confident threshold; excluded from matched coverage and marked for reviewer confirmation.',
              rights_impact: null,
            },
          ],
        },
        {
          source_id: null,
          target_id: 't5',
          source_text: null,
          target_text: govTargetClauses[4].text,
          similarity: null,
          status: 'extra_target',
          findings: [
            {
              type: 'EXTRA_CLAUSE',
              severity: 'info',
              source_value: null,
              target_value: 'Biometric verification at e-Sevai centre',
              explanation:
                'Target notice includes an additional compliance step without a matched reference clause.',
              rights_impact: 'OBLIGATION_SAFETY',
            },
          ],
        },
      ],
      coverage: {
        matched_count: 3,
        uncertain_count: 1,
        missing_source_counterpart_count: 1,
        extra_target_count: 1,
        source_total: 5,
        target_total: 5,
        reference_pct: 60.0,
        target_pct: 60.0,
        sections: [
          {
            section: 'Eligibility',
            source_total: 1,
            matched_count: 1,
            reference_pct: 100.0,
          },
          {
            section: 'Financial Benefits',
            source_total: 2,
            matched_count: 1,
            reference_pct: 50.0,
          },
          {
            section: 'Timeline & Obligations',
            source_total: 2,
            matched_count: 1,
            reference_pct: 50.0,
          },
        ],
      },
      warnings: [
        'Demo fixture active: synthetic controlled notice data shown for UI verification, not live Param 2 output.',
      ],
    },
  },
  {
    id: 'wiki-sangam-demo',
    label: 'Sample Wikipedia Extracts (EN ↔ TA)',
    badge: 'SYNTHETIC SAMPLE EXTRACT',
    summary:
      'Same-topic Wikipedia-style extracts illustrating knowledge coverage gaps (print preservation history) and additional Tamil knowledge (Ainthinai fivefold landscape tradition), with rights_impact strictly null.',
    request: {
      source_text: wikiSourceClauses
        .reduce<string[]>((acc, c, idx) => {
          if (idx === 0 || wikiSourceClauses[idx - 1].section !== c.section) {
            acc.push(`## ${c.section}`);
          }
          acc.push(c.text);
          return acc;
        }, [])
        .join('\n'),
      target_text: wikiTargetClauses
        .reduce<string[]>((acc, c, idx) => {
          if (idx === 0 || wikiTargetClauses[idx - 1].section !== c.section) {
            acc.push(`## ${c.section}`);
          }
          acc.push(c.text);
          return acc;
        }, [])
        .join('\n'),
      source_language: 'en',
      target_language: 'ta',
      document_type: 'wikipedia',
      source_title: 'Sangam literature (Sample Bounded Extract)',
      target_title: 'சங்க இலக்கியம் (Sample Bounded Extract)',
      source_url: 'https://en.wikipedia.org/wiki/Sangam_literature',
      target_url: 'https://ta.wikipedia.org/wiki/சங்க_இலக்கியம்',
      source_revision: 'Sample Extract (CC BY-SA attribution demo)',
      target_revision: 'Sample Extract (CC BY-SA attribution demo)',
    },
    response: {
      document_type: 'wikipedia',
      source_language: 'en',
      target_language: 'ta',
      source_title: 'Sangam literature (Sample Bounded Extract)',
      target_title: 'சங்க இலக்கியம் (Sample Bounded Extract)',
      source_url: 'https://en.wikipedia.org/wiki/Sangam_literature',
      target_url: 'https://ta.wikipedia.org/wiki/சங்க_இலக்கியம்',
      source_revision: 'Sample Extract (CC BY-SA attribution demo)',
      target_revision: 'Sample Extract (CC BY-SA attribution demo)',
      source_clauses: wikiSourceClauses,
      target_clauses: wikiTargetClauses,
      similarity_matrix: wikiMatrix,
      alignments: [
        {
          source_id: 's1',
          target_id: 't1',
          source_text: wikiSourceClauses[0].text,
          target_text: wikiTargetClauses[0].text,
          similarity: 0.928,
          status: 'matched',
          findings: [],
        },
        {
          source_id: 's2',
          target_id: 't2',
          source_text: wikiSourceClauses[1].text,
          target_text: wikiTargetClauses[1].text,
          similarity: 0.941,
          status: 'matched',
          findings: [],
        },
        {
          source_id: 's3',
          target_id: 't3',
          source_text: wikiSourceClauses[2].text,
          target_text: wikiTargetClauses[2].text,
          similarity: 0.934,
          status: 'matched',
          findings: [],
        },
        {
          source_id: 's4',
          target_id: null,
          source_text: wikiSourceClauses[3].text,
          target_text: null,
          similarity: null,
          status: 'missing_target',
          findings: [
            {
              type: 'MISSING_CLAUSE',
              severity: 'medium',
              source_value: '19th-century manuscript preservation editors',
              target_value: null,
              explanation:
                'This knowledge point appears in the English extract without a matched counterpart in the Tamil extract. Independent Wikipedia editions need not mirror every section.',
              rights_impact: null,
            },
          ],
        },
        {
          source_id: null,
          target_id: 't4',
          source_text: null,
          target_text: wikiTargetClauses[3].text,
          similarity: null,
          status: 'extra_target',
          findings: [
            {
              type: 'EXTRA_CLAUSE',
              severity: 'info',
              source_value: null,
              target_value: 'Fivefold Ainthinai ecological classification',
              explanation:
                'Additional knowledge present in the Tamil extract (five Akam landscape modes) not covered in the English extract.',
              rights_impact: null,
            },
          ],
        },
      ],
      coverage: {
        matched_count: 3,
        uncertain_count: 0,
        missing_source_counterpart_count: 1,
        extra_target_count: 1,
        source_total: 4,
        target_total: 4,
        reference_pct: 75.0,
        target_pct: 75.0,
        sections: [
          {
            section: 'Period & Corpus',
            source_total: 2,
            matched_count: 2,
            reference_pct: 100.0,
          },
          {
            section: 'Literary Conventions',
            source_total: 1,
            matched_count: 1,
            reference_pct: 100.0,
          },
          {
            section: 'Preservation',
            source_total: 1,
            matched_count: 0,
            reference_pct: 0.0,
          },
        ],
      },
      warnings: [
        'Demo fixture active: synthetic Wikipedia-style extracts for editor workflow demonstration. URLs are provenance metadata only and are never fetched.',
      ],
    },
  },
  {
    id: 'general-tamil-en-demo',
    label: 'General Notice Reverse (TA → EN)',
    badge: 'SYNTHETIC DEMO FIXTURE',
    summary:
      'Reverse-direction Tamil-to-English comparison in General mode demonstrating numeric discrepancy detection (4 vs 6 trains) with rights_impact null.',
    request: {
      source_text: `## Transit Advisory\n${generalSourceClauses[0].text}\n${generalSourceClauses[1].text}`,
      target_text: `## Transit Advisory\n${generalTargetClauses[0].text}\n${generalTargetClauses[1].text}`,
      source_language: 'ta',
      target_language: 'en',
      document_type: 'general',
      source_title: 'Synthetic Tamil Transit Note (Reference)',
      target_title: 'Synthetic English Transit Note (Target)',
      source_url: null,
      target_url: null,
      source_revision: 'Synthetic Fixture',
      target_revision: 'Synthetic Fixture',
    },
    response: {
      document_type: 'general',
      source_language: 'ta',
      target_language: 'en',
      source_title: 'Synthetic Tamil Transit Note (Reference)',
      target_title: 'Synthetic English Transit Note (Target)',
      source_url: null,
      target_url: null,
      source_revision: 'Synthetic Fixture',
      target_revision: 'Synthetic Fixture',
      source_clauses: generalSourceClauses,
      target_clauses: generalTargetClauses,
      similarity_matrix: generalMatrix,
      alignments: [
        {
          source_id: 's1',
          target_id: 't1',
          source_text: generalSourceClauses[0].text,
          target_text: generalTargetClauses[0].text,
          similarity: 0.918,
          status: 'matched',
          findings: [
            {
              type: 'NUMBER_MISMATCH',
              severity: 'medium',
              source_value: '4',
              target_value: '6',
              explanation:
                'Numeric count differs between reference and target clauses (4 vs 6); confirm original schedule.',
              rights_impact: null,
            },
          ],
        },
        {
          source_id: 's2',
          target_id: 't2',
          source_text: generalSourceClauses[1].text,
          target_text: generalTargetClauses[1].text,
          similarity: 0.896,
          status: 'matched',
          findings: [],
        },
      ],
      coverage: {
        matched_count: 2,
        uncertain_count: 0,
        missing_source_counterpart_count: 0,
        extra_target_count: 0,
        source_total: 2,
        target_total: 2,
        reference_pct: 100.0,
        target_pct: 100.0,
        sections: [
          {
            section: 'Transit Advisory',
            source_total: 2,
            matched_count: 2,
            reference_pct: 100.0,
          },
        ],
      },
      warnings: [
        'Demo fixture active: synthetic reverse-direction Tamil-to-English fixture.',
      ],
    },
  },
];
