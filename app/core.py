"""تطبيق FastAPI."""
from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from typing import Annotated

from app.database import get_session


app = FastAPI(title="Hakeem API", version="1.0.0",
              description="Hakeem Healthcare System - REST API فوق PostgreSQL")


oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token")


Db = Annotated[Session, Depends(get_session)]
