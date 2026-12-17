import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  ApiClientError,
  extractPdf,
  fetchEvaluationArtifacts,
  MAX_DOCUMENT_CHARS,
  MAX_PDF_BYTES,
  runAudit,
  validateAuditRequest,
} from '@/services/api';

describe('API client & error handling', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('rejects empty or oversized requests client-side before network call', () => {
    expect(
      validateAuditRequest({
        source_text: '   ',
        target_text: 'valid',
        source_language: 'en',
        target_language: 'ta',
      }),
    ).toMatch(/non-empty/i);

    expect(
      validateAuditRequest({
        source_text: 'a'.repeat(MAX_DOCUMENT_CHARS + 1),
        target_text: 'valid',
        source_language: 'en',
        target_language: 'ta',
      }),
    ).toMatch(/20,000/);
  });

  it('rejects PDFs larger than 5 MB before calling /api/extract', async () => {
    const oversized = new File(
      [new Uint8Array(MAX_PDF_BYTES + 1)],
      'large.pdf',
      { type: 'application/pdf' },
    );

    await expect(extractPdf(oversized)).rejects.toMatchObject({
      name: 'ApiClientError',
      status: 413,
    });
  });

  it('surfaces explicit ApiClientError without falling back when backend is unreachable', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(
      new TypeError('Failed to fetch'),
    );

    await expect(
      runAudit({
        source_text: 'Hello',
        target_text: 'வணக்கம்',
        source_language: 'en',
        target_language: 'ta',
        document_type: 'government',
      }),
    ).rejects.toBeInstanceOf(ApiClientError);
  });

  it('surfaces backend HTTP error detail (e.g., 503 missing verifier/key)', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({ detail: 'BharatGen API key not configured.' }),
        {
          status: 503,
          headers: { 'Content-Type': 'application/json' },
        },
      ),
    );

    await expect(
      runAudit({
        source_text: 'Hello',
        target_text: 'வணக்கம்',
        source_language: 'en',
        target_language: 'ta',
      }),
    ).rejects.toMatchObject({
      status: 503,
      message: expect.stringContaining('BharatGen API key not configured.'),
    });
  });

  it('returns null evaluation artifacts cleanly when not available', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response('Not found', { status: 404 }),
    );

    const bundle = await fetchEvaluationArtifacts(false);
    expect(bundle.alignment).toBeNull();
    expect(bundle.verification).toBeNull();
  });
});
