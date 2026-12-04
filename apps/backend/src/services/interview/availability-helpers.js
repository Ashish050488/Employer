// FILE: src/services/interview/availability-helpers.js
// Turns a teammate's recurring weekly availability into concrete candidate slots
// for a date range, minus anything that collides with an interview they are
// already on.
//
// SUGGESTS ONLY. Nothing here writes an interview_time. The employer reviews the
// list and confirms which slots to publish, because a recurring window is a
// statement of intent and a bookable slot is a promise to a candidate — turning
// the first into the second automatically would publish hours nobody re-read.
//
// Every calculation runs in the interviewer's own zone via luxon. Building slots
// in UTC and converting afterwards is the classic DST bug: on a transition day the
// window would land an hour early or late, exactly when someone is least likely to
// notice.

import { DateTime } from 'luxon';
import { col } from '../../Db/connection.js';
import { ObjectId } from 'mongodb';
import {
  listAvailabilityForUser, minutesFromTimeString,
} from '../../models/employer/interviewer-availability-model.js';
import { DEFAULT_TIMEZONE } from '../../models/employer/employer-user-profile-model.js';
import { getEmployerUserById } from '../../models/employer/employer-user-model.js';
import { INTERVIEW_STATUSES } from '../../models/interview/interview-constants.js';
import {
  DEFAULT_SCHEDULING_CONSTRAINTS, validateSchedulingConstraints,
} from '../employer/availability-validators.js';

/** A range wider than this is a mistake, and would generate thousands of slots. */
export const MAXIMUM_SUGGESTION_DAYS = 60;

const MILLISECONDS_PER_MINUTE = 60 * 1000;

/**
 * Interviews this person is already committed to inside the window.
 *
 * Reads `interviews`, not a bookings table: this codebase has no interview_bookings
 * collection — a scheduled interview IS the booking, and it carries the interviewer
 * list on interviewerEmployerUserIds. PROPOSED interviews count too: the candidate
 * has been offered those times and may accept at any moment, so offering them again
 * elsewhere would be double-booking with extra steps.
 */
async function loadBusyIntervals(companyId, employerUserId, rangeStart, rangeEnd) {
  const interviews = await col('interviews');
  const rows = await interviews.find({
    companyId: new ObjectId(String(companyId)),
    interviewerEmployerUserIds: new ObjectId(String(employerUserId)),
    status: { $in: [INTERVIEW_STATUSES.SCHEDULED, INTERVIEW_STATUSES.PROPOSED] },
  }).toArray();

  const busy = [];
  for (const row of rows) {
    // A scheduled interview has one confirmed startAtUtc; a proposed one has none
    // yet, so every slot it offered has to be treated as taken.
    const starts = row.startAtUtc
      ? [row.startAtUtc]
      : (row.proposedSlots ?? []).map((slot) => slot.startAtUtc).filter(Boolean);
    for (const start of starts) {
      const startMs = new Date(start).getTime();
      if (Number.isNaN(startMs)) continue;
      const endMs = startMs + (row.durationMinutes ?? 30) * MILLISECONDS_PER_MINUTE;
      if (endMs <= rangeStart.getTime() || startMs >= rangeEnd.getTime()) continue;
      busy.push({ startMs, endMs });
    }
  }
  return busy;
}

/** Half-open overlap with optional symmetric buffer around busy intervals. */
const overlaps = (slotStartMs, slotEndMs, busy, bufferMs = 0) =>
  busy.some((interval) => slotStartMs < interval.endMs + bufferMs && slotEndMs > interval.startMs - bufferMs);

/**
 * Pure slot generator applying minimum notice hours, inter-interview buffers,
 * and daily booking caps. Exported for unit tests and shared with suggestion route.
 */
export function generateFilteredSlots({
  windows,
  busy = [],
  dateRangeStart,
  dateRangeEnd,
  durationMinutes,
  timezone = DEFAULT_TIMEZONE,
  nowMs = Date.now(),
  constraints = DEFAULT_SCHEDULING_CONSTRAINTS,
}) {
  const duration = Number(durationMinutes) > 0 ? Number(durationMinutes) : 30;
  const rangeStart = new Date(dateRangeStart);
  const rangeEnd = new Date(dateRangeEnd);
  if (Number.isNaN(rangeStart.getTime()) || Number.isNaN(rangeEnd.getTime()) || rangeEnd <= rangeStart) {
    return { slots: [], skippedCount: 0, timezone };
  }

  const normalized = { ...DEFAULT_SCHEDULING_CONSTRAINTS, ...(constraints || {}) };
  const minNoticeMs = (Number(normalized.minNoticeHours) || 0) * 60 * MILLISECONDS_PER_MINUTE;
  const bufferMs = (Number(normalized.bufferMinutes) || 0) * MILLISECONDS_PER_MINUTE;
  const maxPerDay = normalized.maxBookingsPerDay;

  const bookingsByDay = new Map();
  if (maxPerDay != null) {
    for (const interval of busy) {
      const dayKey = DateTime.fromMillis(interval.startMs, { zone: timezone }).toISODate();
      bookingsByDay.set(dayKey, (bookingsByDay.get(dayKey) ?? 0) + 1);
    }
  }

  const windowByDay = new Map(windows.map((row) => [row.dayOfWeek, row]));
  const earliestAllowedMs = Math.max(rangeStart.getTime(), nowMs + minNoticeMs);
  const slots = [];
  let skippedCount = 0;

  let cursor = DateTime.fromJSDate(rangeStart, { zone: timezone }).startOf('day');
  const lastDay = DateTime.fromJSDate(rangeEnd, { zone: timezone }).startOf('day');
  for (let dayIndex = 0; dayIndex <= MAXIMUM_SUGGESTION_DAYS && cursor <= lastDay; dayIndex += 1) {
    const window = windowByDay.get(cursor.weekday % 7);
    if (!window) { cursor = cursor.plus({ days: 1 }); continue; }

    const startMinutes = minutesFromTimeString(window.startTime);
    const endMinutes = minutesFromTimeString(window.endTime);
    if (startMinutes == null || endMinutes == null) { cursor = cursor.plus({ days: 1 }); continue; }

    const dayKey = cursor.toISODate();
    const dayCapped = maxPerDay != null && (bookingsByDay.get(dayKey) ?? 0) >= maxPerDay;

    for (let offset = startMinutes; offset + duration <= endMinutes; offset += duration) {
      const slotStart = cursor.plus({ minutes: offset });
      const startMs = slotStart.toMillis();
      const endMs = startMs + duration * MILLISECONDS_PER_MINUTE;
      if (startMs < rangeStart.getTime() || endMs > rangeEnd.getTime()) continue;
      if (startMs < earliestAllowedMs || dayCapped || overlaps(startMs, endMs, busy, bufferMs)) {
        skippedCount += 1;
        continue;
      }
      slots.push(slotStart.toUTC().toISO());
    }
    cursor = cursor.plus({ days: 1 });
  }

  return { slots, skippedCount, timezone };
}

/**
 * Concrete slots from a teammate's weekly availability.
 *
 * @returns {{ slots: string[], skippedCount: number, timezone: string }}
 */
export async function suggestSlotsFromAvailability(
  companyId, employerUserId, dateRangeStart, dateRangeEnd, durationMinutes, constraintsOverride = null,
) {
  const [rowsRaw, user] = await Promise.all([
    listAvailabilityForUser(companyId, employerUserId),
    getEmployerUserById(employerUserId),
  ]);
  const rows = rowsRaw.filter((row) => row.isActive !== false);
  const timezone = rows[0]?.timezone || DEFAULT_TIMEZONE;
  if (rows.length === 0) return { slots: [], skippedCount: 0, timezone };

  const rangeStart = new Date(dateRangeStart);
  const rangeEnd = new Date(dateRangeEnd);
  if (Number.isNaN(rangeStart.getTime()) || Number.isNaN(rangeEnd.getTime()) || rangeEnd <= rangeStart) {
    return { slots: [], skippedCount: 0, timezone };
  }

  const busy = await loadBusyIntervals(companyId, employerUserId, rangeStart, rangeEnd);
  const constraints = constraintsOverride
    ? validateSchedulingConstraints(constraintsOverride)
    : validateSchedulingConstraints(user?.schedulingConstraints);

  return generateFilteredSlots({
    windows: rows,
    busy,
    dateRangeStart,
    dateRangeEnd,
    durationMinutes,
    timezone,
    constraints,
  });
}
