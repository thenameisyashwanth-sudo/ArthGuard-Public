import { useEffect, useState } from 'react';
import { AlertCircle, AlertTriangle, RefreshCw } from 'lucide-react';
import { ArthLabView } from '@/components/lab/ArthLabView';
import { TopNav } from '@/components/layout/TopNav';
import { DocumentWorkspace } from '@/components/workspace/DocumentWorkspace';
import {
  ArthAuditView,
  type ReviewDisposition,
} from '@/components/audit/ArthAuditView';
import { ArthEquityView } from '@/components/equity/ArthEquityView';
import { ArthRightsView } from '@/components/rights/ArthRightsView';

import { PrintReportView } from '@/components/report/PrintReportView';
import { Button, Card, CardContent } from '@/components/ui/primitives';
import { DEMO_FIXTURES, type DemoFixture } from '@/data/fixtures';
import {
  ApiClientError,
  checkHealth,
  extractPdf,
  fetchEvaluationArtifacts,
  getApiBaseUrl,
  runAudit,
} from '@/services/api';
import type {
  AuditRequest,
  AuditResponse,
  EvaluationBundle,
  OperatingMode,
  WorkspaceTab,
} from '@/types/api';

const INITIAL_FIXTURE = DEMO_FIXTURES[0];

export function App() {
  const [operatingMode, setOperatingMode] = useState<OperatingMode>('demo');
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('audit');
  const [selectedFixtureId, setSelectedFixtureId] = useState<string | null>(
    INITIAL_FIXTURE.id,
  );
  const [request, setRequest] = useState<AuditRequest>(INITIAL_FIXTURE.request);
  const [result, setResult] = useState<AuditResponse | null>(
    INITIAL_FIXTURE.response,
  );
  const [resultOrigin, setResultOrigin] = useState<'demo' | 'live'>('demo');
  const [dispositions, setDispositions] = useState<
    Record<string, ReviewDisposition>
  >({});

  const [isWorkspaceCollapsed, setIsWorkspaceCollapsed] = useState(false);
  const [isAuditing, setIsAuditing] = useState(false);
  const [uploadingSide, setUploadingSide] = useState<
    'source' | 'target' | null
  >(null);
  const [healthState, setHealthState] = useState<
    'idle' | 'checking' | 'ok' | 'error'
  >('idle');
  const [errorState, setErrorState] = useState<{
    message: string;
    suggestion: string;
  } | null>(null);
  const [extractNotices, setExtractNotices] = useState<string[]>([]);

  const [evaluation, setEvaluation] = useState<EvaluationBundle>({
    alignment: null,
    verification: null,
  });
  const [isLoadingEval, setIsLoadingEval] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoadingEval(true);
    fetchEvaluationArtifacts(operatingMode === 'live', controller.signal)
      .then((bundle) => {
        setEvaluation(bundle);
      })
      .finally(() => {
        setIsLoadingEval(false);
      });
    return () => controller.abort();
  }, [operatingMode]);

  const activeFixture = selectedFixtureId
    ? (DEMO_FIXTURES.find((f) => f.id === selectedFixtureId) ?? null)
    : null;

  const isEditorModifiedFromFixture =
    activeFixture !== null &&
    (request.source_text !== activeFixture.request.source_text ||
      request.target_text !== activeFixture.request.target_text ||
      request.document_type !== activeFixture.request.document_type ||
      request.source_language !== activeFixture.request.source_language ||
      request.target_language !== activeFixture.request.target_language);

  const handleOperatingModeChange = (nextMode: OperatingMode) => {
    if (nextMode === operatingMode) return;
    setOperatingMode(nextMode);
    setResult(null);
    setIsWorkspaceCollapsed(false);
    setActiveTab('audit');
    setErrorState(null);
    setExtractNotices([]);
    if (nextMode === 'demo' && activeFixture && !isEditorModifiedFromFixture) {
      setResult(activeFixture.response);
      setResultOrigin('demo');
      if (resultOrigin !== 'demo') setDispositions({});
    }
    if (nextMode === 'live') {
      setHealthState('idle');
    }
  };

  const handleCheckHealth = async () => {
    setHealthState('checking');
    setErrorState(null);
    try {
      const res = await checkHealth();
      setHealthState(res.status === 'ok' ? 'ok' : 'error');
    } catch (err) {
      setHealthState('error');
      if (err instanceof ApiClientError) {
        setErrorState({
          message: err.message,
          suggestion: err.suggestion,
        });
      }
    }
  };

  const handleSelectFixture = (fixture: DemoFixture) => {
    setResult(null);
    setSelectedFixtureId(fixture.id);
    setRequest({ ...fixture.request });
    setDispositions({});
    setErrorState(null);
    setExtractNotices([]);
    if (operatingMode === 'demo') {
      setResult(fixture.response);
      setResultOrigin('demo');
    }
  };

  const handleClearTexts = () => {
    setSelectedFixtureId(null);
    setRequest((prev) => ({
      ...prev,
      source_text: '',
      target_text: '',
      source_title: null,
      target_title: null,
      source_url: null,
      target_url: null,
      source_revision: null,
      target_revision: null,
    }));
    setErrorState(null);
    setExtractNotices([]);
    setResult(null);
  };

  const handleUploadPdf = async (side: 'source' | 'target', file: File) => {
    setErrorState(null);
    setExtractNotices([]);

    if (operatingMode === 'demo') {
      setErrorState({
        message:
          'PDF text extraction requires Live API mode (PyMuPDF backend).',
        suggestion:
          'Switch to Live API mode with the FastAPI server running to upload PDFs, or paste text directly.',
      });
      return;
    }

    setUploadingSide(side);
    try {
      const extracted = await extractPdf(file);
      setRequest((prev) => ({
        ...prev,
        ...(side === 'source'
          ? { source_text: extracted.text }
          : { target_text: extracted.text }),
      }));
      setSelectedFixtureId(null);
      setResult(null);
      if (extracted.warnings.length > 0) {
        setExtractNotices(extracted.warnings);
      }
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorState({
          message: err.message,
          suggestion: err.suggestion,
        });
      } else {
        setErrorState({
          message: 'Unexpected error while extracting PDF text.',
          suggestion: 'Paste the selectable text manually into the editor.',
        });
      }
    } finally {
      setUploadingSide(null);
    }
  };

  const handleRunAudit = async () => {
    setErrorState(null);

    if (operatingMode === 'demo') {
      if (activeFixture && !isEditorModifiedFromFixture) {
        setResult(activeFixture.response);
        setResultOrigin('demo');
        setActiveTab('audit');
        setIsWorkspaceCollapsed(true);
        return;
      }

      setErrorState({
        message:
          'Custom pasted text cannot be audited in Demo mode because no AI or semantic engine runs in the browser.',
        suggestion:
          'Select one of the labelled synthetic demo fixtures above, or switch to Live API mode to call POST /api/audit.',
      });
      return;
    }

    // Live API execution — NEVER falls back silently to Demo on failure
    setIsAuditing(true);
    try {
      const liveResponse = await runAudit(request);
      setResult(liveResponse);
      setIsWorkspaceCollapsed(true);
      setResultOrigin('live');
      setDispositions({});
      setHealthState('ok');
      setActiveTab('audit');
    } catch (err) {
      // Clear stale demo result if user attempted a live audit and it failed,
      // or preserve explicit error banner without switching back to demo mode.
      setResult((prev) => (resultOrigin === 'demo' ? null : prev));
      if (err instanceof ApiClientError) {
        setErrorState({
          message: err.message,
          suggestion: err.suggestion,
        });
      } else {
        setErrorState({
          message: 'Live audit request failed unexpectedly.',
          suggestion:
            'Inspect the backend service and try again. Demo fallback is disabled in Live mode.',
        });
      }
    } finally {
      setIsAuditing(false);
    }
  };

  const handlePrintReport = () => {
    setActiveTab('report');
    setTimeout(() => {
      window.print();
    }, 80);
  };

  const handleSetDisposition = (rowKey: string, value: ReviewDisposition) => {
    setDispositions((prev) => ({ ...prev, [rowKey]: value }));
  };

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <TopNav
        sample={isEditorModifiedFromFixture ? null : selectedFixtureId}
        loadSample={(fixture) => {
          handleSelectFixture(fixture);
          setActiveTab('audit');
          setIsWorkspaceCollapsed(false);
          document.documentElement.scrollTop = 0;
        }}
        operatingMode={operatingMode}
        onOperatingModeChange={handleOperatingModeChange}
        healthState={healthState}
        onCheckHealth={handleCheckHealth}
        activeTab={activeTab}
        onTabChange={(tab) => {
          setActiveTab(tab);
          document.documentElement.scrollTop = 0;
          setIsWorkspaceCollapsed(
            Boolean(result) && (tab === 'equity' || tab === 'rights'),
          );
        }}
        hasResult={result !== null}
        onPrintReport={handlePrintReport}
      />

      <main className={'page space-y-5 view-' + activeTab}>
        {/* Explicit Demo vs Live Banner */}
        {operatingMode === 'demo' ? (
          <div className="mode-note no-print" role="status">
            <span className="sr-only">
              DEMO MODE — LABELLED SYNTHETIC FIXTURES
            </span>{' '}
            Precomputed sample
          </div>
        ) : (
          <div role="status" className="live-note no-print text-sm">
            <div>
              <span className="font-semibold">LIVE API MODE:</span> Endpoint{' '}
              <code className="font-mono text-accent">{getApiBaseUrl()}</code>.
              Demo fallback is disabled.
            </div>
          </div>
        )}

        {/* Explicit Error Banner */}
        {errorState && (
          <div
            role="alert"
            className="no-print flex flex-col gap-2 py-4 text-sm text-crimson sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle
                className="mt-0.5 h-4 w-4 shrink-0"
                aria-hidden="true"
              />
              <div className="space-y-0.5">
                <p className="font-semibold">{errorState.message}</p>
                <p className="text-xs text-ink">{errorState.suggestion}</p>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {operatingMode === 'live' && (
                <Button variant="outline" size="sm" onClick={handleRunAudit}>
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Retry</span>
                </Button>
              )}
              {operatingMode === 'demo' && activeFixture && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleSelectFixture(activeFixture)}
                >
                  Reload Fixture
                </Button>
              )}
            </div>
          </div>
        )}

        {/* PDF extraction warnings */}
        {extractNotices.length > 0 && (
          <div className="no-print rounded-lg border border-saffron/35 bg-saffron-soft/60 px-4 py-2.5 text-xs text-ink">
            <div className="flex items-center gap-1.5 font-semibold">
              <AlertTriangle className="h-3.5 w-3.5 text-saffron" />
              <span>PDF Extraction Warnings</span>
            </div>
            <ul className="mt-1 list-inside list-disc">
              {extractNotices.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Document Input & Comparison Workspace */}
        {activeTab !== 'lab' && activeTab !== 'report' && (
          <DocumentWorkspace
            operatingMode={operatingMode}
            request={request}
            key={selectedFixtureId ?? 'custom'}
            onChangeRequest={(updater) => {
              const next = updater(request);
              if (
                operatingMode === 'demo' &&
                activeFixture &&
                next.document_type !== request.document_type &&
                JSON.stringify(request) ===
                  JSON.stringify(activeFixture.request)
              ) {
                const sample = DEMO_FIXTURES.find(
                  (f) => f.request.document_type === next.document_type,
                );
                if (sample) return handleSelectFixture(sample);
              }
              setRequest(next);
              setResult(null);
            }}
            onRunAudit={async () => {
              await handleRunAudit();
              document.documentElement.scrollTop = 0;
            }}
            isAuditing={isAuditing}
            onUploadPdf={handleUploadPdf}
            uploadingSide={uploadingSide}
            hasResult={Boolean(result)}
            isCollapsed={isWorkspaceCollapsed && Boolean(result)}
            onToggleCollapse={() => setIsWorkspaceCollapsed((c) => !c)}
            onClearTexts={handleClearTexts}
          />
        )}

        {result && ['audit', 'equity', 'rights'].includes(activeTab) && (
          <h2 className="section-title">
            {activeTab === 'audit'
              ? 'Audit findings'
              : activeTab === 'equity'
                ? 'Language equity'
                : 'Potential citizen impact'}
          </h2>
        )}

        {/* Result Warnings Banner (when response carries warnings) */}
        {result &&
          result.warnings.length > 0 &&
          activeTab !== 'lab' &&
          activeTab !== 'report' && (
            <details className="notices no-print text-xs text-muted" open={operatingMode === 'live'}>
              <summary>{operatingMode === 'live' ? 'Audit warnings' : 'About this sample'}</summary>
              {result.warnings.map((warning, i) => <p key={i}>{warning}</p>)}
            </details>
          )}

        {/* Capability Views */}
        {activeTab === 'lab' ? (
          <ArthLabView evaluation={evaluation} isLoading={isLoadingEval} />
        ) : !result ? (
          <Card>
            <CardContent className="py-12 text-center">
              <h3 className="text-lg font-semibold text-ink">
                Ready for comparison
              </h3>
              <p className="mx-auto mt-1 max-w-lg text-sm text-muted">
                {operatingMode === 'live'
                  ? 'Choose Analyse via Live API to align clauses with Param 2 and check structured facts.'
                  : 'Select one of the labelled synthetic demo fixtures to inspect ArthAudit, ArthEquity, ArthRights, and the printable report.'}
              </p>
            </CardContent>
          </Card>
        ) : activeTab === 'audit' ? (
          <ArthAuditView
            key={result.document_type}
            result={result}
            dispositions={dispositions}
            onSetDisposition={handleSetDisposition}
          />
        ) : activeTab === 'equity' ? (
          <ArthEquityView result={result} />
        ) : activeTab === 'rights' ? (
          <ArthRightsView dispositions={dispositions} result={result} />
        ) : (
          <PrintReportView
            result={result}
            request={request}
            operatingMode={operatingMode}
            isDemoFixture={resultOrigin === 'demo'}
            dispositions={dispositions}
            onPrint={() => window.print()}
          />
        )}
      </main>
    </div>
  );
}

export default App;
