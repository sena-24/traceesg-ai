import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session
from .config import settings
from .database import get_db
from .models import User


def hash_pw(pw, salt=None):
    salt = salt or os.urandom(16).hex()
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 200_000).hex()}"


def check_pw(pw, stored):
    salt, _ = stored.split("$")
    return hmac.compare_digest(hash_pw(pw, salt), stored)


def make_token(uid):
    return jwt.encode({"sub": str(uid), "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.token_minutes)},
                      settings.secret_key, algorithm="HS256")


def current_user(authorization: str | None = Header(None), token: str | None = Query(None), db: Session = Depends(get_db)):
    raw = token or (authorization.split(" ", 1)[1] if authorization and authorization.lower().startswith("bearer ") else None)
    if not raw:
        raise HTTPException(401, "Not authenticated")
    try:
        uid = int(jwt.decode(raw, settings.secret_key, algorithms=["HS256"])["sub"])
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    u = db.get(User, uid)
    if not u:
        raise HTTPException(401, "User not found")
    return u
