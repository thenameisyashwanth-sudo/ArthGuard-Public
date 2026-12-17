import {
  Activity,
  ScanText,
  ChartNoAxesCombined,
  Scale,
  BookOpenText,
  Landmark,
  Globe2,
  Files,
  FlaskConical,
  Printer,
  Server,
} from 'lucide-react';
import { Button } from '@/components/ui/primitives';
import type { OperatingMode, WorkspaceTab } from '@/types/api';
import { cn } from '@/lib/utils';

import { DEMO_FIXTURES, type DemoFixture } from '@/data/fixtures';

interface TopNavProps {
  sample: string | null;
  loadSample: (fixture: DemoFixture) => void;
  operatingMode: OperatingMode;
  onOperatingModeChange: (mode: OperatingMode) => void;
  healthState: 'idle' | 'checking' | 'ok' | 'error';
  onCheckHealth: () => void;
  activeTab: WorkspaceTab;
  onTabChange: (tab: WorkspaceTab) => void;
  hasResult: boolean;
  onPrintReport: () => void;
}

const TABS: Array<{ id: WorkspaceTab; label: string; short: string }> = [
  { id: 'audit', label: 'ArthAudit', short: 'Audit' },
  { id: 'equity', label: 'ArthEquity', short: 'Equity' },
  { id: 'rights', label: 'ArthRights', short: 'Rights' },
  { id: 'lab', label: 'ArthLab', short: 'Lab' },
  { id: 'report', label: 'Evidence Report', short: 'Report' },
];

export function TopNav({
  sample,
  loadSample,
  operatingMode,
  onOperatingModeChange,
  healthState,
  onCheckHealth,
  activeTab,
  onTabChange,
  hasResult,
  onPrintReport,
}: TopNavProps) {
  return (
    <header className="shell no-print">
      <aside>
        <div className="brand">
          <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
            <path fill="currentColor" d="M0 28 12 4h6L6 28zm10 0L20 8l12 20h-7l-5-9-4 9z" />
          </svg>
          ArthGuard
        </div>
        <div className="rail-label">Workspace</div>
        <nav aria-label="Capabilities">
          {TABS.map((tab, i) => {
            const Icon = [
              ScanText,
              ChartNoAxesCombined,
              Scale,
              FlaskConical,
              BookOpenText,
            ][i];
            return (
              <button
                key={tab.id}
                aria-label={tab.label}
                title={['Compare clauses','Measure coverage','Review citizen impact','Explore benchmarks','Print evidence'][i]}
                aria-current={activeTab === tab.id ? 'page' : undefined}
                onClick={() => onTabChange(tab.id)}
              >
                <Icon size={19} />
                <span className="hidden md:inline">{tab.label}</span>
                <span className="md:hidden">{tab.short}</span>
              </button>
            );
          })}
        </nav>
        <div className="rail-label">Synthetic samples</div>
        <div className="samples" aria-label="Synthetic samples" role="group">
          {DEMO_FIXTURES.map((f) => {
            const wiki = f.request.document_type === 'wikipedia';
            const govt = f.request.document_type === 'government';
            const Icon = wiki ? Globe2 : govt ? Landmark : Files;
            return (
              <button
                key={f.id}
                title={f.label}
                aria-label={f.label}
                aria-pressed={sample === f.id}
                onClick={() => loadSample(f)}
              >
                <Icon size={17} />
                <span>
                  {wiki ? 'Wikipedia' : govt ? 'Government' : 'General'}
                </span>
                <small>
                  {f.request.source_language} → {f.request.target_language}
                </small>
              </button>
            );
          })}
        </div>
        <div className="rail-foot">
          Multilingual embeddings<br /><strong>BharatGen Param 2</strong>
        </div>
      </aside>
      <div className="topline">
        <strong>Workspace <span>/</span> {TABS.find((t) => t.id === activeTab)?.label}</strong>
        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Execution mode"
            className="inline-flex rounded-md border border-border bg-subtle p-0.5"
          >
            <button
              type="button"
              aria-pressed={operatingMode === 'demo'}
              onClick={() => onOperatingModeChange('demo')}
              className={cn(
                'inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors',
                operatingMode === 'demo'
                  ? 'bg-surface text-ink '
                  : 'text-muted hover:text-ink',
              )}
            >
              <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
              Demo Mode
            </button>
            <button
              type="button"
              aria-pressed={operatingMode === 'live'}
              onClick={() => onOperatingModeChange('live')}
              className={cn(
                'inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors',
                operatingMode === 'live'
                  ? 'bg-surface text-ink '
                  : 'text-muted hover:text-ink',
              )}
            >
              <Server className="h-3.5 w-3.5" aria-hidden="true" />
              Live API
            </button>
          </div>

          {operatingMode === 'live' && (
            <Button
              variant="outline"
              size="sm"
              onClick={onCheckHealth}
              disabled={healthState === 'checking'}
              title="Check backend GET /api/health"
            >
              <Activity
                className={cn(
                  'h-3.5 w-3.5',
                  healthState === 'ok' && 'text-emerald',
                  healthState === 'error' && 'text-crimson',
                  healthState === 'checking' && 'animate-pulse text-saffron',
                )}
                aria-hidden="true"
              />
              <span>
                {healthState === 'checking'
                  ? 'Checking…'
                  : healthState === 'ok'
                    ? 'API Online'
                    : healthState === 'error'
                      ? 'API Unreachable'
                      : 'Check API'}
              </span>
            </Button>
          )}

          <Button
            variant="outline"
            size="sm"
            onClick={onPrintReport}
            disabled={!hasResult}
            aria-label="Print report"
            title="Open Evidence Report and print"
          >
            <Printer className="h-3.5 w-3.5" aria-hidden="true" />
            <span className="hidden sm:inline">Print Report</span>
          </Button>
        </div>
      </div>
    </header>
  );
}
