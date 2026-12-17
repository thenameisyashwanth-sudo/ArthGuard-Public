import { useRef, useState } from 'react';
import {
  ArrowLeftRight,
  Globe2,
  Landmark,
  Files,
  ChevronDown,
  ChevronUp,
  FileUp,
  Loader2,
  ArrowRight,
  RotateCcw,
} from 'lucide-react';
import {
  Metadata,
  Button,
  Card,
  CardContent,
  CardHeader,
} from '@/components/ui/primitives';
import { DOCUMENT_MODE_META, LANGUAGE_LABELS } from '@/lib/labels';
import {
  MAX_DOCUMENT_CHARS,
  MAX_DOCUMENT_CLAUSES,
  MAX_PDF_BYTES,
} from '@/services/api';
import { cn, estimateClauseCount } from '@/lib/utils';
import type {
  AuditRequest,
  DocumentType,
  LanguageCode,
  OperatingMode,
} from '@/types/api';

interface DocumentWorkspaceProps {
  operatingMode: OperatingMode;
  request: AuditRequest;
  onChangeRequest: (updater: (prev: AuditRequest) => AuditRequest) => void;
  onRunAudit: () => void;
  isAuditing: boolean;
  onUploadPdf: (side: 'source' | 'target', file: File) => Promise<void>;
  uploadingSide: 'source' | 'target' | null;
  hasResult: boolean;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  onClearTexts: () => void;
}

export function DocumentWorkspace({
  operatingMode,
  request,
  onChangeRequest,
  onRunAudit,
  isAuditing,
  onUploadPdf,
  uploadingSide,
  hasResult,
  isCollapsed,
  onToggleCollapse,
  onClearTexts,
}: DocumentWorkspaceProps) {
  const [showProvenance, setShowProvenance] = useState(
    request.document_type === 'wikipedia',
  );
  const sourceFileRef = useRef<HTMLInputElement | null>(null);
  const targetFileRef = useRef<HTMLInputElement | null>(null);

  const documentType: DocumentType = request.document_type ?? 'government';
  const modeMeta = DOCUMENT_MODE_META[documentType];

  const sourceChars = request.source_text.length;
  const targetChars = request.target_text.length;
  const sourceClausesEst = estimateClauseCount(request.source_text);
  const targetClausesEst = estimateClauseCount(request.target_text);

  const handleModeChange = (nextMode: DocumentType) => {
    onChangeRequest((prev) => ({
      ...prev,
      document_type: nextMode,
    }));
    if (nextMode === 'wikipedia') {
      setShowProvenance(true);
    }
  };

  const handleSwapLanguages = () => {
    onChangeRequest((prev) => ({
      ...prev,
      source_language: prev.target_language,
      target_language: prev.source_language,
    }));
  };

  const handleLanguageSelect = (
    side: 'source' | 'target',
    lang: LanguageCode,
  ) => {
    const other: LanguageCode = lang === 'en' ? 'ta' : 'en';
    onChangeRequest((prev) => ({
      ...prev,
      source_language: side === 'source' ? lang : other,
      target_language: side === 'target' ? lang : other,
    }));
  };

  const handleFileChange = async (
    side: 'source' | 'target',
    e: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    await onUploadPdf(side, file);
  };

  return (
    <Card
      className={
        isCollapsed ? 'workspace compact no-print' : 'workspace no-print'
      }
    >
      <CardHeader className="flex flex-wrap items-center justify-between gap-3">
        <div className="intro">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold text-ink">
              {isCollapsed
                ? modeMeta.shortLabel + ' documents'
                : documentType === 'wikipedia'
                  ? 'Compare articles'
                  : 'Compare documents'}
            </h2>
            {isCollapsed && (
              <Metadata>
                {request.source_language.toUpperCase()} →{' '}
                {request.target_language.toUpperCase()}
              </Metadata>
            )}
          </div>
          <p className="text-xs text-muted">{modeMeta.description}</p>
        </div>

        {hasResult && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              onToggleCollapse();
              document.documentElement.scrollTop = 0;
            }}
            aria-expanded={!isCollapsed}
          >
            {isCollapsed ? (
              <>
                <ChevronDown className="h-4 w-4" aria-hidden="true" />
                <span>Edit documents</span>
              </>
            ) : (
              <>
                <ChevronUp className="h-4 w-4" aria-hidden="true" />
                <span>Show results</span>
              </>
            )}
          </Button>
        )}
      </CardHeader>

      {!isCollapsed && (
        <CardContent className="space-y-4">
          {/* Controls row: Mode, Language Pair, and Synthetic Demo Presets */}
          <div className="tools" role="group" aria-label="Document settings">
            <div role="group" aria-label="Comparison mode" className="tabs">
              {(['government', 'wikipedia', 'general'] as DocumentType[]).map(
                (type) => (
                  <button
                    key={type}
                    type="button"
                    aria-pressed={documentType === type}
                    onClick={() =>
                      type !== documentType && handleModeChange(type)
                    }
                  >
                    {type === 'government' ? (
                      <Landmark />
                    ) : type === 'wikipedia' ? (
                      <Globe2 />
                    ) : (
                      <Files />
                    )}
                    {DOCUMENT_MODE_META[type].shortLabel}
                  </button>
                ),
              )}
            </div>

            <Button
              variant="ghost"
              size="sm"
              aria-label="Clear documents"
              onClick={onClearTexts}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clear</span>
            </Button>
            <Button
              variant="primary"
              aria-busy={isAuditing}
              onClick={onRunAudit}
              disabled={isAuditing || uploadingSide !== null}
              className="analyse shrink-0"
            >
              {isAuditing ? (
                <>
                  <Loader2
                    className="h-4 w-4 animate-spin"
                    aria-hidden="true"
                  />
                  <span>Running Audit…</span>
                </>
              ) : (
                <>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  <span>
                    {operatingMode === 'demo'
                      ? 'Analyse documents'
                      : 'Analyse via Live API'}
                  </span>
                </>
              )}
            </Button>
          </div>
          {/* Side-by-side Source and Target text + PDF extraction */}
          <div className="editors">
            <div className="swap">
              <Button
                variant="outline"
                size="sm"
                onClick={handleSwapLanguages}
                aria-label="Swap reference and target languages"
                title="Swap language direction"
              >
                <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
            <div className="editor">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <label
                    htmlFor="source-text-input"
                    className="text-sm font-semibold text-ink"
                  >
                    Reference{' '}
                    <span className="sr-only">
                      {LANGUAGE_LABELS[request.source_language]}
                    </span>
                  </label>
                  <select
                    aria-label="Reference language"
                    value={request.source_language}
                    onChange={(e) =>
                      handleLanguageSelect(
                        'source',
                        e.target.value as LanguageCode,
                      )
                    }
                    className="ml-1.5 rounded border border-border bg-surface px-2 py-1 text-xs font-medium text-ink"
                  >
                    <option value="en">English</option>
                    <option value="ta">தமிழ்</option>
                  </select>
                </div>
                <div>
                  <input
                    ref={sourceFileRef}
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={(e) => handleFileChange('source', e)}
                    className="hidden"
                    aria-label="Upload reference PDF"
                  />
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => sourceFileRef.current?.click()}
                    disabled={uploadingSide !== null}
                    title={`Extract selectable text from PDF (max ${(MAX_PDF_BYTES / (1024 * 1024)).toFixed(0)} MB)`}
                  >
                    {uploadingSide === 'source' ? (
                      <Loader2
                        className="h-3.5 w-3.5 animate-spin"
                        aria-hidden="true"
                      />
                    ) : (
                      <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>
                      {uploadingSide === 'source'
                        ? 'Extracting…'
                        : 'Upload PDF'}
                    </span>
                  </Button>
                </div>
              </div>

              <textarea
                lang={request.source_language}
                id="source-text-input"
                rows={9}
                value={request.source_text}
                onChange={(e) =>
                  onChangeRequest((prev) => ({
                    ...prev,
                    source_text: e.target.value,
                  }))
                }
                placeholder="Paste the reference text here…"
                className={cn(
                  'w-full rounded-md border border-border bg-surface p-3 text-sm leading-relaxed text-ink placeholder:text-muted/60 focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent',
                  request.source_language === 'ta' && 'font-tamil',
                )}
              />

              <div className="flex flex-wrap items-center justify-between text-xs text-muted tabular-nums">
                <span
                  className={cn(
                    sourceChars > MAX_DOCUMENT_CHARS &&
                      'font-semibold text-crimson',
                  )}
                >
                  {sourceChars.toLocaleString()} /{' '}
                  {MAX_DOCUMENT_CHARS.toLocaleString()} chars
                </span>
                <span
                  className={cn(
                    sourceClausesEst > MAX_DOCUMENT_CLAUSES &&
                      'font-semibold text-saffron',
                  )}
                >
                  ~{sourceClausesEst} / {MAX_DOCUMENT_CLAUSES} est. clauses
                </span>
              </div>
            </div>

            {/* Target */}
            <div className="editor">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <label
                    htmlFor="target-text-input"
                    className="text-sm font-semibold text-ink"
                  >
                    Target{' '}
                    <span className="sr-only">
                      {LANGUAGE_LABELS[request.target_language]}
                    </span>
                  </label>
                  <select
                    aria-label="Target language"
                    value={request.target_language}
                    onChange={(e) =>
                      handleLanguageSelect(
                        'target',
                        e.target.value as LanguageCode,
                      )
                    }
                    className="ml-1.5 rounded border border-border bg-surface px-2 py-1 text-xs font-medium text-ink"
                  >
                    <option value="ta">தமிழ்</option>
                    <option value="en">English</option>
                  </select>
                </div>
                <div>
                  <input
                    ref={targetFileRef}
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={(e) => handleFileChange('target', e)}
                    className="hidden"
                    aria-label="Upload target PDF"
                  />
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => targetFileRef.current?.click()}
                    disabled={uploadingSide !== null}
                    title={`Extract selectable text from PDF (max ${(MAX_PDF_BYTES / (1024 * 1024)).toFixed(0)} MB)`}
                  >
                    {uploadingSide === 'target' ? (
                      <Loader2
                        className="h-3.5 w-3.5 animate-spin"
                        aria-hidden="true"
                      />
                    ) : (
                      <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>
                      {uploadingSide === 'target'
                        ? 'Extracting…'
                        : 'Upload PDF'}
                    </span>
                  </Button>
                </div>
              </div>

              <textarea
                lang={request.target_language}
                id="target-text-input"
                rows={9}
                value={request.target_text}
                onChange={(e) =>
                  onChangeRequest((prev) => ({
                    ...prev,
                    target_text: e.target.value,
                  }))
                }
                placeholder="Paste the target text here…"
                className={cn(
                  'w-full rounded-md border border-border bg-surface p-3 text-sm leading-relaxed text-ink placeholder:text-muted/60 focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent',
                  request.target_language === 'ta' && 'font-tamil',
                )}
              />

              <div className="flex flex-wrap items-center justify-between text-xs text-muted tabular-nums">
                <span
                  className={cn(
                    targetChars > MAX_DOCUMENT_CHARS &&
                      'font-semibold text-crimson',
                  )}
                >
                  {targetChars.toLocaleString()} /{' '}
                  {MAX_DOCUMENT_CHARS.toLocaleString()} chars
                </span>
                <span
                  className={cn(
                    targetClausesEst > MAX_DOCUMENT_CLAUSES &&
                      'font-semibold text-saffron',
                  )}
                >
                  ~{targetClausesEst} / {MAX_DOCUMENT_CLAUSES} est. clauses
                </span>
              </div>
            </div>
          </div>

          <p className="input-help text-muted text-xs">
            Use ## for section headings.{' '}
            {operatingMode === 'live'
              ? 'Upload selectable-text PDFs up to 5 MB.'
              : 'Use Live API for custom text or PDFs up to 5 MB.'}
          </p>
          <div className="provenance">
            <button
              type="button"
              aria-expanded={showProvenance}
              onClick={() => setShowProvenance((s) => !s)}
              className="flex w-full items-center justify-between px-3.5 py-2 text-left text-xs font-semibold text-ink hover:bg-subtle/50"
            >
              <span>
                {documentType === 'wikipedia'
                  ? 'Article sources & revisions'
                  : 'Document sources & attribution (optional)'}
              </span>
              {showProvenance ? (
                <ChevronUp className="h-4 w-4 text-muted" />
              ) : (
                <ChevronDown className="h-4 w-4 text-muted" />
              )}
            </button>

            {showProvenance && (
              <div className="grid grid-cols-1 gap-3 border-t border-border p-3.5 sm:grid-cols-2">
                <label className="block text-xs font-medium text-muted">
                  Reference Title
                  <input
                    type="text"
                    value={request.source_title ?? ''}
                    onChange={(e) =>
                      onChangeRequest((prev) => ({
                        ...prev,
                        source_title: e.target.value || null,
                      }))
                    }
                    placeholder="e.g., Post-Matric Scholarship Notice 2027"
                    className="mt-1 w-full rounded border border-border bg-canvas px-2.5 py-1.5 text-xs text-ink"
                  />
                </label>

                <label className="block text-xs font-medium text-muted">
                  Target Title
                  <input
                    type="text"
                    value={request.target_title ?? ''}
                    onChange={(e) =>
                      onChangeRequest((prev) => ({
                        ...prev,
                        target_title: e.target.value || null,
                      }))
                    }
                    placeholder="e.g., Tamil Notice / Article Title"
                    className="mt-1 w-full rounded border border-border bg-canvas px-2.5 py-1.5 text-xs text-ink"
                  />
                </label>

                <label className="block text-xs font-medium text-muted">
                  Reference URL (Provenance only)
                  <input
                    type="url"
                    value={request.source_url ?? ''}
                    onChange={(e) =>
                      onChangeRequest((prev) => ({
                        ...prev,
                        source_url: e.target.value || null,
                      }))
                    }
                    placeholder="https://..."
                    className="mt-1 w-full rounded border border-border bg-canvas px-2.5 py-1.5 text-xs text-ink"
                  />
                </label>

                <label className="block text-xs font-medium text-muted">
                  Target URL (Provenance only)
                  <input
                    type="url"
                    value={request.target_url ?? ''}
                    onChange={(e) =>
                      onChangeRequest((prev) => ({
                        ...prev,
                        target_url: e.target.value || null,
                      }))
                    }
                    placeholder="https://..."
                    className="mt-1 w-full rounded border border-border bg-canvas px-2.5 py-1.5 text-xs text-ink"
                  />
                </label>

                <label className="block text-xs font-medium text-muted">
                  Reference Revision / Date
                  <input
                    type="text"
                    value={request.source_revision ?? ''}
                    onChange={(e) =>
                      onChangeRequest((prev) => ({
                        ...prev,
                        source_revision: e.target.value || null,
                      }))
                    }
                    placeholder="e.g., rev 1248102 / 2026-12-16"
                    className="mt-1 w-full rounded border border-border bg-canvas px-2.5 py-1.5 text-xs text-ink"
                  />
                </label>

                <label className="block text-xs font-medium text-muted">
                  Target Revision / Date
                  <input
                    type="text"
                    value={request.target_revision ?? ''}
                    onChange={(e) =>
                      onChangeRequest((prev) => ({
                        ...prev,
                        target_revision: e.target.value || null,
                      }))
                    }
                    placeholder="e.g., rev 419283 / 2026-12-16"
                    className="mt-1 w-full rounded border border-border bg-canvas px-2.5 py-1.5 text-xs text-ink"
                  />
                </label>
              </div>
            )}
          </div>


          <div className="flex flex-col gap-3 border-t border-border pt-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-muted">{modeMeta.disclaimer}</p>

          </div>
        </CardContent>
      )}
    </Card>
  );
}
