# Weather-Aware Truck Routing

A React + Django web app that helps a truck driver choose the safest route based on
**weather, load weight and travel time**. It generates three truck route options, samples the
forecast at each checkpoint for the truck's estimated arrival time, classifies risk using
load-aware rules, and recommends the best route.

> Built for the Spotter AI Full Stack Developer assessment.

## Tech stack

| Layer     | Technology |
|-----------|------------|
| Frontend  | React 18, TypeScript, Vite, Tailwind CSS, MapLibre GL, deck.gl |
| Backend   | Python 3.12, Django 6, Django REST Framework |
| Routing   | HERE Routing API v8 (truck mode, load-aware) |
| Geocoding | HERE Geocoding & Search (Autosuggest) |
| Weather   | Open-Meteo hourly forecast (no key required) |
| Basemap   | CARTO GL styles |
| Quality   | pytest, pytest-django, ruff (lint + format) |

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

All third-party calls happen on the server, so the HERE API key is never exposed to the browser.

## Project structure

```
backend/
  config/                  Django settings and URLs
  routing/
    services/              Pure business logic (no HTTP/Django views)
      geo.py               Distance, interpolation, bearings, line simplification
      here.py              HERE client: autosuggest, geocoding, truck routes + detour fallback
      checkpoints.py       Checkpoints every N road miles with span-based ETAs
      weather.py           Batched, cached Open-Meteo client; reading at an exact time
      risk.py              Risk table + load rules (single checkpoint)
      ranking.py           Route summary, ranking, recommendation reason, warnings
      planner.py           Orchestrates the full pipeline
    serializers.py         Request validation + response shaping (matches types.ts)
    views.py               API endpoints
    tests/                 pytest suite (offline: HERE and Open-Meteo are faked)
frontend/
  src/types.ts             Typed API contract shared with the backend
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

Coordinates are `[lng, lat]` (GeoJSON order). Errors return `{"detail": "..."}` with **400**
for invalid input and **502** when HERE or Open-Meteo fails. Full types: `frontend/src/types.ts`.

## Performance

- **One batched weather call per plan.** All checkpoints on all routes are snapped to a
  0.1° grid (~7 mi, close to forecast model resolution) and deduplicated, then fetched up to
  100 locations per request, in parallel. 341 checkpoints → 310 locations → ~1.5 s.
- **Caching.** Forecasts (30 min), HERE routes (15 min, keyed by trip, departure hour and load)
  and autosuggest results (24 h). Re-planning the same trip with a different checkpoint
  interval skips HERE entirely (~4 s → ~1.4 s).
- **Small map payloads.** Route lines are simplified with Ramer–Douglas–Peucker
  (~7,700 → ~280 points for Denver → Chicago) with no visible difference.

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

## Running locally

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your HERE_API_KEY
python manage.py runserver
```

### Tests and code quality

```bash
cd backend
pytest                              # 99 tests, fully offline
ruff check . && ruff format --check .
```

## Progress

- [x] Risk classification and load rules
- [x] Route ranking and recommendation reason
- [x] Routing, checkpoints and weather sampling
- [x] Plan and autosuggest API
- [ ] Corridor heatmap (0–48 h)
- [ ] Frontend map, route cards and heatmap slider
- [ ] Deployment