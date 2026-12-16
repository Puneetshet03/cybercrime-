# Cybercrime Forecast AI — Frontend

React + TypeScript + Vite frontend prepared for a separately developed FastAPI/ML backend.

## Run locally
1. Install Node.js 20+.
2. Open this folder in VS Code.
3. In the terminal run `npm install`.
4. Copy `.env.example` to `.env` and set `VITE_API_BASE_URL=http://127.0.0.1:8000`.
5. Run `npm run dev` and open the local URL printed by Vite.

## Build
`npm run build`

## Backend contract
The Axios client is centralized in `src/services/api.ts`. Implement these routes in FastAPI:
- `GET /api/dashboard`
- `GET /api/forecast?state=&category=&months=`
- `GET /api/categories`
- `GET /api/states`
- `POST /api/dataset/upload` (multipart field: `file`)
- `GET /api/dataset/preview`
- `POST /api/predict` (JSON: `state`, `category`, `months`, `historical_cases`)
- `GET /api/risk/{state}`
- `GET /api/intelligence`
- `GET /api/recommendations`
- `GET /api/reports/pdf`
- `GET /api/reports/csv`

See `src/types/index.ts` for the core response contracts. Align the backend JSON schema to these types or update the types to match the teammate's API.

## Data integrity notes
- Dashboard falls back to clearly labelled DEMONSTRATION DATA when the API is unreachable.
- Forecast, simulator, category, intelligence, recommendations and reports do not fabricate real responses; they show empty/error states if the API is unavailable.
- The map currently uses illustrative city markers only. Replace these with actual state GeoJSON and API-backed values before presenting it as a real risk map.
- Login/signup are UI-only placeholders. Authentication is not implemented because no auth endpoint was specified.

## Important integration notes
- Configure FastAPI CORS for the Vite origin (usually `http://localhost:5173`).
- Ensure `/api/forecast` query parameter names and `/api/predict` payload match the service.
- If your API returns wrapped payloads (for example `{data: ...}`), normalize them in `src/services/api.ts`.
