# BloomCraft Manager

Private, local-first business management application for a handmade pipe cleaner craft business.

## Development

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`; interactive documentation is at `/docs`.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

The application is available at `http://localhost:5173`.

## Cloud deployment

- `render.yaml` defines the Render FastAPI service.
- `frontend/vercel.json` configures Vercel SPA rewrites.
- Copy `.env.example` values into Render and Vercel.
- Render uses `DATABASE_URL` for Neon PostgreSQL.
- Vercel uses `VITE_API_URL` for the Render backend URL.
- `/health` is available for Render health checks.

### Migrate existing SQLite records to Neon

Run from `backend/`:

```powershell
$env:DATABASE_URL="postgresql://..."
python scripts/migrate_sqlite_to_postgres.py --dry-run
python scripts/migrate_sqlite_to_postgres.py
```

The migration refuses to overwrite a destination database that already contains products.

## Default owner login

The first API startup creates an owner account:

- Email: `bhoomika@brundu7`
- Password: `chaibhoomipadma098!`

Change this password immediately after login.

