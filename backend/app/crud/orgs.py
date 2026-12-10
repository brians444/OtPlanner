"""Organizaciones, membresías y códigos de invitación."""
import re
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..core.tenancy import get_org, set_org
from .helpers import next_id

DEFAULT_CATALOGS = {
    "Estado": ["Pendiente", "En progreso", "Testing", "Completado", "Cancelado"],
    "Prioridad": ["Alta", "Media", "Baja"],
    "Fase": ["Fase 1", "Fase 2", "Cerrado"],
    "Sprint": ["Backlog"],
}
DEFAULT_TAGS = [
    ("Urgente", "Prioridad", "E03131"),
    ("Crítico", "Prioridad", "C92A2A"),
    ("Mejora", "Tipo", "2C7BE5"),
]

# Sin caracteres ambiguos (0/O, 1/I/L) para dictarlo o copiarlo a mano.
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODIGO_LEN = 12  # ~59 bits: no se puede adivinar, y el registro tiene rate limit


def nuevo_codigo(db: Session) -> str:
    while True:
        c = "".join(secrets.choice(_ALPHABET) for _ in range(CODIGO_LEN))
        if not db.execute(select(m.Organizacion.id).where(
                m.Organizacion.codigo_invitacion == c)).first():
            return c


def normalizar_codigo(raw: str) -> str:
    """Acepta el código con guiones, espacios o en minúsculas (``k7qm-2xpr-9dzz``)."""
    return re.sub(r"[^A-Z0-9]", "", (raw or "").upper())


def org_por_codigo(db: Session, raw: str) -> m.Organizacion | None:
    c = normalizar_codigo(raw)
    if len(c) != CODIGO_LEN:
        return None
    return db.execute(select(m.Organizacion).where(
        m.Organizacion.codigo_invitacion == c)).scalar_one_or_none()


def membresia(db: Session, user_id: int, org_id: int) -> m.Membresia | None:
    return db.execute(select(m.Membresia).where(
        m.Membresia.user_id == user_id,
        m.Membresia.organizacion_id == org_id)).scalar_one_or_none()


def rol_en_org(db: Session, user: m.User, org_id: int) -> str | None:
    """Rol efectivo del usuario en la organización, o None si no puede entrar."""
    if user.is_superadmin:
        return m.ROL_ADMIN if db.get(m.Organizacion, org_id) else None
    ms = membresia(db, user.id, org_id)
    if ms and ms.estado == m.ESTADO_ACTIVO:
        return ms.rol
    return None


def orgs_disponibles(db: Session, user: m.User) -> list[tuple[m.Organizacion, str, bool]]:
    """(organización, rol, es_miembro) a las que el usuario puede entrar."""
    propias = {ms.organizacion_id: ms for ms in db.execute(
        select(m.Membresia).where(m.Membresia.user_id == user.id)).scalars()}
    q = select(m.Organizacion).order_by(m.Organizacion.nombre, m.Organizacion.id)
    if not user.is_superadmin:
        ids = [oid for oid, ms in propias.items() if ms.estado == m.ESTADO_ACTIVO]
        q = q.where(m.Organizacion.id.in_(ids))
    out = []
    for org in db.execute(q).scalars():
        ms = propias.get(org.id)
        if user.is_superadmin:
            out.append((org, m.ROL_ADMIN, bool(ms and ms.estado == m.ESTADO_ACTIVO)))
        else:
            out.append((org, ms.rol, True))
    return out


def sembrar_defaults(db: Session, org_id: int) -> None:
    """Catálogos y etiquetas iniciales de una organización nueva (IDs globales)."""
    prev = get_org(db)
    set_org(db, org_id)
    try:
        if db.execute(select(m.ListaValor.id).limit(1)).first():
            return
        for cat, vals in DEFAULT_CATALOGS.items():
            for pos, v in enumerate(vals):
                db.add(m.ListaValor(catalog=cat, value=v, position=pos))
        for name, cat, color in DEFAULT_TAGS:
            db.add(m.Etiqueta(id=next_id(db, m.Etiqueta, "ET-", 2), etiqueta=name,
                              categoria=cat, color_hex=color, activa=True))
            db.flush()  # next_id lee la base: la etiqueta siguiente necesita ver esta
        db.flush()  # con la org todavía activa (before_flush la usa para sellar)
    finally:
        set_org(db, prev)


def crear_org(db: Session, nombre: str, admin: m.User | None = None) -> m.Organizacion:
    org = m.Organizacion(nombre=nombre.strip(), codigo_invitacion=nuevo_codigo(db),
                         invitacion_activa=True)
    db.add(org)
    db.flush()
    if admin is not None:
        db.add(m.Membresia(user_id=admin.id, organizacion_id=org.id,
                           rol=m.ROL_ADMIN, estado=m.ESTADO_ACTIVO))
    sembrar_defaults(db, org.id)
    db.flush()
    return org
