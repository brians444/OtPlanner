"""Migración de una base de una sola organización (versiones anteriores) al esquema
multi-organización.

Todo lo existente queda en la organización inicial (``organizaciones.nombre_inicial``):
- cada usuario pasa a ser miembro (admin si era admin);
- el usuario del seed (``seed.admin_username``, o el primer admin) queda como superadmin;
- las tablas de datos ganan ``organizacion_id`` y las unicidades pasan a ser por
  organización (etiquetas, personal).

SQLite no puede agregar FKs ni cambiar UNIQUE con ALTER TABLE, así que las tablas se
recrean y se copian. Se hace en una sola transacción (el DDL de SQLite es transaccional)
y antes se guarda una copia del archivo ``.db``.
"""
import logging
import secrets
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.schema import CreateIndex, CreateTable

from ..core.config import settings
from ..core.database import Base
from ..crud.orgs import _ALPHABET, CODIGO_LEN

log = logging.getLogger("plannerot")


def necesita_migrar(engine: Engine) -> bool:
    tablas = set(inspect(engine).get_table_names())
    return "users" in tablas and "organizaciones" not in tablas


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def migrar_multiorg(engine: Engine) -> bool:
    if not necesita_migrar(engine):
        return False
    if engine.dialect.name != "sqlite":
        raise RuntimeError(
            "La base es de una versión anterior (sin organizaciones) y la migración "
            "automática solo está implementada para SQLite.")

    insp = inspect(engine)
    existentes = set(insp.get_table_names())
    legacy = [t for t in Base.metadata.sorted_tables if t.name in existentes]
    old_cols = {t.name: [c["name"] for c in insp.get_columns(t.name)] for t in legacy}

    db_file = engine.url.database
    if db_file and db_file != ":memory:" and Path(db_file).is_file():
        bak = Path(f"{db_file}.pre-multiorg-{datetime.now():%Y%m%d-%H%M%S}.bak")
        shutil.copy2(db_file, bak)
        log.info("Migración multi-organización: copia de seguridad en %s", bak)

    dialect = engine.dialect
    raw = engine.raw_connection()
    con = raw.driver_connection
    prev_iso = con.isolation_level
    con.isolation_level = None  # BEGIN/COMMIT manuales
    try:
        # Fuera de la transacción: no aplican dentro de ella.
        con.execute("PRAGMA foreign_keys=OFF")
        # Al renombrar, no reescribir las FKs de las otras tablas hacia "_old_*".
        con.execute("PRAGMA legacy_alter_table=ON")
        con.execute("BEGIN")
        for t in legacy:
            for (ix,) in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name=? "
                    "AND sql IS NOT NULL", (t.name,)).fetchall():
                con.execute(f"DROP INDEX {_q(ix)}")
            con.execute(f"ALTER TABLE {_q(t.name)} RENAME TO {_q('_old_' + t.name)}")

        for t in Base.metadata.sorted_tables:
            con.execute(str(CreateTable(t).compile(dialect=dialect)))
            for ix in t.indexes:
                con.execute(str(CreateIndex(ix).compile(dialect=dialect)))

        codigo = "".join(secrets.choice(_ALPHABET) for _ in range(CODIGO_LEN))
        con.execute(
            "INSERT INTO organizaciones (id, nombre, codigo_invitacion, invitacion_activa, "
            "created_at) VALUES (1, ?, ?, 1, CURRENT_TIMESTAMP)",
            (settings.organizaciones.nombre_inicial, codigo))

        for t in legacy:
            nuevas = {c.name for c in t.columns}
            cols = [c for c in old_cols[t.name] if c in nuevas]
            vals = [_q(c) for c in cols]
            if "organizacion_id" in nuevas and "organizacion_id" not in cols:
                cols.append("organizacion_id")
                vals.append("1")
            if t.name == "users" and "is_superadmin" not in cols:
                cols.append("is_superadmin")
                vals.append("0")
            con.execute(
                f"INSERT INTO {_q(t.name)} ({', '.join(_q(c) for c in cols)}) "
                f"SELECT {', '.join(vals)} FROM {_q('_old_' + t.name)}")

        era_admin = "is_admin" in old_cols.get("users", [])
        rol_sql = "CASE WHEN is_admin THEN 'admin' ELSE 'miembro' END" if era_admin \
            else "'miembro'"
        con.execute(
            "INSERT INTO membresias (user_id, organizacion_id, rol, estado, created_at) "
            f"SELECT id, 1, {rol_sql}, 'activo', CURRENT_TIMESTAMP FROM _old_users")
        cur = con.execute("UPDATE users SET is_superadmin=1 WHERE username=?",
                          (settings.seed.admin_username,))
        if cur.rowcount == 0 and era_admin:
            con.execute("UPDATE users SET is_superadmin=1 WHERE id="
                        "(SELECT MIN(id) FROM _old_users WHERE is_admin)")

        for t in reversed(legacy):
            con.execute(f"DROP TABLE {_q('_old_' + t.name)}")

        problemas = con.execute("PRAGMA foreign_key_check").fetchall()
        if problemas:
            log.warning("Migración: %d referencias huérfanas previas (se conservan): %s",
                        len(problemas), problemas[:5])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.execute("PRAGMA legacy_alter_table=OFF")
        con.execute("PRAGMA foreign_keys=ON")
        con.isolation_level = prev_iso
        raw.close()

    log.info("Base migrada a multi-organización: todo quedó en '%s'.",
             settings.organizaciones.nombre_inicial)
    return True
