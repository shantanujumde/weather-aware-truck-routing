# Weather-aware truck routing

Enter an origin, a destination, a departure time and a load weight. The app compares three truck
routes, checks the forecast along each one for the time the truck will be there, and recommends the
safest.

**Live app:** https://truck-weather-routing-five.vercel.app

![Three routes from Chicago to Denver, coloured by risk, with Route A recommended](docs/screenshots/recommendation.png)

- Checks wind, rain and snow every 10, 25 or 50 miles and rates each stretch Low, Moderate, High,
  Severe or No Travel. Heavier loads have stricter wind limits.
- Says "Do not travel" when every route is unsafe.
- Shows wind, rain and snow around the routes as a heatmap, with a slider for the 48 hours after
  departure.

| Wind heatmap | Every route is unsafe | Phone |
| --- | --- | --- |
| ![Wind heatmap with the checkpoint list open](docs/screenshots/wind-heatmap.png) | ![Do not travel result for New York to Los Angeles](docs/screenshots/do-not-travel.png) | ![Results on a phone](docs/screenshots/phone.png) |

Built with React, MapLibre and Django. Routes come from TomTom and weather from Open-Meteo.

## Setup

You need Python 3.12+, [uv](https://docs.astral.sh/uv/), Node 22+, pnpm, and a free
[TomTom API key](https://developer.tomtom.com).

Start the API:

```bash
cd backend
uv sync
TOMTOM_API_KEY=your-key DJANGO_DEBUG=true uv run python manage.py runserver 8000
```

In a second terminal, start the frontend:

```bash
cd frontend
pnpm install
pnpm dev
```

Open http://localhost:5173.

Run the tests with `uv run pytest` in `backend` and `pnpm test` in `frontend`. They need no key.
