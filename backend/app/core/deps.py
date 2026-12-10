from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from .. import models as m
from ..crud.orgs import rol_en_org
from .database import get_db
from .security import decode_token
from .tenancy import get_org, set_org

security = HTTPBearer()

REVOCADA = "org_revocada"

# El frontend reconoce este código y manda al selector de organización.
ORG_REQUIRED = {"code": "org_required",
                "msg": "Elegí una organización para continuar"}


async def get_token_user(creds=Depends(security), db: Session = Depends(get_db)) -> m.User:
    """Usuario del token. Si el token trae organización, la valida contra la base en cada
    request (un rechazo o un cambio de rol tiene efecto inmediato) y acota la sesión."""
    payload = decode_token(creds.credentials)
    user = db.get(m.User, int(payload.get("sub", 0))) if payload else None
    if not user:
        raise HTTPException(401, "Could not validate credentials",
                            headers={"WWW-Authenticate": "Bearer"})
    if not user.is_active:
        raise HTTPException(403, "Usuario desactivado")
    org_id = payload.get("org")
    if org_id is not None:
        rol = rol_en_org(db, user, int(org_id))
        if rol is None:
            # Rechazado o quitado después de emitir el token: la sesión sigue, pero como
            # "sin organización" (puede ir al selector, unirse a otra o crear una).
            db.info[REVOCADA] = True
        else:
            set_org(db, int(org_id))
            user.is_admin = rol == m.ROL_ADMIN
            user.organizacion_activa = db.get(m.Organizacion, int(org_id))
    return user


async def get_current_active_user(u: m.User = Depends(get_token_user),
                                  db: Session = Depends(get_db)) -> m.User:
    """Usuario con organización activa: requisito de todos los endpoints de datos."""
    if get_org(db) is None:
        raise HTTPException(403, {"code": "org_required",
                                  "msg": "Ya no tenés acceso a esa organización"}
                            if db.info.get(REVOCADA) else ORG_REQUIRED)
    return u


async def get_current_admin_user(u: m.User = Depends(get_current_active_user)) -> m.User:
    """Admin de la organización activa (el superadmin lo es de todas)."""
    if not u.is_admin:
        raise HTTPException(403, "Not enough permissions")
    return u


async def get_superadmin(u: m.User = Depends(get_token_user)) -> m.User:
    if not u.is_superadmin:
        raise HTTPException(403, "Solo el superadmin de la plataforma")
    return u
