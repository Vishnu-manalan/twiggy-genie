import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.database.core import db
from backend.database.models import Address, Cart, Constraints, Profile, User

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_hex(32))
secret = os.environ["JWT_SECRET"]
if len(secret) < 32:
    raise RuntimeError("JWT_SECRET too short")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Body(Strict):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    city: Literal["Delhi", "Mumbai", "Pune", "Bengaluru", "Hyderabad", "Chennai"]
    allergens: list[str] = Field(default_factory=list, max_length=20)
    budget: int | None = Field(None, gt=0, le=1000000, strict=True)

    @field_validator("allergens")
    @classmethod
    def normalize(cls, v):
        aliases = {
            "peanuts": "peanut",
            "groundnut": "peanut",
            "groundnuts": "peanut",
            "milk": "dairy",
            "eggs": "egg",
            "tree_nuts": "tree_nut",
            "wheat": "gluten",
            "soya": "soy",
            "prawns": "shellfish",
            "prawn": "shellfish",
        }
        out = set()
        for a in v:
            a = a.lower().replace(" ", "_").replace("-", "_")
            a = aliases.get(a, a)
            if a not in ("tree_nut", "peanut", "dairy", "egg", "gluten", "soy", "shellfish"):
                raise ValueError("Unsupported allergen")
            out.add(a)
        return sorted(out)


class Details(Body):
    address: str = Field(min_length=1, max_length=300)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def coords(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both coordinates")
        return self


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=10, max_length=128)


class Signup(Login):
    profile: Details


def issue(u):
    now = datetime.now(UTC)
    return {
        "token": jwt.encode(
            {
                "sub": u.id,
                "v": u.version,
                "iat": now,
                "exp": now + timedelta(hours=12),
                "jti": secrets.token_hex(16),
            },
            secret,
            algorithm="HS256",
        )
    }


def authenticate(s, token):
    try:
        claims = jwt.decode(
            token, secret, algorithms=["HS256"], options={"require": ["exp", "sub", "v"]}
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid token")
    u = s.get(User, claims["sub"], with_for_update=True)
    if not u or u.version != claims["v"]:
        raise HTTPException(401, "Session expired")
    return u


bearer = HTTPBearer()


def current(auth=Depends(bearer), s=Depends(db, scope="function")):
    return authenticate(s, auth.credentials)


def save(s, u, p):
    profile = s.get(Profile, u.id)
    if not profile:
        profile = Profile(user_id=u.id)
        s.add(profile)
    else:
        profile.revision += 1
    for k in Body.model_fields:
        setattr(profile, k, getattr(p, k))
    s.merge(Address(user_id=u.id, address=p.address, lat=p.lat, lng=p.lng))
    s.flush()


def create(s, email, password, p):
    u = User(email=email.lower(), password=hasher.hash(password))
    s.add(u)
    try:
        s.flush()
    except IntegrityError:
        raise HTTPException(409, "Account unavailable")
    s.add(Cart(id=u.id))
    s.flush()
    s.add(Constraints(cart_id=u.id, rules={}))
    save(s, u, p)
    return issue(u)


@router.post("/signup", status_code=201)
def signup(body: Signup, s=Depends(db, scope="function")):
    return create(s, body.email, body.password, body.profile)


@router.post("/login")
def login(body: Login, s=Depends(db, scope="function")):
    u = s.scalar(select(User).where(User.email == body.email.lower()))
    try:
        hasher.verify(u.password if u else dummy, body.password)
    except VerificationError:
        raise HTTPException(401, "Invalid login")
    if not u:
        raise HTTPException(401, "Invalid login")
    return issue(u)


@router.post("/logout")
def logout(u=Depends(current)):
    u.version += 1
    return {"revoked": True}


@router.get("/profile")
def profile(u=Depends(current), s=Depends(db, scope="function")):
    p = s.get(Profile, u.id)
    a = s.get(Address, u.id)
    return {
        **{k: getattr(p, k) for k in Body.model_fields},
        "address": a.address,
        "lat": a.lat,
        "lng": a.lng,
    }


@router.put("/profile")
def update(body: Details, u=Depends(current), s=Depends(db, scope="function")):
    save(s, u, body)
    return body
