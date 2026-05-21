# Scraper Frontend + Backend

## Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Backend runs at:

```text
http://localhost:8000
```

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at:

```text
http://localhost:5173
```

## Features

- URL scraping endpoint
- DuckDuckGo search endpoint
- Background job status polling
- React frontend dashboard
- Clean responsive UI
