// FILE: tests/services/scheduling-constraints.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';

import { validateSchedulingConstraints } from '../../src/services/employer/availability-validators.js';
import { generateFilteredSlots } from '../../src/services/interview/availability-helpers.js';
import { evaluateBookingConstraints } from '../../src/services/interview/scheduling-constraints-service.js';
import { bookPoolInterviewByToken } from '../../src/services/interview/interview-pool-booking-service.js';
import { INTERVIEW_ERROR_CODES, INTERVIEW_STATUSES } from '../../src/models/interview/interview-constants.js';

test('validateSchedulingConstraints enforces bounds and defaults', () => {
  assert.deepEqual(validateSchedulingConstraints(null), {
    minNoticeHours: 1,
    bufferMinutes: 0,
    maxBookingsPerDay: null,
  });

  assert.deepEqual(
    validateSchedulingConstraints({ minNoticeHours: 24, bufferMinutes: 15, maxBookingsPerDay: 3 }),
    { minNoticeHours: 24, bufferMinutes: 15, maxBookingsPerDay: 3 },
  );

  assert.throws(() => validateSchedulingConstraints({ minNoticeHours: 200 }), /0 and 168/);
  assert.throws(() => validateSchedulingConstraints({ bufferMinutes: 15.5 }), /whole number/);
  assert.throws(() => validateSchedulingConstraints({ maxBookingsPerDay: 0 }), /between 1 and 50/);
});

test('generateFilteredSlots applies minNoticeHours, bufferMinutes, and maxBookingsPerDay', () => {
  // Monday 2026-08-10 09:00-12:00 UTC
  const nowMs = new Date('2026-08-10T08:00:00Z').getTime();
  const rangeStart = '2026-08-10T00:00:00Z';
  const rangeEnd = '2026-08-11T23:59:59Z';
  const windows = [
    { dayOfWeek: 1, startTime: '09:00', endTime: '12:00', isActive: true },
    { dayOfWeek: 2, startTime: '09:00', endTime: '11:00', isActive: true },
  ];
  const busy = [
    // Monday 10:00-10:30 booked
    {
      startMs: new Date('2026-08-10T10:00:00Z').getTime(),
      endMs: new Date('2026-08-10T10:30:00Z').getTime(),
    },
  ];

  // With 2h min notice (now=08:00 -> earliest 10:00) + 30m buffer around 10:00-10:30 (blocks 09:30, 10:00, 10:30)
  // + maxBookingsPerDay=1 (Monday already has 1 booking, so all Monday slots blocked; Tuesday open!)
  const res = generateFilteredSlots({
    windows,
    busy,
    dateRangeStart: rangeStart,
    dateRangeEnd: rangeEnd,
    durationMinutes: 30,
    timezone: 'UTC',
    nowMs,
    constraints: { minNoticeHours: 2, bufferMinutes: 30, maxBookingsPerDay: 1 },
  });

  assert.ok(res.slots.every((s) => s.startsWith('2026-08-11T')));
  assert.equal(res.slots.length, 4); // Tue 09:00, 09:30, 10:00, 10:30
  assert.equal(res.skippedCount, 6); // Mon 6 slots skipped due to notice/daily cap
});

test('evaluateBookingConstraints blocks buffer conflicts, notice violations, and daily caps', () => {
  const now = new Date('2026-08-10T08:00:00Z');
  const existingBookings = [
    { startAtUtc: new Date('2026-08-10T10:00:00Z'), durationMinutes: 30 },
  ];

  const tooSoon = evaluateBookingConstraints({
    slotStartAtUtc: '2026-08-10T09:00:00Z',
    durationMinutes: 30,
    timezone: 'UTC',
    existingBookings,
    constraints: { minNoticeHours: 4, bufferMinutes: 15, maxBookingsPerDay: 3 },
    now,
  });
  assert.equal(tooSoon.allowed, false);
  assert.equal(tooSoon.code, INTERVIEW_ERROR_CODES.SLOT_TOO_SOON);

  const bufferHit = evaluateBookingConstraints({
    slotStartAtUtc: '2026-08-10T10:30:00Z',
    durationMinutes: 30,
    timezone: 'UTC',
    existingBookings,
    constraints: { minNoticeHours: 1, bufferMinutes: 15, maxBookingsPerDay: 3 },
    now,
  });
  assert.equal(bufferHit.allowed, false);
  assert.equal(bufferHit.code, INTERVIEW_ERROR_CODES.SLOT_CONFLICTS_WITH_BUFFER);

  const capHit = evaluateBookingConstraints({
    slotStartAtUtc: '2026-08-10T14:00:00Z',
    durationMinutes: 30,
    timezone: 'UTC',
    existingBookings,
    constraints: { minNoticeHours: 1, bufferMinutes: 15, maxBookingsPerDay: 1 },
    now,
  });
  assert.equal(capHit.allowed, false);
  assert.equal(capHit.code, INTERVIEW_ERROR_CODES.DAILY_CAP_REACHED);
});

test('bookPoolInterviewByToken recycles claimed slot when scheduling constraint rejects', async () => {
  let recycled = false;
  const futureExpiry = new Date(Date.now() + 3600_000);
  const res = await bookPoolInterviewByToken('pool-token-1', 'time-1', {
    findByToken: async () => ({
      _id: 'int-pool-1',
      applicationId: 'app-pool-1',
      status: INTERVIEW_STATUSES.PROPOSED,
      bookingTokenExpiresAt: futureExpiry,
    }),
    bookTime: async () => ({
      booked: true,
      time: { startAtUtc: new Date(Date.now() + 1800_000), durationMinutes: 30 },
    }),
    validateConstraints: async () => ({
      allowed: false,
      code: INTERVIEW_ERROR_CODES.SLOT_CONFLICTS_WITH_BUFFER,
    }),
    recycleTime: async () => {
      recycled = true;
    },
    bookInterviewFromPool: async () => {
      throw new Error('should not confirm interview when constraint rejects');
    },
  });

  assert.equal(res.booked, false);
  assert.equal(res.code, INTERVIEW_ERROR_CODES.SLOT_CONFLICTS_WITH_BUFFER);
  assert.equal(recycled, true);
});
