import './../_helpers/test-db.js';
import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import express from 'express';
import request from 'supertest';

import { closeTestDb } from '../_helpers/test-db.js';
import { errorHandler } from '../../src/middleware/error-handler-middleware.js';
import dpdpRouter from '../../src/api/dpdp/dpdp-routes.js';

function buildApp() {
  const app = express();
  app.use('/api/dpdp', dpdpRouter);
  app.use(errorHandler);
  return app;
}

after(async () => { await closeTestDb(); });

test('GET /notice-version is public → 200 with version + grievance email', async () => {
  const res = await request(buildApp()).get('/api/dpdp/notice-version');
  assert.equal(res.status, 200);
  assert.equal(res.body.version, 'v1.0-2026-07');
  assert.ok(res.body.grievanceEmail);
});

test('the seeker-account consent endpoints are gone', async () => {
  const res = await request(buildApp()).get('/api/dpdp/consents');
  assert.equal(res.status, 404);
});
