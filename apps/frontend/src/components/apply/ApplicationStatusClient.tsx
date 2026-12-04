'use client';

import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { Alert, Button, Card, Stack } from '@/components/ui';
import { apiUrl } from '@/lib/api-base';

interface CandidateStatusPayload {
  applicationId: string;
  companyName: string | null;
  postingTitle: string | null;
  stage: string | null;
  status: 'active' | 'withdrawn' | 'archived';
  appliedAt: string | null;
  withdrawnAt: string | null;
  dpdpConsent: {
    dpdpAcceptedAt: string | null;
    futureOpportunitiesConsent: boolean;
    withdrawnAt: string | null;
  };
}

const DEMO_STATUS_KEY = 'jm_demo_candidate_status';

function getDemoStatus(): CandidateStatusPayload {
  if (typeof window !== 'undefined') {
    try {
      const saved = window.sessionStorage.getItem(DEMO_STATUS_KEY);
      if (saved) return JSON.parse(saved) as CandidateStatusPayload;
    } catch {
      // Ignore storage errors in restricted environments.
    }
  }
  return {
    applicationId: 'app-3',
    companyName: 'Acme Labs (Demo)',
    postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
    stage: 'Applied',
    status: 'active',
    appliedAt: '2026-12-04T07:45:00.000Z',
    withdrawnAt: null,
    dpdpConsent: {
      dpdpAcceptedAt: '2026-12-04T07:45:00.000Z',
      futureOpportunitiesConsent: true,
      withdrawnAt: null,
    },
  };
}

export default function ApplicationStatusClient() {
  const searchParams = useSearchParams();
  const initialToken = searchParams.get('token') ?? '';

  const [token, setToken] = useState(initialToken);
  const [reason, setReason] = useState('');
  const [statusData, setStatusData] = useState<CandidateStatusPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadStatus = useCallback(async (targetToken: string) => {
    const trimmed = targetToken.trim();
    if (!trimmed) {
      setStatusData(null);
      return;
    }
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      if (trimmed === 'demo') {
        setStatusData(getDemoStatus());
        return;
      }
      const res = await fetch(
        apiUrl(`/public/applications/status?token=${encodeURIComponent(trimmed)}`),
      );
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setStatusData(null);
        setError(body?.error || 'Could not load application status.');
        return;
      }
      setStatusData(body.application as CandidateStatusPayload);
    } catch {
      setError('Network error while checking application status.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (initialToken) {
      setToken(initialToken);
      void loadStatus(initialToken);
    }
  }, [initialToken, loadStatus]);

  const handleWithdraw = async () => {
    const trimmed = token.trim();
    if (!trimmed) return;
    setWithdrawing(true);
    setError(null);
    setNotice(null);
    try {
      if (trimmed === 'demo') {
        const now = new Date().toISOString();
        const updated: CandidateStatusPayload = {
          ...getDemoStatus(),
          status: 'withdrawn',
          withdrawnAt: now,
          dpdpConsent: {
            ...getDemoStatus().dpdpConsent,
            futureOpportunitiesConsent: false,
            withdrawnAt: now,
          },
        };
        if (typeof window !== 'undefined') {
          window.sessionStorage.setItem(DEMO_STATUS_KEY, JSON.stringify(updated));
        }
        setStatusData(updated);
        setNotice('Application withdrawn and DPDP future-opportunities consent revoked.');
        return;
      }

      const res = await fetch(apiUrl('/public/applications/withdraw'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: trimmed, reason: reason.trim() || undefined }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(body?.error || 'Could not withdraw application.');
        return;
      }
      setStatusData(body.application as CandidateStatusPayload);
      setNotice('Application withdrawn and DPDP consent update recorded.');
    } catch {
      setError('Network error while withdrawing application.');
    } finally {
      setWithdrawing(false);
    }
  };

  return (
    <main style={{ maxWidth: 640, margin: '48px auto', padding: '0 20px' }}>
      <Stack gap={20}>
        <div>
          <p style={{ margin: '0 0 6px', fontSize: 11, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--ink-muted)' }}>
            Candidate Self-Service
          </p>
          <h1 className="font-display" style={{ margin: 0, fontSize: 32, fontWeight: 400, color: 'var(--ink)' }}>
            Application Status &amp; Withdrawal
          </h1>
          <p style={{ margin: '8px 0 0', fontSize: 14, color: 'var(--ink-muted)' }}>
            Check your current hiring stage or withdraw your application and revoke future-opportunities consent.
          </p>
        </div>

        <Card style={{ padding: 20 }}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void loadStatus(token);
            }}
            style={{ display: 'flex', flexDirection: 'column', gap: 12 }}
          >
            <label htmlFor="status-token" style={{ fontSize: 13, fontWeight: 500, color: 'var(--ink)' }}>
              Application status token
            </label>
            <input
              id="status-token"
              type="text"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Paste your signed status token (or type 'demo')"
              style={{
                width: '100%',
                padding: '10px 12px',
                borderRadius: 8,
                border: '1px solid var(--border)',
                background: 'var(--surface)',
                color: 'var(--ink)',
                fontSize: 13,
              }}
            />
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <Button type="submit" variant="primary" disabled={loading || !token.trim()}>
                {loading ? 'Checking...' : 'Check status'}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setToken('demo');
                  void loadStatus('demo');
                }}
              >
                Load demo application
              </Button>
            </div>
          </form>
        </Card>

        {error && <Alert type="error">{error}</Alert>}
        {notice && <Alert type="success">{notice}</Alert>}

        {statusData && (
          <Card style={{ padding: 20 }}>
            <Stack gap={12}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
                <div>
                  <h2 style={{ margin: 0, fontSize: 18, color: 'var(--ink)' }}>
                    {statusData.postingTitle ?? 'Application'}
                  </h2>
                  <p style={{ margin: '4px 0 0', fontSize: 13, color: 'var(--ink-muted)' }}>
                    {statusData.companyName ?? 'Company'} · Stage: <strong>{statusData.stage ?? 'Submitted'}</strong>
                  </p>
                </div>
                <span
                  style={{
                    padding: '4px 10px',
                    borderRadius: 999,
                    fontSize: 12,
                    fontWeight: 500,
                    background: statusData.status === 'active' ? 'var(--accent-soft)' : 'var(--surface-sunken)',
                    color: 'var(--ink)',
                  }}
                >
                  {statusData.status}
                </span>
              </div>

              <div style={{ fontSize: 13, color: 'var(--ink-muted)', borderTop: '1px solid var(--border)', paddingTop: 12 }}>
                <div>DPDP Consent Accepted: {statusData.dpdpConsent.dpdpAcceptedAt ?? '—'}</div>
                <div>
                  Future Opportunities Consent:{' '}
                  <strong>{statusData.dpdpConsent.futureOpportunitiesConsent ? 'Granted' : 'Revoked / Off'}</strong>
                </div>
                {statusData.withdrawnAt && <div>Withdrawn At: {statusData.withdrawnAt}</div>}
              </div>

              {statusData.status === 'active' && (
                <div style={{ borderTop: '1px solid var(--border)', paddingTop: 12, display: 'flex', flexDirection: 'column', gap: 10 }}>
                  <input
                    type="text"
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Optional reason for withdrawal"
                    style={{
                      width: '100%',
                      padding: '8px 12px',
                      borderRadius: 8,
                      border: '1px solid var(--border)',
                      background: 'var(--surface)',
                      color: 'var(--ink)',
                      fontSize: 13,
                    }}
                  />
                  <div>
                    <Button variant="danger" disabled={withdrawing} onClick={() => void handleWithdraw()}>
                      {withdrawing ? 'Withdrawing...' : 'Withdraw application & revoke consent'}
                    </Button>
                  </div>
                </div>
              )}
            </Stack>
          </Card>
        )}

        <div>
          <Link href="/" style={{ fontSize: 13, color: 'var(--ink-muted)' }}>
            ← Back to JobMesh
          </Link>
        </div>
      </Stack>
    </main>
  );
}
