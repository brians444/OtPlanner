"""Seed idempotente: migración, tablas, superadmin, organización inicial y datos demo."""
import logging

import openpyxl
from sqlalchemy import select

from .. import models as m
from ..core.config import BASE_DIR, settings
from ..core.database import Base, SessionLocal, engine
from ..core.security import get_password_hash
from ..core.tenancy import set_org
from ..crud.orgs import crear_org, sembrar_defaults
from ..utils.excel_import import import_workbook
from .migrate import migrar_multiorg

log = logging.getLogger("plannerot")


def seed_all() -> None:
    migrar_multiorg(engine)  # bases de versiones anteriores (una sola organización)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        org = db.execute(select(m.Organizacion).order_by(m.Organizacion.id)).scalars().first()
        if not db.execute(select(m.User.id).limit(1)).first():
            admin = m.User(
                username=settings.seed.admin_username, display_name="Administrador",
                hashed_password=get_password_hash(settings.seed.admin_password),
                is_superadmin=True, is_active=True)
            db.add(admin)
            db.flush()
            if org is None:
                org = crear_org(db, settings.organizaciones.nombre_inicial, admin=admin)
            db.commit()
            log.info("Superadmin '%s' y organización '%s' creados.",
                     settings.seed.admin_username, org.nombre)
        if org is None:
            return

        # Datos demo solo en la organización inicial y solo si está vacía.
        set_org(db, org.id)
        if not db.execute(select(m.Proyecto.id).limit(1)).first():
            excel = (BASE_DIR / settings.seed.excel_path).resolve()
            if not settings.seed.excel_path:
                log.info("Seed sin Excel (excel_path vacío): base nueva con catálogos por defecto.")
            elif excel.is_file():
                wb = openpyxl.load_workbook(excel, data_only=True)
                counts = import_workbook(db, wb, replace=True)
                db.commit()
                log.info("Seed desde %s: %s", excel.name, counts)
            else:
                log.warning("No existe %s; se siembran catálogos por defecto.", excel)
        sembrar_defaults(db, org.id)
        db.commit()
    finally:
        db.close()
