# Dibs frontend

React, TypeScript and Vite, with React Router, TanStack Query and Tailwind. Mobile-first: the app is a phone-sized column, centred on larger screens.

## Run it

Start the backend first (`docker compose up -d --build --wait` from the repository root), then from `frontend/`:

```powershell
npm install
npm run dev
```

Open http://localhost:5173. To try it on a phone on the same Wi-Fi, run `npm run dev -- --host` and open `http://<laptop-ip>:5173`.

The dev server forwards `/api/*` to the backend at http://localhost:8000 (set `BACKEND_URL` to change that). The browser therefore only talks to one origin, so the login cookie works without any CORS setup.

## Test it

```powershell
npm test
npm run typecheck
npm run build
```

## Layout

```
src/
  api/          fetch wrapper (client.ts) and the auth hooks
  components/   layout shell, form field, route guards
  pages/        login, register, home (a placeholder until step 13)
  routes.tsx    the route table
```
