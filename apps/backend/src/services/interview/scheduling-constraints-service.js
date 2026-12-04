// FILE: src/services/interview/scheduling-constraints-service.js
// Enforces minimum notice hours, buffer minutes between interviews, and daily
// booking caps at public booking time.

import { DateTime } from 'luxon';
import { ObjectId } from 'mongodb';
import { col } from '../../Db/connection.js';
import { getEmployerUserById } from '../../models/employer/employer-user-model.js';
import { DEFAULT_TIMEZONE } from '../../models/employer/employer-user-profile-model.js';
import { INTERVIEW_ERROR_CODES, INTERVIEW_STATUSES } from '../../models/interview/interview-constants.js';
import { DEFAULT_SCHEDULING_CONSTRAINTS } from '../employer/availability-validators.js';

const MILLISECONDS_PER_MINUTE = 60 * 1000;

/**
 * Pure booking-time check for notice hours, buffer minutes, and daily booking caps.
 * Returns { allowed: true } or { allowed: false, code }.
 */
export function evaluateBookingConstraints({
  slotStartAtUtc,
  durationMinutes = 30,
  timezone = DEFAULT_TIMEZONE,
  existingBookings = [],
  constraints = DEFAULT_SCHEDULING_CONSTRAINTS,
  now = new Date(),
}) {
  const startMs = new Date(slotStartAtUtc).getTime();
  if (Number.isNaN(startMs)) return { allowed: false, code: INTERVIEW_ERROR_CODES.INVALID_SLOT };
  const endMs = startMs + (Number(durationMinutes) || 30) * MILLISECONDS_PER_MINUTE;

  const normalized = { ...DEFAULT_SCHEDULING_CONSTRAINTS, ...(constraints || {}) };
  const minNoticeMs = (Number(normalized.minNoticeHours) || 0) * 60 * MILLISECONDS_PER_MINUTE;
  if (minNoticeMs > 0 && startMs < now.getTime() + minNoticeMs) {
    return { allowed: false, code: INTERVIEW_ERROR_CODES.SLOT_TOO_SOON };
  }

  const bufferMs = (Number(normalized.bufferMinutes) || 0) * MILLISECONDS_PER_MINUTE;
  if (bufferMs > 0) {
    for (const booking of existingBookings) {
      const bStart = new Date(booking.startAtUtc).getTime();
      if (Number.isNaN(bStart)) continue;
      const bEnd = bStart + (Number(booking.durationMinutes) || 30) * MILLISECONDS_PER_MINUTE;
      if (startMs < bEnd + bufferMs && endMs > bStart - bufferMs) {
        return { allowed: false, code: INTERVIEW_ERROR_CODES.SLOT_CONFLICTS_WITH_BUFFER };
      }
    }
  }

  const maxPerDay = normalized.maxBookingsPerDay;
  if (maxPerDay != null) {
    const targetDay = DateTime.fromMillis(startMs, { zone: timezone }).toISODate();
    let countOnDay = 0;
    for (const booking of existingBookings) {
      const bStart = new Date(booking.startAtUtc).getTime();
      if (Number.isNaN(bStart)) continue;
      if (DateTime.fromMillis(bStart, { zone: timezone }).toISODate() === targetDay) {
        countOnDay += 1;
      }
    }
    if (countOnDay >= maxPerDay) {
      return { allowed: false, code: INTERVIEW_ERROR_CODES.DAILY_CAP_REACHED };
    }
  }

  return { allowed: true, code: null };
}

/**
 * Load lead interviewer's constraints + existing scheduled interviews and validate
 * the candidate's chosen slot. Best-effort when no interviewer is attached.
 */
export async function validateInterviewerConstraintsForBooking(
  interview,
  slotStartAtUtc,
  durationMinutes,
  now = new Date(),
) {
  const leadInterviewerId = interview?.interviewerEmployerUserIds?.[0];
  if (!leadInterviewerId || !interview?.companyId) return { allowed: true, code: null };

  const user = await getEmployerUserById(leadInterviewerId);
  const constraints = user?.schedulingConstraints;
  if (!constraints) return { allowed: true, code: null };

  const interviews = await col('interviews');
  const rows = await interviews.find({
    _id: { $ne: interview._id },
    companyId: new ObjectId(String(interview.companyId)),
    interviewerEmployerUserIds: new ObjectId(String(leadInterviewerId)),
    status: INTERVIEW_STATUSES.SCHEDULED,
    startAtUtc: { $ne: null },
  }).toArray();

  return evaluateBookingConstraints({
    slotStartAtUtc,
    durationMinutes,
    timezone: interview.timezoneId || user?.timezone || DEFAULT_TIMEZONE,
    existingBookings: rows,
    constraints,
    now,
  });
}
