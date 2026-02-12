# Personal Finance FastAPI (Admin CRUD)

## Run locally (from project root)

Install dependencies:

    pip install fastapi uvicorn

Run:

    uvicorn app.api.main:app --reload --port 8010

Open:

- http://localhost:8010/docs

## Notes

- Uses `app.db.get_db_session()` as the DB session dependency.
- Assumes SQLAlchemy models exist in `app.models`:
  - Account
  - CategoryMapping
  - TransactionType
  - TransactionEntry

If your project uses different model names/fields, tell me and I’ll adjust.
