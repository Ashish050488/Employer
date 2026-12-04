import { describe, expect, it } from 'vitest';
import { NextRequest } from 'next/server';
import {
  DEMO_COOKIE_NAME,
  handleDemoEmployerRequest,
} from '@/lib/demo/employer-demo-store';
import { GET, POST } from '@/app/api/employer/[...path]/route';

describe('employer demo prototype mode', () => {
  it('serves dashboard, jobs, applicants, assignments, and team in demo store', () => {
    const me = handleDemoEmployerRequest('GET', '/employer/auth/me');
    expect(me.status).toBe(200);
    expect((me.data as { employerUser: { email: string } }).employerUser.email).toBe(
      'demo@acmelabs.example',
    );

    const summary = handleDemoEmployerRequest('GET', '/employer/dashboard/summary');
    expect(summary.status).toBe(200);
    expect((summary.data as { data: { kpis: { activeJobs: number } } }).data.kpis.activeJobs).toBeGreaterThanOrEqual(2);

    const jobs = handleDemoEmployerRequest('GET', '/employer/jobs');
    expect(jobs.status).toBe(200);
    expect((jobs.data as { postings: unknown[] }).postings.length).toBeGreaterThanOrEqual(2);

    const apps = handleDemoEmployerRequest('GET', '/employer/jobs/job-backend-eng/applicants');
    expect(apps.status).toBe(200);
    expect((apps.data as { applicants: unknown[] }).applicants.length).toBe(3);

    const assignments = handleDemoEmployerRequest('GET', '/employer/assignments');
    expect(assignments.status).toBe(200);
    expect((assignments.data as { assignments: unknown[] }).assignments.length).toBe(1);

    const members = handleDemoEmployerRequest('GET', '/employer/team/members');
    expect(members.status).toBe(200);
    expect((members.data as { members: unknown[] }).members.length).toBe(2);

    const activity = handleDemoEmployerRequest('GET', '/employer/activity?limit=25');
    expect(activity.status).toBe(200);
    expect((activity.data as { items: unknown[]; nextBefore: null }).items.length).toBeGreaterThan(0);

    // Screening rules on postings
    const createdPosting = handleDemoEmployerRequest('POST', '/employer/jobs', {
      title: 'Platform Engineer',
      description: 'Build reliable platform services.',
      location: 'Remote',
      screeningRules: {
        minYearsExperience: 4,
        autoShortlistOnPass: true,
        autoTagOnPass: ['platform-fit'],
      },
    });
    expect(createdPosting.status).toBe(201);
    const posting = (createdPosting.data as { posting: { id: string; screeningRules?: { minYearsExperience?: number } } }).posting;
    expect(posting.screeningRules?.minYearsExperience).toBe(4);

    // Availability constraints + suggestions
    const updatedAvail = handleDemoEmployerRequest('PUT', '/employer/me/availability', {
      constraints: { minNoticeHours: 12, bufferMinutes: 20, maxBookingsPerDay: 5 },
    });
    expect(updatedAvail.status).toBe(200);
    expect(
      (updatedAvail.data as { constraints: { bufferMinutes: number; maxBookingsPerDay: number } }).constraints,
    ).toEqual({ minNoticeHours: 12, bufferMinutes: 20, maxBookingsPerDay: 5 });

    const suggestions = handleDemoEmployerRequest('GET', '/employer/me/availability/suggestions?count=2');
    expect(suggestions.status).toBe(200);
    expect((suggestions.data as { slots: unknown[] }).slots).toHaveLength(2);

    // Referral link campaign caps, expiry & conversion metrics
    const linksRes = handleDemoEmployerRequest('GET', '/employer/postings/job-backend-eng/referral-links');
    expect(linksRes.status).toBe(200);
    const links = (linksRes.data as { referralLinks: Array<{ id: string; conversionRate?: number; remainingUses?: number }> }).referralLinks;
    expect(links.length).toBeGreaterThanOrEqual(1);
    expect(links[0].conversionRate).toBeCloseTo(1 / 12, 3);
    expect(links[0].remainingUses).toBe(24);

    const patchedLink = handleDemoEmployerRequest('PATCH', `/employer/referral-links/${links[0].id}`, {
      maxUses: 10,
    });
    expect(patchedLink.status).toBe(200);
    expect((patchedLink.data as { referralLink: { remainingUses: number } }).referralLink.remainingUses).toBe(9);

    // Bulk move & bulk archive with audit/activity recording
    const bulkMove = handleDemoEmployerRequest('POST', '/employer/applicants/bulk-move', {
      applicationIds: ['app-2', 'app-3'],
      targetStageId: 'stage-interview',
    });
    expect(bulkMove.status).toBe(200);
    expect((bulkMove.data as { data: { moved: number; failed: number } }).data).toEqual({
      moved: 2,
      failed: 0,
      failures: [],
    });

    const bulkArchive = handleDemoEmployerRequest('POST', '/employer/applicants/bulk/archive', {
      applicationIds: ['app-3'],
      reasonId: 'reason-role-fit',
      note: 'Demo bulk archive',
    });
    expect(bulkArchive.status).toBe(200);
    expect((bulkArchive.data as { successCount: number; failureCount: number }).successCount).toBe(1);

    const refreshedActivity = handleDemoEmployerRequest('GET', '/employer/activity?limit=10');
    const types = (refreshedActivity.data as { items: Array<{ type: string }> }).items.map((i) => i.type);
    expect(types[0]).toBe('archive');
    expect(types[1]).toBe('stage_move');
  });

  it('sets and clears jm_demo_employer cookie via route handler', async () => {
    const demoReq = new NextRequest('http://localhost:3001/api/employer/auth/demo', {
      method: 'POST',
    });
    const loginRes = await POST(demoReq, { params: Promise.resolve({ path: ['auth', 'demo'] }) });
    expect(loginRes.status).toBe(200);
    expect(loginRes.cookies.get(DEMO_COOKIE_NAME)?.value).toBe('1');

    const meReq = new NextRequest('http://localhost:3001/api/employer/auth/me', {
      method: 'GET',
    });
    meReq.cookies.set(DEMO_COOKIE_NAME, '1');
    const meRes = await GET(meReq, { params: Promise.resolve({ path: ['auth', 'me'] }) });
    expect(meRes.status).toBe(200);
    const meJson = (await meRes.json()) as { company: { name: string } };
    expect(meJson.company.name).toContain('Acme Labs');

    const logoutReq = new NextRequest('http://localhost:3001/api/employer/auth/logout', {
      method: 'POST',
    });
    logoutReq.cookies.set(DEMO_COOKIE_NAME, '1');
    const logoutRes = await POST(logoutReq, {
      params: Promise.resolve({ path: ['auth', 'logout'] }),
    });
    expect(logoutRes.status).toBe(200);
    expect(logoutRes.cookies.get(DEMO_COOKIE_NAME)?.value).toBe('');
  });
});
