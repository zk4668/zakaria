"""تطبيق FastAPI."""
from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from typing import Annotated

from app.database import get_session


app = FastAPI(title="Hakeem API", version="1.0.0",
              description="Hakeem Healthcare System - REST API فوق PostgreSQL")


# برنامج الويندوز بيتصل من app://hakeem
app.add_middleware(CORSMiddleware, allow_origins=["app://hakeem"], allow_methods=["*"], allow_headers=["*"])


oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token")


Db = Annotated[Session, Depends(get_session)]
