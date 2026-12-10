from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..core.config import settings
from ..core.database import get_db
from ..core.deps import get_current_admin_user, get_superadmin, get_token_user
from ..core.rate_limit import LOGIN_LIMIT, REGISTRO_LIMIT, limiter
from ..core.security import (create_access_token, create_refresh_token,
                             decode_token, get_password_hash, verify_password)
from ..core.tenancy import get_org
from ..crud.orgs import (crear_org, membresia, nuevo_codigo, org_por_codigo,
                         orgs_disponibles, rol_en_org)
from ..schemas import (MiembroResponse, OrgActiva, OrgAdminResponse, OrgCreate,
                       OrgDetalle, OrgOpcion, OrgUpdate, RegistroCodigo,
                       RegistroOrganizacion, SeleccionarOrg, TokenPair, UnirseOrg,
                       UserCreate, UserResponse, UserUpdate)

router = APIRouter()


def issue_tokens(user: m.User, org_id: int | None) -> TokenPair:
    data = {"sub": str(user.id)}
    if org_id is not None:
        data["org"] = org_id
    return TokenPair(access_token=create_access_token(data),
                     refresh_token=create_refresh_token(data),
                     organizacion_id=org_id)


def _auto_org(db: Session, user: m.User) -> int | None:
    """Si hay una sola organización disponible se entra directo; si hay varias, se elige."""
    opciones = orgs_disponibles(db, user)
    return opciones[0][0].id if len(opciones) == 1 else None


def _username_libre(db: Session, username: str) -> None:
    if db.execute(select(m.User.id).where(m.User.username == username)).first():
        raise HTTPException(422, "Ya existe un usuario con ese nombre")


@router.post("/login", response_model=TokenPair)
@limiter.limit(LOGIN_LIMIT)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(),
          db: Session = Depends(get_db)):
    user = db.execute(select(m.User).where(
        m.User.username == form.username)).scalar_one_or_none()
    if not user or not verify_password(form.password, user.hashed_password):
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    if not user.is_active:
        raise HTTPException(403, "Usuario desactivado")
    return issue_tokens(user, _auto_org(db, user))


@router.post("/refresh", response_model=TokenPair)
def refresh(refresh_token: str, db: Session = Depends(get_db)):
    payload = decode_token(refresh_token, expected_type="refresh")
    user = db.get(m.User, int(payload.get("sub", 0))) if payload else None
    if not user or not user.is_active:
        raise HTTPException(401, "Refresh token inválido")
    org_id = payload.get("org")
    # Si perdió el acceso a la organización, el token nuevo sale sin ella (al selector).
    if org_id is not None and rol_en_org(db, user, int(org_id)) is None:
        org_id = None
    return issue_tokens(user, org_id)


@router.get("/me", response_model=UserResponse)
def me(u: m.User = Depends(get_token_user)):
    org = u.organizacion_activa
    return UserResponse(
        id=u.id, username=u.username, display_name=u.display_name,
        is_admin=u.is_admin, is_active=u.is_active, is_superadmin=u.is_superadmin,
        organizacion=OrgActiva(id=org.id, nombre=org.nombre,
                               rol=m.ROL_ADMIN if u.is_admin else m.ROL_MIEMBRO)
        if org else None)


# ---------- Organizaciones del usuario ----------
@router.get("/organizaciones", response_model=list[OrgOpcion])
def mis_organizaciones(db: Session = Depends(get_db), u: m.User = Depends(get_token_user)):
    return [OrgOpcion(id=o.id, nombre=o.nombre, rol=rol, es_miembro=es)
            for o, rol, es in orgs_disponibles(db, u)]


@router.post("/seleccionar", response_model=TokenPair)
def seleccionar(data: SeleccionarOrg, db: Session = Depends(get_db),
                u: m.User = Depends(get_token_user)):
    if rol_en_org(db, u, data.organizacion_id) is None:
        raise HTTPException(403, "No tenés acceso a esa organización")
    return issue_tokens(u, data.organizacion_id)


@router.post("/unirse", response_model=TokenPair)
@limiter.limit(REGISTRO_LIMIT)
def unirse(request: Request, data: UnirseOrg, db: Session = Depends(get_db),
           u: m.User = Depends(get_token_user)):
    """Un usuario existente se suma a otra organización con su código."""
    org = org_por_codigo(db, data.codigo)
    if not org or not org.invitacion_activa:
        raise HTTPException(404, "Código de invitación inválido o desactivado")
    ms = membresia(db, u.id, org.id)
    if ms and ms.estado == m.ESTADO_RECHAZADO:
        raise HTTPException(403, "Un administrador rechazó tu acceso a esta organización")
    if not ms:
        db.add(m.Membresia(user_id=u.id, organizacion_id=org.id,
                           rol=m.ROL_MIEMBRO, estado=m.ESTADO_ACTIVO))
        db.commit()
    return issue_tokens(u, org.id)


@router.post("/crear-organizacion", response_model=TokenPair, status_code=201)
def crear_organizacion(data: OrgCreate, db: Session = Depends(get_db),
                       u: m.User = Depends(get_token_user)):
    """Un usuario existente crea otra organización y queda como su admin."""
    if not (settings.organizaciones.registro_abierto or u.is_superadmin):
        raise HTTPException(403, "Solo el superadmin puede crear organizaciones")
    org = crear_org(db, data.nombre, admin=u)
    db.commit()
    return issue_tokens(u, org.id)


# ---------- Registro público ----------
@router.get("/registro-config")
def registro_config():
    return {"registro_abierto": settings.organizaciones.registro_abierto}


@router.post("/registro", response_model=TokenPair, status_code=201)
@limiter.limit(REGISTRO_LIMIT)
def registro(request: Request, data: RegistroCodigo, db: Session = Depends(get_db)):
    """Usuario nuevo con código de invitación: entra directo como miembro."""
    org = org_por_codigo(db, data.codigo)
    if not org or not org.invitacion_activa:
        raise HTTPException(404, "Código de invitación inválido o desactivado")
    username = data.username.strip()
    _username_libre(db, username)
    u = m.User(username=username, display_name=data.display_name.strip() or username,
               hashed_password=get_password_hash(data.password), is_active=True)
    db.add(u)
    db.flush()
    db.add(m.Membresia(user_id=u.id, organizacion_id=org.id,
                       rol=m.ROL_MIEMBRO, estado=m.ESTADO_ACTIVO))
    db.commit()
    return issue_tokens(u, org.id)


@router.post("/registro-organizacion", response_model=TokenPair, status_code=201)
@limiter.limit(REGISTRO_LIMIT)
def registro_organizacion(request: Request, data: RegistroOrganizacion,
                          db: Session = Depends(get_db)):
    """Usuario nuevo que crea su propia organización (si el registro está abierto)."""
    if not settings.organizaciones.registro_abierto:
        raise HTTPException(403, "El alta de organizaciones está cerrada en este servidor")
    username = data.username.strip()
    _username_libre(db, username)
    u = m.User(username=username, display_name=data.display_name.strip() or username,
               hashed_password=get_password_hash(data.password), is_active=True)
    db.add(u)
    db.flush()
    org = crear_org(db, data.organizacion, admin=u)
    db.commit()
    return issue_tokens(u, org.id)


# ---------- Organización activa ----------
org_router = APIRouter()


def _detalle(org: m.Organizacion, u: m.User) -> OrgDetalle:
    return OrgDetalle(id=org.id, nombre=org.nombre,
                      rol=m.ROL_ADMIN if u.is_admin else m.ROL_MIEMBRO,
                      invitacion_activa=org.invitacion_activa,
                      codigo_invitacion=org.codigo_invitacion if u.is_admin else None)


def _org_activa(db: Session, u: m.User) -> m.Organizacion:
    org = db.get(m.Organizacion, get_org(db)) if get_org(db) is not None else None
    if not org:
        raise HTTPException(403, {"code": "org_required",
                                  "msg": "Elegí una organización para continuar"})
    return org


@org_router.get("", response_model=OrgDetalle)
def org_actual(db: Session = Depends(get_db), u: m.User = Depends(get_token_user)):
    return _detalle(_org_activa(db, u), u)


@org_router.put("", response_model=OrgDetalle)
def org_update(data: OrgUpdate, db: Session = Depends(get_db),
               u: m.User = Depends(get_current_admin_user)):
    org = _org_activa(db, u)
    if data.nombre is not None:
        org.nombre = data.nombre.strip()
    if data.invitacion_activa is not None:
        org.invitacion_activa = data.invitacion_activa
    db.commit()
    return _detalle(org, u)


@org_router.post("/regenerar-codigo", response_model=OrgDetalle)
def org_regenerar(db: Session = Depends(get_db),
                  u: m.User = Depends(get_current_admin_user)):
    """El código anterior deja de servir; quienes ya entraron siguen siendo miembros."""
    org = _org_activa(db, u)
    org.codigo_invitacion = nuevo_codigo(db)
    db.commit()
    return _detalle(org, u)


# ---------- Superadmin: todas las organizaciones ----------
admin_router = APIRouter()


@admin_router.get("/organizaciones", response_model=list[OrgAdminResponse])
def admin_orgs(db: Session = Depends(get_db), _: m.User = Depends(get_superadmin)):
    miembros = dict(db.execute(
        select(m.Membresia.organizacion_id, func.count())
        .where(m.Membresia.estado == m.ESTADO_ACTIVO)
        .group_by(m.Membresia.organizacion_id)).all())
    proyectos = dict(db.execute(
        select(m.Proyecto.organizacion_id, func.count()).group_by(m.Proyecto.organizacion_id)
        .execution_options(all_orgs=True)).all())
    return [OrgAdminResponse(id=o.id, nombre=o.nombre, invitacion_activa=o.invitacion_activa,
                             miembros=miembros.get(o.id, 0), proyectos=proyectos.get(o.id, 0),
                             created_at=o.created_at)
            for o in db.execute(select(m.Organizacion).order_by(m.Organizacion.nombre)).scalars()]


@admin_router.post("/organizaciones", response_model=OrgAdminResponse, status_code=201)
def admin_crear_org(data: OrgCreate, db: Session = Depends(get_db),
                    _: m.User = Depends(get_superadmin)):
    """Crea una organización vacía; el superadmin entra y comparte el código."""
    org = crear_org(db, data.nombre)
    db.commit()
    return OrgAdminResponse(id=org.id, nombre=org.nombre, invitacion_activa=True,
                            miembros=0, proyectos=0, created_at=org.created_at)


# ---------- Usuarios de la organización activa ----------
users_router = APIRouter()


def _miembro(db: Session, u: m.User, ms: m.Membresia) -> MiembroResponse:
    otras = db.execute(select(func.count()).select_from(m.Membresia).where(
        m.Membresia.user_id == u.id,
        m.Membresia.organizacion_id != ms.organizacion_id)).scalar_one()
    return MiembroResponse(id=u.id, username=u.username, display_name=u.display_name,
                           is_admin=ms.rol == m.ROL_ADMIN, is_active=u.is_active,
                           is_superadmin=u.is_superadmin, rol=ms.rol, estado=ms.estado,
                           otras_organizaciones=otras)


def _membresia_o_404(db: Session, uid: int) -> tuple[m.User, m.Membresia]:
    u = db.get(m.User, uid)
    ms = membresia(db, uid, get_org(db)) if u else None
    if not u or not ms:
        raise HTTPException(404, "Usuario no encontrado en esta organización")
    return u, ms


def _admins_activos(db: Session, org_id: int) -> int:
    return db.execute(select(func.count()).select_from(m.Membresia).where(
        m.Membresia.organizacion_id == org_id, m.Membresia.rol == m.ROL_ADMIN,
        m.Membresia.estado == m.ESTADO_ACTIVO)).scalar_one()


@users_router.get("", response_model=list[MiembroResponse])
def list_users(db: Session = Depends(get_db),
               _: m.User = Depends(get_current_admin_user)):
    rows = db.execute(select(m.User, m.Membresia).join(
        m.Membresia, m.Membresia.user_id == m.User.id).where(
        m.Membresia.organizacion_id == get_org(db)).order_by(m.User.id)).all()
    return [_miembro(db, u, ms) for u, ms in rows]


@users_router.post("", response_model=MiembroResponse, status_code=201)
def create_user(data: UserCreate, db: Session = Depends(get_db),
                _: m.User = Depends(get_current_admin_user)):
    username = data.username.strip()
    _username_libre(db, username)
    u = m.User(username=username, display_name=data.display_name or username,
               hashed_password=get_password_hash(data.password))
    db.add(u)
    db.flush()
    ms = m.Membresia(user_id=u.id, organizacion_id=get_org(db),
                     rol=m.ROL_ADMIN if data.is_admin else m.ROL_MIEMBRO,
                     estado=m.ESTADO_ACTIVO)
    db.add(ms)
    db.commit()
    return _miembro(db, u, ms)


@users_router.put("/{uid}", response_model=MiembroResponse)
def update_user(uid: int, data: UserUpdate, db: Session = Depends(get_db),
                admin: m.User = Depends(get_current_admin_user)):
    u, ms = _membresia_o_404(db, uid)
    org_id = ms.organizacion_id
    if data.password is not None or data.display_name is not None:
        # La cuenta es global: un admin de organización no puede tocar la contraseña de
        # alguien que también está en otras (podría tomar su acceso allá).
        otras = _miembro(db, u, ms).otras_organizaciones
        if not admin.is_superadmin and u.id != admin.id and (otras or u.is_superadmin):
            raise HTTPException(403, "Este usuario pertenece a otras organizaciones: "
                                     "solo él o el superadmin pueden cambiar su cuenta")
        if data.password is not None:
            u.hashed_password = get_password_hash(data.password)
        if data.display_name is not None:
            u.display_name = data.display_name
    if data.is_admin is not None or data.estado is not None:
        if u.id == admin.id:
            raise HTTPException(422, "No podés cambiar tu propio rol ni rechazarte")
        nuevo_rol = (m.ROL_ADMIN if data.is_admin else m.ROL_MIEMBRO) \
            if data.is_admin is not None else ms.rol
        nuevo_estado = data.estado or ms.estado
        deja_de_ser_admin = ms.rol == m.ROL_ADMIN and ms.estado == m.ESTADO_ACTIVO and \
            (nuevo_rol != m.ROL_ADMIN or nuevo_estado != m.ESTADO_ACTIVO)
        if deja_de_ser_admin and _admins_activos(db, org_id) <= 1:
            raise HTTPException(422, "La organización tiene que conservar al menos un admin")
        ms.rol, ms.estado = nuevo_rol, nuevo_estado
    if data.is_active is not None:
        if not admin.is_superadmin:
            raise HTTPException(403, "Solo el superadmin activa o desactiva cuentas; "
                                     "para quitar el acceso a la organización, rechazalo")
        if u.id == admin.id and not data.is_active:
            raise HTTPException(422, "No podés desactivarte a vos mismo")
        u.is_active = data.is_active
    db.commit()
    return _miembro(db, u, ms)


@users_router.delete("/{uid}", status_code=204)
def delete_user(uid: int, db: Session = Depends(get_db),
                admin: m.User = Depends(get_current_admin_user)):
    """Quita al usuario de la organización. La cuenta se borra solo si no le quedan otras."""
    u, ms = _membresia_o_404(db, uid)
    if u.id == admin.id:
        raise HTTPException(422, "No podés eliminarte a vos mismo")
    if ms.rol == m.ROL_ADMIN and ms.estado == m.ESTADO_ACTIVO and \
            _admins_activos(db, ms.organizacion_id) <= 1:
        raise HTTPException(422, "La organización tiene que conservar al menos un admin")
    db.delete(ms)
    db.flush()
    quedan = db.execute(select(m.Membresia.id).where(m.Membresia.user_id == u.id)).first()
    if not quedan and not u.is_superadmin:
        db.delete(u)
    db.commit()
