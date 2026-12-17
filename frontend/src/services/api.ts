import type {
  AuditRequest,
  AuditResponse,
  EvaluationBundle,
  EvaluationResultArtifact,
  ExtractResponse,
  HealthResponse,
} from '@/types/api';

export const MAX_PDF_BYTES = 5 * 1024 * 1024;
export const MAX_DOCUMENT_CHARS = 20_000;
export const MAX_DOCUMENT_CLAUSES = 30;

export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL as string | undefined;
  const trimmed = (raw ?? 'http://localhost:8000').trim();
  return trimmed.replace(/\/+$/, '');
}

export class ApiClientError extends Error {
  status: number | null;
  suggestion: string;
  isNetworkError: boolean;

  constructor(
    message: string,
    options: {
      status?: number | null;
      suggestion?: string;
      isNetworkError?: boolean;
    } = {},
  ) {
    super(message);
    this.name = 'ApiClientError';
    this.status = options.status ?? null;
    this.isNetworkError = options.isNetworkError ?? false;
    this.suggestion =
      options.suggestion ??
      'Verify the backend is running or switch explicitly to Demo mode to inspect labelled synthetic fixtures.';
  }
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const contentType = response.headers.get('content-type') ?? '';
    if (contentType.includes('application/json')) {
      const payload = (await response.json()) as {
        detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
      };
      if (typeof payload.detail === 'string' && payload.detail.trim()) {
        return payload.detail;
      }
      if (Array.isArray(payload.detail) && payload.detail.length > 0) {
        return payload.detail
          .map((item) => {
            const loc = Array.isArray(item.loc) ? item.loc.join('.') : '';
            return loc ? `${loc}: ${item.msg ?? 'Invalid value'}` : (item.msg ?? 'Validation error');
          })
          .join('; ');
      }
    } else {
      const text = (await response.text()).trim();
      if (text) return text.slice(0, 300);
    }
  } catch {
    // Fall through to status text
  }
  return response.statusText || `HTTP ${response.status}`;
}

function suggestionForStatus(status: number): string {
  switch (status) {
    case 400:
      return 'The file or input could not be processed. If uploading a scanned PDF without selectable text, paste the extracted text manually.';
    case 413:
      return `Input exceeds MVP limits (${MAX_DOCUMENT_CHARS.toLocaleString()} characters, ${MAX_DOCUMENT_CLAUSES} clauses, or 5 MB PDF). Please paste a bounded excerpt.`;
    case 422:
      return 'Ensure both source and target texts are non-empty and languages are valid (en / ta).';
    case 502:
      return 'Upstream embedding service failed or timed out. Wait a moment and retry.';
    case 503:
      return 'Backend configuration or verification engine is unavailable (e.g., missing API key or verifier module).';
    default:
      return 'Retry the request or inspect backend logs. Live failures never fall back silently to Demo mode.';
  }
}

async function requestJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiClientError('Request cancelled.', { status: null });
    }
    throw new ApiClientError(
      `Unable to reach ArthGuard backend at ${getApiBaseUrl()}.`,
      {
        status: null,
        isNetworkError: true,
        suggestion:
          'Confirm the FastAPI server is running on VITE_API_BASE_URL, or explicitly select Demo mode to review synthetic fixtures.',
      },
    );
  }

  if (!response.ok) {
    const detail = await parseErrorDetail(response);
    throw new ApiClientError(`Backend error (${response.status}): ${detail}`, {
      status: response.status,
      suggestion: suggestionForStatus(response.status),
    });
  }

  return (await response.json()) as T;
}

export async function checkHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/api/health', {
    method: 'GET',
    signal,
  });
}

export async function extractPdf(
  file: File,
  signal?: AbortSignal,
): Promise<ExtractResponse> {
  if (file.size > MAX_PDF_BYTES) {
    throw new ApiClientError(
      `PDF exceeds the 5 MB limit (${(file.size / (1024 * 1024)).toFixed(2)} MB).`,
      {
        status: 413,
        suggestion:
          'Upload a smaller selectable-text PDF or paste a bounded text excerpt directly.',
      },
    );
  }

  const formData = new FormData();
  formData.append('file', file);

  return requestJson<ExtractResponse>('/api/extract', {
    method: 'POST',
    body: formData,
    signal,
  });
}

export function validateAuditRequest(payload: AuditRequest): string | null {
  if (!payload.source_text.trim() || !payload.target_text.trim()) {
    return 'Both reference (source) and target texts must be non-empty before running an audit.';
  }
  if (payload.source_text.length > MAX_DOCUMENT_CHARS) {
    return `Reference text exceeds ${MAX_DOCUMENT_CHARS.toLocaleString()} characters (${payload.source_text.length.toLocaleString()}). Provide a bounded excerpt.`;
  }
  if (payload.target_text.length > MAX_DOCUMENT_CHARS) {
    return `Target text exceeds ${MAX_DOCUMENT_CHARS.toLocaleString()} characters (${payload.target_text.length.toLocaleString()}). Provide a bounded excerpt.`;
  }
  return null;
}

export async function runAudit(
  payload: AuditRequest,
  signal?: AbortSignal,
): Promise<AuditResponse> {
  const clientValidationError = validateAuditRequest(payload);
  if (clientValidationError) {
    throw new ApiClientError(clientValidationError, {
      status: 422,
      suggestion: 'Trim the excerpt or paste both texts within the MVP bounds.',
    });
  }

  return requestJson<AuditResponse>('/api/audit', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
    signal,
  });
}

async function tryFetchStaticEvaluation(
  path: string,
  signal?: AbortSignal,
): Promise<EvaluationResultArtifact | null> {
  try {
    const res = await fetch(path, { signal });
    if (!res.ok) return null;
    const contentType = res.headers.get('content-type') ?? '';
    if (!contentType.includes('application/json')) return null;
    const data = (await res.json()) as Partial<EvaluationResultArtifact>;
    if (!data || !Array.isArray(data.methods) || !data.dataset_id) {
      return null;
    }
    return data as EvaluationResultArtifact;
  } catch {
    return null;
  }
}

export async function fetchEvaluationArtifacts(
  tryLiveEndpoint: boolean,
  signal?: AbortSignal,
): Promise<EvaluationBundle> {
  if (tryLiveEndpoint) {
    try {
      const liveData = await requestJson<
        Partial<EvaluationBundle> | EvaluationResultArtifact
      >('/api/evaluation', { method: 'GET', signal });

      if ('task' in liveData && liveData.task && Array.isArray(liveData.methods)) {
        return {
          alignment: liveData.task === 'alignment' ? (liveData as EvaluationResultArtifact) : null,
          verification:
            liveData.task === 'verification' ? (liveData as EvaluationResultArtifact) : null,
        };
      }
      if ('alignment' in liveData || 'verification' in liveData) {
        return {
          alignment: (liveData as Partial<EvaluationBundle>).alignment ?? null,
          verification: (liveData as Partial<EvaluationBundle>).verification ?? null,
        };
      }
    } catch {
      // /api/evaluation is optional in API_CONTRACT.md; static JSON fallback is allowed for Lab artifacts only.
    }
  }

  const [alignment, verification] = await Promise.all([
    tryFetchStaticEvaluation('/evaluation/alignment.json', signal),
    tryFetchStaticEvaluation('/evaluation/verification.json', signal),
  ]);

  return { alignment, verification };
}
