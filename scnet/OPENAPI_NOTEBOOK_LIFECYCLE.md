# SCNet Notebook OpenAPI lifecycle integration

Research date: 2026-11-28. Official docs: https://www.scnet.cn/ac/openapi/doc/2.0/index.html

## Confirmed official endpoints

- Obtain regional token (recommended AK/SK flow): `POST https://api.scnet.cn/api/user/v3/tokens`
  - Headers: `user`, `accessKey`, `timestamp` (Unix seconds), `signature`.
  - Signature: HMAC-SHA256 using SecretKey over the exact UTF-8 JSON string with ordered keys `accessKey`, `timestamp`, `user`:
    `{"accessKey":"<AK>","timestamp":"<seconds>","user":"<username>"}`
  - AccessKey/SecretKey are generated/downloaded from Personal Center -> Access Control. Never put either in frontend or chat.
- Obtain authorized region endpoints: `GET https://www.scnet.cn/ac/openapi/v2/center`, header `token: <regional token>`.
  - Read `data[].aiUrls[]`; choose only entries with `enable == true`. The Notebook API base is the selected `aiUrls[].url` plus `/openapi/v2/notebook/...` (verify exact returned URL; docs examples sometimes show `/ac/openapi/...`).
- List notebooks: `GET {aiBase}/openapi/v2/notebook/list`, header `token`, optional `notebookName`, `notebookStatus`, `size`, `page`.
- Notebook detail: `GET {aiBase}/openapi/v2/notebook/detail?notebookId=<id>`, header `token`.
- Start: `POST https://www.scnet.cn/ac/openapi/v2/notebook/actions/start`, header `token`, JSON `{ "notebookId": "..." }`.
- Stop: `POST {aiBase}/openapi/v2/notebook/actions/stop`, header `token`, JSON `{ "notebookId": "...", "saveEnv": false }`.
- Jupyter URL: use the documented Notebook Jupyter service URL endpoint after checking its region base.

## Safety / lifecycle rules

- Fixed managed instance: `2126693887242608641` (`2611282305097008`), K500SM_AI 64GB, current intended state stopped.
- Never call create/release APIs. Never start unless a real queued job exists and budget approval is present.
- Before start, query list/detail and require exact ID + stopped state. Start once; poll detail until Running. If start fails or state is ambiguous, stop dispatch and alert; do not retry blindly.
- After job completion/idle timeout, stop only this exact instance; poll until Terminated. Never stop any other instance.
- Token and AK/SK stay server-side in `/var/lib/manga-console` with 0600 permissions. Do not log request headers, signatures, or credentials. Refresh regional token as required; never expose it to browser.
- Do not implement automatic paid retries or fallback. Do not create instances.

## Important caveats

- Official docs confirm Notebook start/stop/list/detail APIs. This is not the Slurm `sbatch` API.
- API host prefix differs between documentation examples (`www.scnet.cn/ac/openapi/...` and region `aiUrls` forms). Runtime must obtain `aiUrls` from `/center` and verify list/detail against the users actual region before enabling lifecycle actions.