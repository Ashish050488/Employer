// Prototype-only in-memory demo store for /employer when jm_demo_employer=1 is set.
// Never activates unless the user explicitly enters via the Demo Account button.

import type {
  EmployerCompany,
  EmployerUser,
} from '@/context/employer/employer-context-types';
import type {
  Applicant,
  ApplicantDetail,
  ApplicantFacets,
  ApplicantNote,
  ArchiveReason,
  CandidateTag,
  Stage,
} from '@/types/employer-applicants';
import type { EmployerAssignment } from '@/types/employer-assignments';
import type {
  DashboardActivityEvent,
  DashboardSummary,
} from '@/types/employer-dashboard';
import type { CompanyActivityItem } from '@/api/employer-activity-api';
import type { ReferralLink } from '@/api/employer-referrals-api';
import type { Interview } from '@/types/employer-interviews';
import type { Posting, ScreeningRules } from '@/types/employer-jobs';
import type { CompanyInvite, TeamMember } from '@/types/employer-team';

export const DEMO_COOKIE_NAME = 'jm_demo_employer';

interface DemoSchedulingConstraints {
  minNoticeHours: number;
  bufferMinutes: number;
  maxBookingsPerDay: number;
}

interface DemoState {
  employerUser: EmployerUser;
  company: EmployerCompany;
  stages: Stage[];
  archiveReasons: ArchiveReason[];
  tags: CandidateTag[];
  assignments: EmployerAssignment[];
  postings: Posting[];
  applicants: ApplicantDetail[];
  notesByApplication: Record<string, ApplicantNote[]>;
  interviews: Interview[];
  teamMembers: TeamMember[];
  invites: CompanyInvite[];
  referralLinks: ReferralLink[];
  activities: CompanyActivityItem[];
  availability: {
    timezoneId: string;
    weeklyWindows: Array<{ dayOfWeek: number; startTime: string; endTime: string }>;
    constraints: DemoSchedulingConstraints;
  };
}

function createInitialDemoState(): DemoState {
  const now = '2026-12-04T10:00:00.000Z';

  const employerUser: EmployerUser = {
    id: 'demo-user-founder',
    email: 'demo@acmelabs.example',
    name: 'Aarav Mehta (Demo)',
    picture: null,
    companyId: 'demo-company-acme',
    avatarUrl: null,
    timezone: 'Asia/Kolkata',
    jobTitle: 'Head of Engineering (Prototype)',
    notificationPreferences: {
      newApplication: true,
      stageChange: true,
      noteMention: true,
      interviewScheduled: true,
      interviewReminder: true,
      feedbackSubmitted: true,
      candidateHired: true,
      applicationDeadline: true,
    },
  };

  const company: EmployerCompany = {
    id: 'demo-company-acme',
    slug: 'acme-labs-demo',
    name: 'Acme Labs (Demo)',
    tagline: 'Developer tools & distributed infrastructure.',
    about: 'Prototype workspace so anyone can explore the JobMesh Hire employer experience without Google OAuth or MongoDB.',
    socialLinks: {
      github: 'https://github.com/Ashish050488/Employer',
    },
    website: 'https://jobmesh.in',
    logoUrl: null,
    plan: 'paid',
    retentionDays: 180,
    autoArchiveStaleDays: 30,
    privacyPolicyUrl: '/legal/privacy',
    dpoEmail: 'privacy@jobmesh.in',
    cultureSection: null,
    createdAt: '2026-11-01T08:00:00.000Z',
  };

  const stages: Stage[] = [
    { id: 'stage-applied', text: 'Applied', order: 0, isTerminal: false, isDefault: true, terminalType: null },
    { id: 'stage-shortlisted', text: 'Shortlisted', order: 1, isTerminal: false, isDefault: false, terminalType: null },
    { id: 'stage-interview', text: 'Interview', order: 2, isTerminal: false, isDefault: false, terminalType: null },
    { id: 'stage-offer', text: 'Offer', order: 3, isTerminal: false, isDefault: false, terminalType: null },
    { id: 'stage-hired', text: 'Hired', order: 4, isTerminal: true, isDefault: false, terminalType: 'hired' },
  ];

  const archiveReasons: ArchiveReason[] = [
    { id: 'reason-role-fit', text: 'Skills mismatch', type: 'non-hired', status: 'active' },
    { id: 'reason-withdrew', text: 'Candidate withdrew', type: 'non-hired', status: 'active' },
    { id: 'reason-hired', text: 'Offer accepted', type: 'hired', status: 'active' },
  ];

  const tags: CandidateTag[] = [
    { id: 'tag-strong-ts', name: 'strong-typescript', createdAt: now },
    { id: 'tag-referral', name: 'referral', createdAt: now },
    { id: 'tag-systems', name: 'systems', createdAt: now },
  ];

  const assignments: EmployerAssignment[] = [
    {
      id: 'assign-cli-parser',
      title: 'CLI Duration Parser Exercise',
      publicSummary: 'Build and test a duration parser parameter type with range checks.',
      descriptionMarkdown: 'Implement a clean parser supporting `ms`, `s`, `m`, `h`, `d` units with unit tests.',
      submissionInstructionsMarkdown: 'Upload a ZIP or PDF walkthrough of your approach.',
      estimatedHours: 3,
      allowedFileTypes: ['zip', 'pdf', 'md'],
      createdAt: '2026-11-10T09:00:00.000Z',
      updatedAt: '2026-11-12T09:00:00.000Z',
      archivedAt: null,
    },
  ];

  const postings: Posting[] = [
    {
      id: 'job-backend-eng',
      slug: 'senior-backend-engineer',
      title: 'Senior Backend Engineer (Node.js / TypeScript)',
      description: 'Design resilient APIs, background scoring queues, and developer tooling.',
      descriptionPlain: 'Design resilient APIs, background scoring queues, and developer tooling.',
      location: 'Bengaluru',
      workplaceType: 'hybrid',
      employmentType: 'full-time',
      salaryMin: 2400000,
      salaryMax: 3800000,
      salaryCurrency: 'INR',
      status: 'active',
      assignmentId: 'assign-cli-parser',
      applicationDeadline: null,
      autoCloseOnDeadline: false,
      postedAt: '2026-11-20T09:00:00.000Z',
      closedAt: null,
      createdAt: '2026-11-20T09:00:00.000Z',
      updatedAt: '2026-12-03T12:00:00.000Z',
      applicantCount: 3,
      viewCount: 142,
      screeningQuestions: [],
      screeningRules: {
        minYearsExperience: 3,
        autoShortlistOnPass: true,
        autoTagOnPass: ['strong-fit'],
        autoTagOnKnockout: ['needs-review'],
      },
    },
    {
      id: 'job-frontend-eng',
      slug: 'staff-frontend-engineer',
      title: 'Staff Frontend Engineer (Next.js / React)',
      description: 'Own the candidate pipeline UX, drag-and-drop workflows, and accessibility.',
      descriptionPlain: 'Own the candidate pipeline UX, drag-and-drop workflows, and accessibility.',
      location: 'Remote (India)',
      workplaceType: 'remote',
      employmentType: 'full-time',
      salaryMin: 2600000,
      salaryMax: 4200000,
      salaryCurrency: 'INR',
      status: 'active',
      assignmentId: null,
      applicationDeadline: null,
      autoCloseOnDeadline: false,
      postedAt: '2026-11-25T09:00:00.000Z',
      closedAt: null,
      createdAt: '2026-11-25T09:00:00.000Z',
      updatedAt: '2026-12-02T12:00:00.000Z',
      applicantCount: 1,
      viewCount: 89,
      screeningQuestions: [],
    },
  ];

  const applicants: ApplicantDetail[] = [
    {
      application: {
        id: 'app-1',
        jobId: 'job-backend-eng',
        contactId: 'contact-1',
        stageId: 'stage-interview',
        archived: null,
        appliedAt: '2026-12-01T11:20:00.000Z',
        coverNote: 'Built distributed job queues in Node.js and Python at my previous startup.',
        lastStageMovedAt: '2026-12-03T14:00:00.000Z',
        tags: ['strong-typescript', 'systems'],
        source: 'direct',
        sourceDetail: null,
      },
      contact: {
        id: 'contact-1',
        email: 'riya.sharma@example.com',
        fullName: 'Riya Sharma',
        phone: '+91 98765 43210',
        location: 'Bengaluru',
        githubUrl: 'https://github.com/riyasharma-demo',
        linkedinUrl: 'https://linkedin.com/in/riyasharma-demo',
      },
      score: {
        id: 'score-1',
        score: 91,
        tier: 'strong',
        matchedSkills: ['TypeScript', 'Node.js', 'MongoDB', 'Docker'],
        missingSkills: [],
        bonusSkills: ['Python', 'Pytest'],
        experienceFit: 'strong',
        locationFit: 'exact',
        explanation: 'Strong backend architecture depth with matching TypeScript, queue, and container tooling.',
        processedAt: '2026-12-01T11:22:00.000Z',
        processingError: null,
      },
      scoreJobStatus: {
        jobId: 'demo-score-job',
        status: 'done',
        attemptCount: 1,
        errorCode: null,
        nextTryAt: null,
        completedAt: '2026-12-01T11:22:00.000Z',
      },
      stageChanges: [
        {
          id: 'sc-1',
          fromStageId: 'stage-applied',
          toStageId: 'stage-shortlisted',
          movedByUserId: employerUser.id,
          note: null,
          movedAt: '2026-12-02T10:00:00.000Z',
        },
        {
          id: 'sc-2',
          fromStageId: 'stage-shortlisted',
          toStageId: 'stage-interview',
          movedByUserId: employerUser.id,
          note: null,
          movedAt: '2026-12-03T14:00:00.000Z',
        },
      ],
      resumeMeta: {
        id: 'resume-1',
        originalFilename: 'Riya_Sharma_Resume.pdf',
        mimeType: 'application/pdf',
        sizeBytes: 245120,
        uploadedAt: '2026-12-01T11:20:00.000Z',
      },
      resumeDownloadUrl: null,
      resumeDownloadExpiresAt: null,
    },
    {
      application: {
        id: 'app-2',
        jobId: 'job-backend-eng',
        contactId: 'contact-2',
        stageId: 'stage-shortlisted',
        archived: null,
        appliedAt: '2026-12-02T09:15:00.000Z',
        coverNote: 'Experienced in Express, Redis, and high-throughput PostgreSQL/MongoDB APIs.',
        lastStageMovedAt: '2026-12-03T09:00:00.000Z',
        tags: ['referral'],
        source: 'referral',
        sourceDetail: 'Aarav Mehta (Demo)',
      },
      contact: {
        id: 'contact-2',
        email: 'kabir.nair@example.com',
        fullName: 'Kabir Nair',
        phone: '+91 98111 22334',
        location: 'Pune',
      },
      score: {
        id: 'score-2',
        score: 84,
        tier: 'good',
        matchedSkills: ['Node.js', 'Express', 'MongoDB'],
        missingSkills: ['Docker'],
        experienceFit: 'good',
        locationFit: 'relocate',
        explanation: 'Solid API engineering background; slightly lighter on container orchestration.',
        processedAt: '2026-12-02T09:17:00.000Z',
        processingError: null,
      },
      scoreJobStatus: {
        jobId: 'demo-score-job',
        status: 'done',
        attemptCount: 1,
        errorCode: null,
        nextTryAt: null,
        completedAt: '2026-12-01T11:22:00.000Z',
      },
      stageChanges: [],
      resumeMeta: null,
      resumeDownloadUrl: null,
      resumeDownloadExpiresAt: null,
    },
    {
      application: {
        id: 'app-3',
        jobId: 'job-backend-eng',
        contactId: 'contact-3',
        stageId: 'stage-applied',
        archived: null,
        appliedAt: '2026-12-04T07:45:00.000Z',
        coverNote: null,
        lastStageMovedAt: '2026-12-04T07:45:00.000Z',
        tags: [],
        source: 'direct',
        sourceDetail: null,
      },
      contact: {
        id: 'contact-3',
        email: 'ananya.rao@example.com',
        fullName: 'Ananya Rao',
        phone: null,
        location: 'Hyderabad',
      },
      score: {
        id: 'score-3',
        score: 76,
        tier: 'good',
        matchedSkills: ['TypeScript', 'REST APIs'],
        missingSkills: ['MongoDB'],
        explanation: 'Good TypeScript fundamentals; backend database experience is mostly SQL.',
        processedAt: '2026-12-04T07:47:00.000Z',
        processingError: null,
      },
      scoreJobStatus: {
        jobId: 'demo-score-job',
        status: 'done',
        attemptCount: 1,
        errorCode: null,
        nextTryAt: null,
        completedAt: '2026-12-01T11:22:00.000Z',
      },
      stageChanges: [],
      resumeMeta: null,
      resumeDownloadUrl: null,
      resumeDownloadExpiresAt: null,
    },
    {
      application: {
        id: 'app-4',
        jobId: 'job-frontend-eng',
        contactId: 'contact-4',
        stageId: 'stage-shortlisted',
        archived: null,
        appliedAt: '2026-12-03T16:10:00.000Z',
        coverNote: 'Led Next.js App Router migration and design system rollout.',
        lastStageMovedAt: '2026-12-04T08:00:00.000Z',
        tags: ['strong-typescript'],
        source: 'direct',
        sourceDetail: null,
      },
      contact: {
        id: 'contact-4',
        email: 'dev.kapoor@example.com',
        fullName: 'Dev Kapoor',
        phone: null,
        location: 'Bengaluru',
      },
      score: {
        id: 'score-4',
        score: 88,
        tier: 'strong',
        matchedSkills: ['React', 'Next.js', 'TypeScript', 'Tailwind CSS'],
        missingSkills: [],
        explanation: 'Strong match on Next.js 15 App Router and accessible UI systems.',
        processedAt: '2026-12-03T16:12:00.000Z',
        processingError: null,
      },
      scoreJobStatus: {
        jobId: 'demo-score-job',
        status: 'done',
        attemptCount: 1,
        errorCode: null,
        nextTryAt: null,
        completedAt: '2026-12-01T11:22:00.000Z',
      },
      stageChanges: [],
      resumeMeta: null,
      resumeDownloadUrl: null,
      resumeDownloadExpiresAt: null,
    },
  ];

  const interviews: Interview[] = [
    {
      id: 'int-1',
      source: 'manual',
      applicationId: 'app-1',
      postingId: 'job-backend-eng',
      contactId: 'contact-1',
      status: 'scheduled',
      proposedSlots: [{ startAtUtc: '2026-12-06T10:30:00.000Z', durationMinutes: 45 }],
      selectedSlotIndex: 0,
      startAtUtc: '2026-12-06T10:30:00.000Z',
      timezoneId: 'Asia/Kolkata',
      durationMinutes: 45,
      mode: 'video',
      meetingUrl: 'https://meet.google.com/demo-acme-sync',
      locationText: null,
      calendarSequence: 1,
      interviewerEmployerUserIds: [employerUser.id],
      createdByEmployerUserId: employerUser.id,
      bookingTokenExpiresAt: '2026-12-10T10:30:00.000Z',
      bookedAt: '2026-12-03T15:00:00.000Z',
      cancelledAt: null,
      cancelReason: null,
      createdAt: '2026-12-03T14:30:00.000Z',
    },
  ];

  const teamMembers: TeamMember[] = [
    {
      id: 'member-founder',
      employerUserId: employerUser.id,
      name: employerUser.name,
      email: employerUser.email,
      picture: null,
      role: 'founder',
      isFounder: true,
      canMoveApplicants: true,
      canArchiveApplicants: true,
      invitedByEmployerUserId: null,
      joinedAt: '2026-11-01T08:00:00.000Z',
    },
    {
      id: 'member-recruiter',
      employerUserId: 'demo-user-recruiter',
      name: 'Neha Verma (Demo)',
      email: 'neha@acmelabs.example',
      picture: null,
      role: 'member',
      isFounder: false,
      canMoveApplicants: true,
      canArchiveApplicants: true,
      invitedByEmployerUserId: employerUser.id,
      joinedAt: '2026-11-05T10:00:00.000Z',
    },
  ];

  return {
    employerUser,
    company,
    stages,
    archiveReasons,
    tags,
    assignments,
    postings,
    applicants,
    notesByApplication: {
      'app-1': [
        {
          id: 'note-1',
          applicationId: 'app-1',
          authorEmployerUserId: employerUser.id,
          authorName: employerUser.name,
          authorEmail: employerUser.email,
          body: 'Strong systems background. Proceed to technical panel.',
          mentionedUserIds: [],
          createdAt: '2026-12-03T14:05:00.000Z',
          updatedAt: '2026-12-03T14:05:00.000Z',
        },
      ],
    },
    interviews,
    teamMembers,
    invites: [],
    referralLinks: [
      {
        id: 'ref-job-backend-eng',
        token: 'demo-ref-token',
        postingId: 'job-backend-eng',
        employerUserId: employerUser.id,
        referrerName: employerUser.name,
        clickCount: 12,
        applicationCount: 1,
        isActive: true,
        expiresAt: '2026-12-31T23:59:59.000Z',
        maxUses: 25,
        conversionRate: 0.0833,
        remainingUses: 24,
        isExpired: false,
        isCapped: false,
        createdAt: '2026-12-01T00:00:00.000Z',
        referralUrl: 'http://localhost:3001/apply/acme-labs-demo/job-backend-eng?ref=demo',
      },
    ],
    activities: buildInitialCompanyActivity(),
    availability: {
      timezoneId: 'Asia/Kolkata',
      weeklyWindows: [
        { dayOfWeek: 1, startTime: '10:00', endTime: '17:00' },
        { dayOfWeek: 3, startTime: '10:00', endTime: '17:00' },
      ],
      constraints: {
        minNoticeHours: 24,
        bufferMinutes: 15,
        maxBookingsPerDay: 4,
      },
    },
  };
}

const globalForDemo = globalThis as unknown as { __jobmeshDemoState?: DemoState };

export function getDemoState(): DemoState {
  if (!globalForDemo.__jobmeshDemoState) {
    globalForDemo.__jobmeshDemoState = createInitialDemoState();
  }
  return globalForDemo.__jobmeshDemoState;
}

function buildDashboardSummary(state: DemoState): DashboardSummary {
  const activePostings = state.postings.filter((p) => p.status === 'active');
  const activeApplicants = state.applicants.filter((a) => !a.application.archived);
  const scored = activeApplicants.map((a) => a.score?.score).filter((s): s is number => typeof s === 'number');
  const avgAiScore = scored.length ? Math.round(scored.reduce((a, b) => a + b, 0) / scored.length) : null;

  const activeJobs = activePostings.map((p) => {
    const jobApps = activeApplicants.filter((a) => a.application.jobId === p.id);
    const countStage = (stageId: string) => jobApps.filter((a) => a.application.stageId === stageId).length;
    return {
      id: p.id,
      title: p.title,
      location: p.location,
      workplaceType: p.workplaceType,
      applicantCount: jobApps.length,
      daysOpen: 14,
      stageCounts: {
        applied: countStage('stage-applied'),
        shortlisted: countStage('stage-shortlisted'),
        interview: countStage('stage-interview'),
        offer: countStage('stage-offer'),
        hired: countStage('stage-hired'),
      },
    };
  });

  const stageNames = new Map(state.stages.map((s) => [s.id, s.text]));
  const jobTitles = new Map(state.postings.map((p) => [p.id, p.title]));

  const topCandidates = [...activeApplicants]
    .sort((a, b) => (b.score?.score ?? 0) - (a.score?.score ?? 0))
    .slice(0, 5)
    .map((a) => ({
      applicationId: a.application.id,
      contactName: a.contact?.fullName ?? null,
      contactEmail: a.contact?.email ?? null,
      postingTitle: jobTitles.get(a.application.jobId) ?? null,
      stage: stageNames.get(a.application.stageId) ?? null,
      score: a.score?.score ?? null,
      appliedAt: a.application.appliedAt,
    }));

  return {
    kpis: {
      activeJobs: activePostings.length,
      totalApplicants: activeApplicants.length,
      interviewsThisWeek: state.interviews.filter((i) => i.status === 'scheduled').length,
      avgAiScore,
      avgDaysToHire: 18,
    },
    activeJobs,
    topCandidates,
  };
}

function buildDashboardActivity(): DashboardActivityEvent[] {
  return [
    {
      type: 'interview_booked',
      candidateName: 'Riya Sharma',
      postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
      interviewTime: '2026-12-06T10:30:00.000Z',
      timestamp: '2026-12-03T15:00:00.000Z',
    },
    {
      type: 'stage_move',
      candidateName: 'Riya Sharma',
      postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
      fromStage: 'Shortlisted',
      toStage: 'Interview',
      timestamp: '2026-12-03T14:00:00.000Z',
    },
    {
      type: 'score_completed',
      candidateName: 'Dev Kapoor',
      postingTitle: 'Staff Frontend Engineer (Next.js / React)',
      score: 88,
      timestamp: '2026-12-03T16:12:00.000Z',
    },
    {
      type: 'application',
      candidateName: 'Ananya Rao',
      postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
      timestamp: '2026-12-04T07:45:00.000Z',
    },
  ];
}

function buildInitialCompanyActivity(): CompanyActivityItem[] {
  return [
    {
      type: 'interview_scheduled',
      applicationId: 'app-1',
      candidateName: 'Riya Sharma',
      postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
      actorName: null,
      timestamp: '2026-12-03T15:00:00.000Z',
      details: {
        fromStage: null,
        toStage: null,
        note: null,
        interviewTime: '2026-12-06T10:30:00.000Z',
      },
    },
    {
      type: 'stage_move',
      applicationId: 'app-1',
      candidateName: 'Riya Sharma',
      postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
      actorName: 'Aarav Mehta (Demo)',
      timestamp: '2026-12-03T14:00:00.000Z',
      details: {
        fromStage: 'Shortlisted',
        toStage: 'Interview',
        note: null,
        interviewTime: null,
      },
    },
    {
      type: 'note',
      applicationId: 'app-1',
      candidateName: 'Riya Sharma',
      postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
      actorName: 'Aarav Mehta (Demo)',
      timestamp: '2026-12-03T14:05:00.000Z',
      details: {
        fromStage: null,
        toStage: null,
        note: 'Strong systems background. Proceed to technical panel.',
        interviewTime: null,
      },
    },
    {
      type: 'application_received',
      applicationId: 'app-3',
      candidateName: 'Ananya Rao',
      postingTitle: 'Senior Backend Engineer (Node.js / TypeScript)',
      actorName: null,
      timestamp: '2026-12-04T07:45:00.000Z',
      details: {
        fromStage: null,
        toStage: null,
        note: null,
        interviewTime: null,
      },
    },
  ];
}

function toApplicantSummary(detail: ApplicantDetail): Applicant {
  return {
    application: detail.application,
    contact: detail.contact,
    score: detail.score,
    applicationCount: detail.applicationCount,
    assignment: detail.assignment,
  };
}

function decorateReferralLink(link: ReferralLink, now = new Date()): ReferralLink {
  const clicks = link.clickCount ?? 0;
  const apps = link.applicationCount ?? 0;
  const conversionRate = clicks > 0 ? Number((apps / clicks).toFixed(4)) : 0;
  const remainingUses = link.maxUses != null ? Math.max(0, link.maxUses - apps) : null;
  const isExpired = link.expiresAt ? new Date(link.expiresAt).getTime() <= now.getTime() : false;
  const isCapped = remainingUses !== null && remainingUses <= 0;
  return {
    ...link,
    conversionRate,
    remainingUses,
    isExpired,
    isCapped,
  };
}

export function handleDemoEmployerRequest(
  method: string,
  pathWithQuery: string,
  body: Record<string, unknown> | null = null,
): { status: number; data: unknown } {
  const state = getDemoState();
  const [pathname, queryString = ''] = pathWithQuery.split('?');
  const normalized = pathname.replace(/\/+$/, '') || '/';
  const searchParams = new URLSearchParams(queryString);
  const upperMethod = method.toUpperCase();

  if (normalized === '/employer/auth/me' && upperMethod === 'GET') {
    return { status: 200, data: { employerUser: state.employerUser, company: state.company } };
  }
  if (normalized === '/employer/auth/logout' && upperMethod === 'POST') {
    return { status: 200, data: { success: true } };
  }

  if (normalized === '/employer/dashboard/summary' && upperMethod === 'GET') {
    return { status: 200, data: { data: buildDashboardSummary(state) } };
  }
  if (normalized === '/employer/dashboard/activity' && upperMethod === 'GET') {
    return { status: 200, data: { data: buildDashboardActivity() } };
  }

  if (normalized === '/employer/company') {
    if (upperMethod === 'GET') return { status: 200, data: { company: state.company } };
    if (upperMethod === 'PATCH' && body) {
      state.company = { ...state.company, ...(body as Partial<EmployerCompany>) };
      return { status: 200, data: { company: state.company } };
    }
  }

  if (normalized === '/employer/company/rejection-templates' && upperMethod === 'GET') {
    return {
      status: 200,
      data: {
        rejectionEmailTemplates: {
          application: null,
          positionFilled: null,
          postInterview: null,
        },
      },
    };
  }

  if (normalized === '/employer/me') {
    if (upperMethod === 'PATCH' && body) {
      state.employerUser = { ...state.employerUser, ...(body as Partial<EmployerUser>) };
      return { status: 200, data: { employerUser: state.employerUser } };
    }
  }

  if (normalized === '/employer/me/availability') {
    if (upperMethod === 'GET') return { status: 200, data: state.availability };
    if ((upperMethod === 'PUT' || upperMethod === 'PATCH') && body) {
      const nextConstraints =
        body.constraints && typeof body.constraints === 'object'
          ? { ...state.availability.constraints, ...(body.constraints as Partial<DemoSchedulingConstraints>) }
          : state.availability.constraints;
      state.availability = {
        ...state.availability,
        ...(body as Partial<typeof state.availability>),
        constraints: nextConstraints,
      };
      return { status: 200, data: state.availability };
    }
  }

  if (normalized === '/employer/me/availability/suggestions' && upperMethod === 'GET') {
    const durationMinutes = Math.max(15, Number(searchParams.get('durationMinutes') ?? 30));
    const count = Math.min(10, Math.max(1, Number(searchParams.get('count') ?? 3)));
    const baseMs = Date.now() + Math.max(1, state.availability.constraints.minNoticeHours) * 3600 * 1000;
    const stepMs = (durationMinutes + state.availability.constraints.bufferMinutes) * 60 * 1000;
    const slots = Array.from({ length: count }, (_, idx) => {
      const startAtUtc = new Date(baseMs + idx * stepMs).toISOString();
      return { startAtUtc, durationMinutes };
    });
    return {
      status: 200,
      data: {
        slots,
        skippedCount: 0,
        timezone: state.availability.timezoneId,
      },
    };
  }

  if (normalized === '/employer/stages' && upperMethod === 'GET') {
    return { status: 200, data: { stages: state.stages } };
  }
  if (normalized === '/employer/archive-reasons' && upperMethod === 'GET') {
    return { status: 200, data: { reasons: state.archiveReasons, archiveReasons: state.archiveReasons } };
  }
  if (normalized === '/employer/tags') {
    if (upperMethod === 'GET') return { status: 200, data: { tags: state.tags } };
    if (upperMethod === 'POST' && typeof body?.name === 'string') {
      const tag: CandidateTag = {
        id: `tag-${Date.now()}`,
        name: body.name.trim().toLowerCase(),
        createdAt: new Date().toISOString(),
      };
      state.tags.push(tag);
      return { status: 201, data: { tag } };
    }
  }

  if (normalized === '/employer/team/members' && upperMethod === 'GET') {
    return { status: 200, data: { members: state.teamMembers } };
  }
  if (normalized === '/employer/team/invites' && upperMethod === 'GET') {
    return { status: 200, data: { invites: state.invites } };
  }

  if (normalized === '/employer/assignments') {
    if (upperMethod === 'GET') {
      const includeArchived = searchParams.get('includeArchived') === 'true';
      const assignments = includeArchived
        ? state.assignments
        : state.assignments.filter((a) => !a.archivedAt);
      return { status: 200, data: { assignments } };
    }
    if (upperMethod === 'POST' && body) {
      const created: EmployerAssignment = {
        id: `assign-${Date.now()}`,
        title: String(body.title ?? 'Demo Assignment'),
        publicSummary: String(body.publicSummary ?? ''),
        descriptionMarkdown: String(body.descriptionMarkdown ?? ''),
        submissionInstructionsMarkdown: String(body.submissionInstructionsMarkdown ?? ''),
        estimatedHours: Number(body.estimatedHours ?? 2),
        allowedFileTypes: Array.isArray(body.allowedFileTypes)
          ? (body.allowedFileTypes as string[])
          : ['zip', 'pdf'],
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
        archivedAt: null,
      };
      state.assignments.unshift(created);
      return { status: 201, data: { assignment: created } };
    }
  }

  if (normalized === '/employer/jobs') {
    if (upperMethod === 'GET') {
      const statusFilter = searchParams.get('status');
      const filtered = statusFilter
        ? state.postings.filter((p) => p.status === statusFilter)
        : state.postings;
      return { status: 200, data: { postings: filtered, totalCount: filtered.length } };
    }
    if (upperMethod === 'POST' && body) {
      const title = String(body.title ?? 'New Demo Role');
      const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'demo-role';
      const nowIso = new Date().toISOString();
      const created: Posting = {
        id: `job-${Date.now()}`,
        slug,
        title,
        description: String(body.description ?? ''),
        descriptionPlain: String(body.description ?? ''),
        location: String(body.location ?? 'Remote'),
        workplaceType: (body.workplaceType as Posting['workplaceType']) ?? 'remote',
        employmentType: (body.employmentType as Posting['employmentType']) ?? 'full-time',
        salaryMin: typeof body.salaryMin === 'number' ? body.salaryMin : null,
        salaryMax: typeof body.salaryMax === 'number' ? body.salaryMax : null,
        salaryCurrency: 'INR',
        status: (body.status as Posting['status']) ?? 'active',
        assignmentId: null,
        applicationDeadline: null,
        autoCloseOnDeadline: false,
        postedAt: nowIso,
        closedAt: null,
        createdAt: nowIso,
        updatedAt: nowIso,
        applicantCount: 0,
        viewCount: 0,
        screeningQuestions: [],
        screeningRules:
          body.screeningRules && typeof body.screeningRules === 'object'
            ? (body.screeningRules as ScreeningRules)
            : null,
      };
      state.postings.unshift(created);
      return { status: 201, data: { posting: created } };
    }
  }

  const jobApplicantsMatch = normalized.match(/^\/employer\/jobs\/([^/]+)\/applicants$/);
  if (jobApplicantsMatch && upperMethod === 'GET') {
    const jobId = decodeURIComponent(jobApplicantsMatch[1]);
    const list = state.applicants
      .filter((a) => a.application.jobId === jobId)
      .map(toApplicantSummary);
    return { status: 200, data: { applicants: list } };
  }

  const jobFacetsMatch = normalized.match(/^\/employer\/jobs\/([^/]+)\/applicants\/facets$/);
  if (jobFacetsMatch && upperMethod === 'GET') {
    const facets: ApplicantFacets = {
      skills: [
        { skill: 'TypeScript', count: 3 },
        { skill: 'Node.js', count: 2 },
        { skill: 'MongoDB', count: 2 },
      ],
      cities: [
        { city: 'Bengaluru', count: 2 },
        { city: 'Pune', count: 1 },
        { city: 'Hyderabad', count: 1 },
      ],
    };
    return { status: 200, data: facets };
  }

  const jobViewsMatch = normalized.match(/^\/employer\/jobs\/([^/]+)\/(saved-views|views|referrals|interview-times)$/);
  if (jobViewsMatch && upperMethod === 'GET') {
    const jobId = decodeURIComponent(jobViewsMatch[1]);
    const kind = jobViewsMatch[2];
    if (kind === 'saved-views' || kind === 'views') return { status: 200, data: { views: [] } };
    if (kind === 'referrals') {
      const referralLinks = state.referralLinks
        .filter((l) => l.postingId === jobId)
        .map((l) => decorateReferralLink(l));
      return { status: 200, data: { referralLinks } };
    }
    return { status: 200, data: { times: [], slots: [] } };
  }

  const postingReferralsMatch = normalized.match(/^\/employer\/postings\/([^/]+)\/(referral-links|referral-link)$/);
  if (postingReferralsMatch) {
    const postingId = decodeURIComponent(postingReferralsMatch[1]);
    if (postingReferralsMatch[2] === 'referral-links' && upperMethod === 'GET') {
      const referralLinks = state.referralLinks
        .filter((l) => l.postingId === postingId)
        .map((l) => decorateReferralLink(l));
      return { status: 200, data: { referralLinks } };
    }
    if (postingReferralsMatch[2] === 'referral-link' && upperMethod === 'POST') {
      const existing = state.referralLinks.find((l) => l.postingId === postingId && l.isActive);
      const expiresAt = body && 'expiresAt' in body ? (body.expiresAt as string | null) : undefined;
      const maxUses = body && 'maxUses' in body ? (body.maxUses as number | null) : undefined;
      if (existing) {
        if (expiresAt !== undefined) existing.expiresAt = expiresAt;
        if (maxUses !== undefined) existing.maxUses = maxUses;
        return { status: 200, data: { referralLink: decorateReferralLink(existing) } };
      }
      const created: ReferralLink = decorateReferralLink({
        id: `ref-${postingId}-${Date.now()}`,
        token: `demo-ref-${postingId}`,
        postingId,
        employerUserId: state.employerUser.id,
        referrerName: state.employerUser.name,
        clickCount: 0,
        applicationCount: 0,
        isActive: true,
        expiresAt: expiresAt ?? null,
        maxUses: maxUses ?? null,
        createdAt: new Date().toISOString(),
        referralUrl: `http://localhost:3001/apply/acme-labs-demo/${postingId}?ref=demo-${postingId}`,
      });
      state.referralLinks.unshift(created);
      return { status: 201, data: { referralLink: created } };
    }
  }

  const referralLinkSingleMatch = normalized.match(/^\/employer\/referral-links\/([^/]+)$/);
  if (referralLinkSingleMatch) {
    const linkId = decodeURIComponent(referralLinkSingleMatch[1]);
    const found = state.referralLinks.find((l) => l.id === linkId);
    if (!found) return { status: 404, data: { error: 'Referral link not found', code: 'NOT_FOUND' } };
    if (upperMethod === 'PATCH' && body) {
      if ('expiresAt' in body) found.expiresAt = body.expiresAt as string | null;
      if ('maxUses' in body) found.maxUses = body.maxUses as number | null;
      if (typeof body.isActive === 'boolean') found.isActive = body.isActive;
      return { status: 200, data: { referralLink: decorateReferralLink(found) } };
    }
    if (upperMethod === 'DELETE') {
      found.isActive = false;
      return { status: 200, data: { referralLink: decorateReferralLink(found) } };
    }
  }

  const jobSingleMatch = normalized.match(/^\/employer\/jobs\/([^/]+)$/);
  if (jobSingleMatch) {
    const jobId = decodeURIComponent(jobSingleMatch[1]);
    const posting = state.postings.find((p) => p.id === jobId);
    if (!posting) return { status: 404, data: { error: 'Posting not found', code: 'NOT_FOUND' } };
    if (upperMethod === 'GET') return { status: 200, data: { posting } };
    if (upperMethod === 'PATCH' && body) {
      Object.assign(posting, body, { updatedAt: new Date().toISOString() });
      return { status: 200, data: { posting } };
    }
  }

  if (normalized === '/employer/applicants/bulk-move' && upperMethod === 'POST' && body) {
    const applicationIds = Array.isArray(body.applicationIds) ? (body.applicationIds as string[]) : [];
    const targetStageId = String(body.targetStageId ?? '');
    const targetStage = state.stages.find((s) => s.id === targetStageId);
    if (!targetStage) {
      return { status: 404, data: { error: 'Target stage not found', code: 'STAGE_NOT_FOUND' } };
    }
    const stageNames = new Map(state.stages.map((s) => [s.id, s.text]));
    const jobTitles = new Map(state.postings.map((p) => [p.id, p.title]));
    let moved = 0;
    const failures: Array<{ applicationId: string; reason: string }> = [];
    const nowIso = new Date().toISOString();

    for (const appId of applicationIds) {
      const found = state.applicants.find((a) => a.application.id === appId);
      if (!found) {
        failures.push({ applicationId: appId, reason: 'Application not found' });
        continue;
      }
      const fromStageId = found.application.stageId;
      found.application.stageId = targetStageId;
      found.application.lastStageMovedAt = nowIso;
      found.stageChanges.push({
        id: `sc-${Date.now()}-${moved}`,
        fromStageId,
        toStageId: targetStageId,
        movedByUserId: state.employerUser.id,
        note: 'Bulk stage move',
        movedAt: nowIso,
      });
      state.activities.unshift({
        type: 'stage_move',
        applicationId: appId,
        candidateName: found.contact?.fullName ?? null,
        postingTitle: jobTitles.get(found.application.jobId) ?? null,
        actorName: state.employerUser.name,
        timestamp: nowIso,
        details: {
          fromStage: stageNames.get(fromStageId) ?? fromStageId,
          toStage: targetStage.text,
          note: 'Bulk stage move',
          interviewTime: null,
        },
      });
      moved += 1;
    }

    return {
      status: 200,
      data: {
        data: {
          moved,
          failed: failures.length,
          failures,
        },
      },
    };
  }

  if (normalized === '/employer/applicants/bulk/archive' && upperMethod === 'POST' && body) {
    const applicationIds = Array.isArray(body.applicationIds) ? (body.applicationIds as string[]) : [];
    const reasonId = String(body.reasonId ?? 'reason-role-fit');
    const reason = state.archiveReasons.find((r) => r.id === reasonId);
    if (!reason) {
      return { status: 404, data: { error: 'Archive reason not found', code: 'REASON_NOT_FOUND' } };
    }
    const noteText = typeof body.note === 'string' ? body.note : undefined;
    const jobTitles = new Map(state.postings.map((p) => [p.id, p.title]));
    const succeeded: Array<{ id: string }> = [];
    const failed: Array<{ id: string; code: string; message: string }> = [];
    const nowIso = new Date().toISOString();

    for (const appId of applicationIds) {
      const found = state.applicants.find((a) => a.application.id === appId);
      if (!found) {
        failed.push({ id: appId, code: 'NOT_FOUND', message: 'Application not found' });
        continue;
      }
      found.application.archived = { at: nowIso, reasonId: reason.id, note: noteText };
      state.activities.unshift({
        type: 'archive',
        applicationId: appId,
        candidateName: found.contact?.fullName ?? null,
        postingTitle: jobTitles.get(found.application.jobId) ?? null,
        actorName: state.employerUser.name,
        timestamp: nowIso,
        details: {
          fromStage: null,
          toStage: reason.text,
          note: noteText ?? null,
          interviewTime: null,
        },
      });
      succeeded.push({ id: appId });
    }

    return {
      status: 200,
      data: {
        succeeded,
        failed,
        total: applicationIds.length,
        successCount: succeeded.length,
        failureCount: failed.length,
      },
    };
  }

  const appDetailMatch = normalized.match(/^\/employer\/applicants\/([^/]+)$/);
  if (appDetailMatch && upperMethod === 'GET') {
    const appId = decodeURIComponent(appDetailMatch[1]);
    const found = state.applicants.find((a) => a.application.id === appId);
    if (!found) return { status: 404, data: { error: 'Applicant not found', code: 'NOT_FOUND' } };
    return { status: 200, data: { applicant: found } };
  }

  const appStageMatch = normalized.match(/^\/employer\/applicants\/([^/]+)\/(stage|move)$/);
  if (appStageMatch && (upperMethod === 'PATCH' || upperMethod === 'POST') && body) {
    const appId = decodeURIComponent(appStageMatch[1]);
    const found = state.applicants.find((a) => a.application.id === appId);
    if (!found) return { status: 404, data: { error: 'Applicant not found', code: 'NOT_FOUND' } };
    const toStageId = String(body.stageId ?? found.application.stageId);
    const fromStageId = found.application.stageId;
    found.application.stageId = toStageId;
    found.application.lastStageMovedAt = new Date().toISOString();
    found.stageChanges.push({
      id: `sc-${Date.now()}`,
      fromStageId,
      toStageId,
      movedByUserId: state.employerUser.id,
      note: typeof body.note === 'string' ? body.note : null,
      movedAt: new Date().toISOString(),
    });
    return { status: 200, data: { applicant: found, application: found.application } };
  }

  const appArchiveMatch = normalized.match(/^\/employer\/applicants\/([^/]+)\/(archive|unarchive)$/);
  if (appArchiveMatch && upperMethod === 'POST') {
    const appId = decodeURIComponent(appArchiveMatch[1]);
    const found = state.applicants.find((a) => a.application.id === appId);
    if (!found) return { status: 404, data: { error: 'Applicant not found', code: 'NOT_FOUND' } };
    if (appArchiveMatch[2] === 'archive') {
      found.application.archived = {
        at: new Date().toISOString(),
        reasonId: String(body?.reasonId ?? 'reason-role-fit'),
        note: typeof body?.note === 'string' ? body.note : undefined,
      };
    } else {
      found.application.archived = null;
    }
    return { status: 200, data: { application: found.application } };
  }

  const appTimelineMatch = normalized.match(/^\/employer\/applicants\/([^/]+)\/timeline$/);
  if (appTimelineMatch && upperMethod === 'GET') {
    return { status: 200, data: { data: [] } };
  }

  const appNotesMatch = normalized.match(/^\/employer\/applicants\/([^/]+)\/notes$/);
  if (appNotesMatch) {
    const appId = decodeURIComponent(appNotesMatch[1]);
    if (upperMethod === 'GET') {
      return { status: 200, data: { notes: state.notesByApplication[appId] ?? [] } };
    }
    if (upperMethod === 'POST' && typeof body?.body === 'string') {
      const note: ApplicantNote = {
        id: `note-${Date.now()}`,
        applicationId: appId,
        authorEmployerUserId: state.employerUser.id,
        authorName: state.employerUser.name,
        authorEmail: state.employerUser.email,
        body: body.body,
        mentionedUserIds: [],
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
      };
      state.notesByApplication[appId] = [...(state.notesByApplication[appId] ?? []), note];
      return { status: 201, data: { note } };
    }
  }

  const appExtraMatch = normalized.match(/^\/employer\/applicants\/([^/]+)\/(interviews|feedback-summary)$/);
  if (appExtraMatch && upperMethod === 'GET') {
    const appId = decodeURIComponent(appExtraMatch[1]);
    if (appExtraMatch[2] === 'interviews') {
      return {
        status: 200,
        data: { interviews: state.interviews.filter((i) => i.applicationId === appId) },
      };
    }
    return {
      status: 200,
      data: {
        summary: {
          totalInterviews: 0,
          completedInterviews: 0,
          recommendations: {},
          overallSignal: null,
          averageScore: null,
          viewerOwesFeedback: false,
          feedbackSummaries: [],
        },
      },
    };
  }

  if (normalized === '/employer/interviews' && upperMethod === 'GET') {
    return { status: 200, data: { interviews: state.interviews } };
  }

  if (normalized === '/employer/activity' && upperMethod === 'GET') {
    const limit = Math.max(1, Number(searchParams.get('limit') ?? 25));
    return { status: 200, data: { items: state.activities.slice(0, limit), nextBefore: null } };
  }

  return { status: 200, data: {} };
}
