# core

Everything the later mobile app can reuse as it is: the API client and types, shot and measurement names, and the maths behind the skeleton and the comparisons.

Nothing here may import React, `react-dom`, CSS or anything outside this folder. `npm run lint` checks it.

`api-schema.d.ts` is generated from the backend. After changing `backend/app/schemas.py` or a route, run `scripts/types.ps1`.
