# CorridorSignal (web)

Lake Houston / Deerbrook **public-signal** weekly brief + read-only API.

Deployed on **Vercel**. Unmanned-friendly: seed brief always works; Upstash Redis and Lemon Squeezy are optional env upgrades.

## Local

```bash
cd web
cp .env.example .env.local   # optional
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Scripts

| Command | Purpose |
|---------|---------|
| `npm run dev` | Local App Router server |
| `npm run build` | Production build |
| `npm run lint` | ESLint |
| `npm run check:copy` | Banned-phrase scan |

## Environment

See [`.env.example`](./.env.example).

| Variable | Required? | Role |
|----------|-----------|------|
| `UPSTASH_REDIS_REST_URL` / `TOKEN` | No | Persist latest brief + waitlist |
| `CRON_SECRET` | Prod yes | Authorize `/api/cron/ingest` |
| `LEMONSQUEEZY_CHECKOUT_URL` | No | Enables live Subscribe CTA |
| `RESEND_API_KEY` / `WAITLIST_NOTIFY_TO` | No | Email notify on waitlist |

Without Redis, the seed brief in `content/briefs/seed-latest.json` is served and waitlist emails are logged.

## Routes

- `/` — landing
- `/brief` — public sample brief
- `/pricing` — $39/mo
- `/api/v1/brief/latest` — JSON API
- `/api/cron/ingest` — weekly public-source refresh (Monday 14:00 UTC via `vercel.json`)
- `/legal/*`, `/faq`

## Compliance boundary

- Information tool only — **not investment advice**
- No sensors / device panels
- No “official partner of Brookfield/GGP” claims
- OSM material credited ODbL when used

## Production

- **Production:** https://corridorsignal.vercel.app
- Project: `wangqiyuans-projects-191f0cf3/corridorsignal`
- Cron: Mondays 14:00 UTC → `/api/cron/ingest` (`CRON_SECRET` set on Production)

Optional next env (Vercel dashboard): `UPSTASH_REDIS_REST_*`, `LEMONSQUEEZY_CHECKOUT_URL`, `RESEND_*`.
