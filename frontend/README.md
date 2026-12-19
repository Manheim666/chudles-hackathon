# Frontend

Next.js app for staff (inbox, review queue, upload, document view, admin) and students (`/send` request form, `/lms` LMS prototype with the chat widget). All user-facing text is Azerbaijani.

Read `AGENTS.md` first: this Next.js version differs from older ones.

```bash
npm ci
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev    # or start everything with ../dev.sh
```

| Command | What it does |
|---|---|
| `npm run lint` | ESLint |
| `npm test` | Unit checks in `src/lib/*.check.ts` |
| `npm run build` | Production build |
| `npx playwright test` | End-to-end tests in `e2e/`; starts its own API (8001) and web app (3100). Set `E2E_API_PORT`, `E2E_WEB_PORT` or `E2E_PYTHON` if needed |

The API address comes from `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`). Staff pages need a login; the student pages do not.
