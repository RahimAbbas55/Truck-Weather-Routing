# Weather-Aware Truck Routing

A React + Django web app that helps a truck driver choose the safest route based on
**weather, load weight and travel time**. It generates three truck route options, samples the
forecast at each checkpoint for the truck's estimated arrival time, classifies risk using
load-aware rules, recommends the best route, and shows a 0–48 hour weather-risk heatmap along
the trip corridor.

**Live demo:** https://truck-weather-routing-production-6771d7e2.up.railway.app

> Built for the Spotter AI Full Stack Developer assessment.

![Three ranked truck routes from Dallas to Atlanta with risk-coloured checkpoints](docs/screenshots/route-planning.jpg)

![Forecast slider at +38 h: High, Severe and No Travel cells south of the route, truck marker at the destination](docs/screenshots/heatmap-slider.jpg)

## Features

- **Trip input:** origin and destination with address autocomplete (contiguous US), departure
  date/time, load weight, and checkpoint spacing of 10, 25 or 50 miles.
- **Three truck routes** from HERE's truck routing, using the load's gross weight. If HERE returns
  fewer than three, extra routes are generated through detour waypoints and labelled as such.
- **Weather at the right time:** each checkpoint's forecast is read at the truck's estimated
  arrival there, not at departure.
- **Risk rules** from the brief, including the load-weight wind rules, at every checkpoint.
- **Recommendation** with a one-sentence reason naming the deciding criterion, plus warnings
  when even the best route crosses Severe or No Travel conditions.
- **Map:** all three routes (click a route, a checkpoint or a card to select it), risk-coloured
  checkpoints with tooltips (arrival time, wind, gusts, rain, snow, and why the level was set).
- **Route cards:** highways, distance, drive time, arrival, and a stacked bar of miles at each
  risk level.
- **Heatmap with a 0–48 h forecast slider:** risk on a grid along the corridor for every hour
  after departure, a play button, cell tooltips, and a truck marker showing where the truck is
  on the selected route at that hour.

## Tech stack

| Layer     | Technology |
|-----------|------------|
| Frontend  | React 19, TypeScript, Vite, Tailwind CSS 4, MapLibre GL 5 (react-map-gl), deck.gl 9 |
| Backend   | Python 3.12, Django 6, Django REST Framework, Gunicorn, WhiteNoise |
| Routing   | HERE Routing API v8 (truck mode, load-aware) |
| Geocoding | HERE Geocoding & Search (Autosuggest) |
| Weather   | Open-Meteo hourly forecast (no key required) |
| Basemap   | OpenFreeMap "Positron" vector tiles (no key required) |
| Quality   | pytest, ruff (lint + format), ESLint, Prettier, TypeScript strict build |
| Hosting   | Docker on Railway: one service serves the app and the API |

## How it works

```
POST /api/plan
  │
  ├─ 1. HERE truck routing ──────── 3 routes (gross weight applied), with per-stretch
  │                                  travel times and highway names
  ├─ 2. Checkpoints ─────────────── origin, every 10 / 25 / 50 road miles, destination;
  │                                  ETA at each from HERE's per-stretch travel times
  ├─ 3. Weather (one batched call) ─ Open-Meteo hourly forecast for every checkpoint on
  │                                  every route, read at that checkpoint's ETA
  ├─ 4. Risk ────────────────────── wind / rain / snow bands + load rules → worst condition
  ├─ 5. Route summary ───────────── miles at each risk level, distance-weighted average risk
  └─ 6. Ranking ─────────────────── recommendation + one-sentence reason + warnings
```

```
POST /api/heatmap   (called right after the plan, with its route lines)
  │
  ├─ 1. Corridor ── grid cells within 40 mi of any route; cell size grows with trip
  │                 length (0.4° → 1.0°) so there are never more than 250 cells
  ├─ 2. Weather ─── one batched forecast lookup for every cell (shares the plan's cache)
  └─ 3. Risk ────── same rules and load weight as the checkpoints, for every cell
                    and every hour 0–48 → sent as [hour][cell] arrays
```

All third-party calls happen on the server, so the HERE API key is never exposed to the browser.
The browser receives all 49 heatmap hours at once, so the forecast slider only re-colours cells
already in memory: it never waits on the network.

## Project structure

```
backend/
  config/                  Django settings and URLs
  routing/
    services/              Pure business logic (no HTTP/Django views)
      geo.py               Distance, interpolation, bearings, line simplification
      here.py              HERE client: autosuggest, geocoding, truck routes + detour fallback
      checkpoints.py       Checkpoints every N road miles with span-based ETAs
      weather.py           Batched, cached, retrying Open-Meteo client within free-tier limits
      risk.py              Risk table + load rules (single checkpoint)
      ranking.py           Route summary, ranking, recommendation reason, warnings
      planner.py           Orchestrates the full plan pipeline
      heatmap.py           Corridor grid + 0–48 h risk for the forecast slider
    serializers.py         Request validation + response shaping (matches types.ts)
    views.py               API endpoints
    tests/                 pytest suite (offline: HERE and Open-Meteo are faked)
frontend/
  src/
    types.ts               Typed API contract shared with the backend
    api.ts                 Typed API client with error and cancellation handling
    hooks/                 usePlan, useHeatmap, useDebouncedValue
    components/            TripForm, PlaceInput, RouteList, RouteCard, RiskBar,
                           MapView, ForecastSlider, RiskLegend, DeckOverlay
    map/                   deck.gl layers (routes, checkpoints, heatmap, truck) + tooltips
    lib/                   Risk colours, formatting, truck position along a route
Dockerfile                 Builds the React app, then runs it with Django under Gunicorn
railway.json               Railway build + health-check configuration
```

## Risk model

Each checkpoint is classified per condition, and its overall risk is the **worst** of the three.

| Condition | Low | Moderate | High | Severe | No Travel |
|-----------|-----|----------|------|--------|-----------|
| Wind (mph) | < 25 | 25–34 | 35–44 | 45–54 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | > 3.0 |

**Load rules** (applied to wind):
- ≥ 55 mph → No Travel for any load
- 45–54 mph and > 30,000 lb → No Travel
- 35–44 mph and > 40,000 lb → Severe

Each checkpoint stands for the road halfway to its neighbours, so the risk miles of a route
add up exactly to its length.

## Route recommendation

Routes are ranked lexicographically:

1. Fewest **No Travel** miles *(see assumptions)*
2. Fewest **Severe** miles
3. Fewest **High** miles
4. Lowest **average risk** (distance-weighted, 0 = Low … 4 = No Travel)
5. Shortest **travel time**

The API returns a one-sentence reason naming the criterion that decided the recommendation
(e.g. *"Route B has fewer Severe miles (0 mi vs 42 mi on Route A)"*), plus warnings when even
the best route crosses Severe or No Travel conditions.

## API

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `GET`  | `/api/health` | Liveness check → `{"status": "ok"}` |
| `GET`  | `/api/autosuggest?q=chica` | Place suggestions → `{"results": [{label, lat, lng}]}` |
| `POST` | `/api/plan` | Three ranked routes with checkpoints, risk and a recommendation |
| `POST` | `/api/heatmap` | Corridor risk grid for every hour 0–48 after departure |

**`POST /api/plan` request:**

```json
{
  "origin": { "label": "Denver, CO", "lat": 39.7392, "lng": -104.9903 },
  "destination": { "label": "Chicago, IL", "lat": 41.8781, "lng": -87.6298 },
  "departure": "2026-12-05T08:00:00-07:00",
  "weight_lb": 42000,
  "interval_mi": 25
}
```

**Response (abridged):**

```json
{
  "recommended_route_id": "A",
  "recommendation_reason": "Weather risk is equal; Route A has shorter travel time (14 h 39 min vs 17 h 00 min on Route B).",
  "warnings": [],
  "routes": [
    {
      "id": "A", "rank": 1, "via": ["I-80", "I-76"],
      "distance_mi": 1006.2, "duration_s": 52740,
      "risk_miles": { "LOW": 1006.2, "MODERATE": 0, "HIGH": 0, "SEVERE": 0, "NO_TRAVEL": 0 },
      "max_risk": "LOW", "average_risk": 0.0, "is_generated": false,
      "geometry": [[-104.99, 39.74], "..."],
      "checkpoints": [
        {
          "index": 1, "mile": 25.0, "position": [-104.7426, 39.98057],
          "eta": "2026-12-05T15:47:00+00:00",
          "weather": { "wind_mph": 3.2, "gust_mph": 3.5, "rain_in_hr": 0.0, "snow_in_hr": 0.0 },
          "risk": "LOW", "drivers": [], "load_adjusted": false
        }
      ]
    }
  ]
}
```

**`POST /api/heatmap` request** (`routes` are the plan response's `geometry` lines):

```json
{
  "departure": "2026-12-05T08:00:00-07:00",
  "weight_lb": 42000,
  "routes": [[[-104.99, 39.74], [-104.74, 39.98], "..."], "..."]
}
```

**Response (abridged):**

```json
{
  "start_hour": "2026-12-05T15:00:00+00:00",
  "hours": 49,
  "cell_degrees": 0.5,
  "cells": [[-105.0, 39.5], [-104.5, 39.5], "..."],
  "risk":       [[0, 0, 1, "..."], "... one row per hour"],
  "wind_mph":   [[8.2, 9.1, 26.4, "..."], "..."],
  "rain_in_hr": [[0.0, 0.0, 0.02, "..."], "..."],
  "snow_in_hr": [[0.0, 0.0, 0.0, "..."], "..."]
}
```

`risk` values are 0 = Low … 4 = No Travel. Every heatmap array is indexed `[hour][cell]`.

Coordinates are `[lng, lat]` (GeoJSON order). Errors return `{"detail": "..."}` with **400**
for invalid input and **502** when HERE or Open-Meteo fails. Full types: `frontend/src/types.ts`.

## Performance

### Map and heatmap (frontend)

- **The slider never touches the network.** All 49 hours arrive with the heatmap; moving the
  slider re-colours ~250 cells already on the GPU (only the colour buffer is updated, with a
  250 ms fade). Sweeping all 49 hours measured **~57 fps** (17.5 ms/frame, p95 26 ms) even on
  the development build.
- **Layers rebuild only when their inputs change.** Routes and checkpoints depend on the plan
  and selected route; the slider only touches the heatmap colours and the truck marker.
- **One WebGL context.** deck.gl renders *interleaved* inside MapLibre, so the heatmap and route
  lines sit under the basemap's place labels (names stay readable) without a second canvas.
- **Fast basemap tiles.** OpenFreeMap tiles load in ~55–100 ms here; the first basemap tried
  (CARTO vector tiles) took 5–8 s per tile, which made panning to new areas feel slow.
- **Small first load.** The map libraries (MapLibre + deck.gl) are lazy-loaded in their own
  chunk: the form is usable after ~74 KB of gzipped JS while the map downloads in parallel.
- **Small payloads.** Route lines are simplified with Ramer–Douglas–Peucker
  (~7,700 → ~280 points for Denver → Chicago) with no visible difference, and API responses are
  gzipped (plan 51 KB → 12 KB, heatmap 176 KB → 22 KB).

### Weather and routing (backend)

- **One batched weather lookup per request.** Points are snapped to a forecast grid and
  deduplicated, then fetched 50 locations per request, up to 6 requests in parallel.
- **Stays within Open-Meteo's free tier.** The free tier counts every location as one call
  (600/minute, 10,000/day), so each lookup is capped at 300 locations by coarsening the grid
  on very long trips (0.1° → 0.2° → 0.25° → 0.5°). A plan plus its heatmap never exceeds the
  per-minute limit. Measured on real routes:

  | Trip | Plan (25 mi checkpoints) | Plan (10 mi) | Heatmap cells |
  |------|-------------------------|--------------|---------------|
  | Seattle → Missoula | 55 locations | 126 | 117 (0.4°) |
  | Denver → Chicago | 125 | 273 | 245 (0.5°) |
  | Los Angeles → New York | 285 | 253 | 195 (0.8°) |

- **Resilient to slow responses.** Open-Meteo normally answers in 0.4–1.6 s but occasionally
  stalls; requests time out after 10 s and are retried once (timeouts and 5xx only, never rate
  limits).
- **Caching.** Forecasts (30 min), HERE routes (15 min, keyed by trip, departure hour and load)
  and autosuggest results (24 h). Re-planning the same trip with a different checkpoint interval
  skips HERE entirely (~4 s → ~1.4 s).
- **Honest loading states.** HERE's first request for a new trip occasionally takes 20–30 s on
  its side; after 6 s the UI says so instead of leaving the user guessing.

## Assumptions

- **Band boundaries:** the brief's bands share endpoints (e.g. rain 0.25 appears in both
  Moderate and High). Lower bounds are inclusive (0.25 in/hr → High), except the rain/snow
  No Travel bands, which the brief defines as strictly greater than (> 1.00, > 3.0).
- **No Travel ranks first:** the brief lists Severe miles as the top priority but doesn't
  mention No Travel. A route the truck must not drive is never preferred, so No Travel miles
  are compared before Severe miles.
- **Load thresholds are strict:** exactly 30,000 lb or 40,000 lb does not trigger the load rule
  ("> 30,000 lb" in the brief).
- **Comparison precision:** miles are compared to 0.1 mi and average risk to 0.01, so float noise
  never outweighs a real travel-time difference.
- **Wind is sustained 10 m wind speed.** Gusts are returned and shown for context but don't
  drive the risk level, since the brief's thresholds don't specify gusts.
- **Rain = rain + showers.** Open-Meteo separates large-scale rain from convective showers;
  both are rain on the road, so they are summed.
- **Precipitation at an ETA:** Open-Meteo reports precipitation as the total for the hour
  *ending* at each timestamp, so a 14:30 ETA uses the 15:00 value (14:00–15:00) as the in/hr
  rate. Wind is interpolated between the surrounding hours.
- **ETAs are continuous driving time** from HERE (traffic-aware, truck speeds); mandated
  Hours-of-Service rest breaks are not added.
- **Three routes:** if HERE returns fewer than three alternatives, extra routes are generated
  through detour waypoints on either side of the trip and flagged `is_generated`; near-duplicates
  are discarded, so a trip with only one sensible road may show fewer than three.
- **Coverage:** contiguous United States; departures from now up to 7 days ahead. Forecasts are
  fetched for 96 hours from departure; anything beyond uses the last hour, with a warning.
- **Forecast location precision:** checkpoints use a 0.1° (~7 mi) forecast grid, coarsened
  on very long trips to stay within the free tier. Every checkpoint is still read at its own
  ETA, so timing stays precise even when neighbouring checkpoints share a location.
- **Heatmap hour 0 is the departure hour** (floored to the hour), so the slider shows
  conditions from departure to 48 hours later: the window the truck is actually on the road.
- **Heatmap corridor:** cells within 40 miles of any route. Each cell shows the forecast at
  its centre; the same risk rules and load weight as the checkpoints apply.
- **Truck marker:** the truck's position at a slider hour is interpolated between checkpoint
  ETAs on the selected route.

## Running locally

Requirements: Python 3.12+, Node 20.19+ (or 22.12+), and a free HERE API key
([platform.here.com](https://platform.here.com)). Open-Meteo and OpenFreeMap need no key.

### Backend (terminal 1)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then set HERE_API_KEY (DEBUG=True for local development)
python manage.py runserver
```

### Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards `/api/*` to Django on port 8000, so the app calls
the same paths in development and production.

### Tests and code quality

```bash
cd backend
pytest                              # 121 tests, fully offline (HERE and Open-Meteo faked)
ruff check . && ruff format --check .

cd ../frontend
npm run lint && npm run format:check && npm run build   # ESLint, Prettier, TypeScript build
```

## Deployment

The app ships as **one Docker image** (`Dockerfile`):

1. **Stage 1 (Node 22):** `npm ci && npm run build` produces the React app.
2. **Stage 2 (Python 3.12):** installs the backend, copies the built app, pre-compresses it and
   runs `collectstatic`. Gunicorn serves Django; WhiteNoise serves the React app at `/` and its
   hashed assets with a one-year immutable cache. App and API share one origin, so there is no
   CORS configuration.

Gunicorn runs **one worker with 8 threads**: requests mostly wait on HERE and Open-Meteo, and a
single process keeps one in-memory cache, so the heatmap reuses the forecasts the plan just
fetched.

### Railway

`railway.json` tells Railway to build the Dockerfile and health-check `/api/health`. Set these
variables on the service:

| Variable | Value |
|----------|-------|
| `HERE_API_KEY` | HERE REST API key |
| `DJANGO_SECRET_KEY` | a long random string (`python3 -c "import secrets; print(secrets.token_urlsafe(50))"`) |
| `DEBUG` | `False` |
| `PORT` | `8000` (the port the generated domain targets) |
| `ALLOWED_HOSTS` | optional extra host names, comma-separated |

Railway's generated domain (`RAILWAY_PUBLIC_DOMAIN`) and its health checker are trusted
automatically. With `DEBUG=False`, Django refuses to start without a real `DJANGO_SECRET_KEY`.

## Known limitations

- **Free-tier quotas:** Open-Meteo allows 10,000 forecast locations per day per IP; one long
  plan plus its heatmap uses up to ~550. Heavy use in one day could hit the limit (the UI shows
  a clear error).
- **In-memory cache:** caches reset on redeploy and aren't shared across instances. A second
  instance would need Redis.
- **HERE cold starts:** the first request for a new trip is occasionally slow on HERE's side;
  repeats within 15 minutes are served from the cache.
