# Weather-Aware Truck Routing

A React + Django web app that helps a truck driver choose the safest route based on
**weather, load weight and travel time**. It generates three route options, samples the
forecast at each checkpoint for the truck's estimated arrival time, classifies risk using
load-aware rules, and recommends the best route.

> Built for the Spotter AI Full Stack Developer assessment.

## Tech stack

| Layer    | Technology |
|----------|------------|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, MapLibre GL, deck.gl |
| Backend  | Python 3.12, Django 5, Django REST Framework |
| Routing  | HERE Routing API v8 (truck mode, load-aware) |
| Geocoding| HERE Geocoding & Search (Autosuggest) |
| Weather  | Open-Meteo hourly forecast (no key required) |
| Basemap  | CARTO GL styles |
| Testing  | pytest, pytest-django |

## Project structure

```
backend/
  config/                 Django settings and URLs
  routing/
    services/
      risk.py             Risk table + load rules (single checkpoint)
      ranking.py          Route summary, ranking and recommendation reason
    tests/                pytest suite
frontend/
  src/types.ts            Typed API contract shared with the backend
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

## Running locally

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your HERE_API_KEY
python manage.py runserver
```

### Tests

```bash
cd backend && pytest -v
```

## Progress

- [x] Risk classification and load rules (with tests)
- [x] Route ranking and recommendation reason (with tests)
- [ ] Routing, checkpoints and weather sampling
- [ ] Corridor heatmap (0–48 h)
- [ ] Frontend map, route cards and heatmap slider
- [ ] Deployment