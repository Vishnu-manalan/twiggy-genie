from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends

from backend.auth.routes import Strict, current, hasher
from backend.commerce import service
from backend.database.core import db
from backend.database.models import Approval, Confirmation

router = APIRouter()


class Consent(Strict):
    challenge: str
    password: str


@router.post("/api/approve")
def approve(body: Consent, u=Depends(current), s=Depends(db, scope="function")):
    a = s.get(Approval, body.challenge, with_for_update=True)
    service.check(a and not a.approved, "Unknown or used challenge")
    c = s.get(Confirmation, a.confirmation_id)
    service.check(
        c.user_id == u.id
        and not c.used
        and service.now() < c.expires
        and c.preview == service.contents(s, u),
        "Invalid challenge",
    )
    try:
        hasher.verify(u.password, body.password)
    except VerificationError:
        service.check(False, "Reauthentication failed", 403)
    a.approved = True
    return {"approved": True}
