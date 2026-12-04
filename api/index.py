from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session

from database import check_db_connection, get_db

app = FastAPI(title="Isopora AI")


@app.get("/")
def read_root():
    return {"message": "Isopora AI API is running"}


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db_status = check_db_connection(db)
        return {"status": "ok", "postgres": db_status}
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database connection failed: {exc}",
        ) from exc
