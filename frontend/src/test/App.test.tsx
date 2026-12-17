import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '@/App';

describe('ArthGuard V2 Workspace', () => {
  beforeEach(() => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response('Not found', { status: 404 }),
    );
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('displays explicit synthetic demo banner and government findings by default', async () => {
    render(<App />);

    await waitFor(() => {
      expect(
        screen.getByText(/DEMO MODE — LABELLED SYNTHETIC FIXTURES/i),
      ).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Rs\. 50,000/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/50000 INR/i)).toBeInTheDocument();
  });

  it('switches to Wikipedia fixture with knowledge-gap terminology and disables ArthRights', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(
      screen.getByRole('button', { name: /Sample Wikipedia Extracts/i }),
    );

    expect(
      screen.getByText(/Wikipedia Mode: Gaps ≠ Translation Errors/i),
    ).toBeInTheDocument();
    expect(
      screen.getAllByText(/Knowledge coverage gap/i).length,
    ).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: /ArthRights/i }));
    expect(
      screen.getByText(/ArthRights — Disabled in Wikipedia Mode/i),
    ).toBeInTheDocument();
  });

  it('shows ArthEquity alignment estimate disclaimer and section coverage', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: /ArthEquity/i }));

    expect(
      screen.getByText(/Alignment-based coverage estimate — not translation accuracy/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText('60.0%').length).toBe(2);
    expect(screen.getByText('Financial Benefits')).toBeInTheDocument();
  });

  it('shows Evaluation pending in ArthLab when no measured benchmark JSON exists', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: /ArthLab/i }));

    await waitFor(() => {
      expect(screen.getAllByText(/Evaluation pending/i).length).toBeGreaterThan(0);
    });
    expect(screen.getByText('0.99792')).toBeInTheDocument();
  });

  it('does not silently fall back to Demo mode when Live API audit fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(
      new TypeError('Network error'),
    );
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: /Live API/i }));
    await user.click(
      screen.getByRole('button', { name: /Analyse via Live API/i }),
    );

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        /Unable to reach ArthGuard backend/i,
      );
    });
    expect(screen.getByText(/LIVE API MODE:/i)).toBeInTheDocument();
  });
});
