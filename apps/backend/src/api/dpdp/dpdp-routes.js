// FILE: src/api/dpdp/dpdp-routes.js
// DPDP endpoints mounted at /api/dpdp. Only the public notice version lives here:
// candidates exercise their rights through the token-based flow under
// /api/public/dpdp, and employers through the admin DPDP console.

import { Router } from 'express';
import {
  DPDP_NOTICE_VERSION, DPDP_POLICY_URL, DPDP_GRIEVANCE_OFFICER_EMAIL, DPDP_CROSS_BORDER_ENABLED,
} from '../../env.js';

const router = Router();

// GET /notice-version — PUBLIC.
router.get('/notice-version', (_req, res) => {
  res.json({
    version: DPDP_NOTICE_VERSION,
    policyUrl: DPDP_POLICY_URL,
    grievanceEmail: DPDP_GRIEVANCE_OFFICER_EMAIL,
    crossBorderEnabled: DPDP_CROSS_BORDER_ENABLED,
  });
});

export default router;
