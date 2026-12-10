"""Utilidades de operación de PlannerOT.

    python manage.py serve                          Arranca la API según config.yaml (host/puerto/SSL)
    python manage.py init-config --public-host H    Genera config.yaml con secret JWT aleatorio
    python manage.py set-cors --public-host H       Actualiza los orígenes CORS de config.yaml
    python manage.py init-db                        Crea tablas, admin inicial y catálogos
    python manage.py set-password [usuario]         Cambia (o crea como superadmin) la contraseña

Pensado para el bundle offline (Python embebido), pero funciona igual con el .venv de desarrollo.
"""
import argparse
import getpass
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# El Python embebido corre en modo aislado: no agrega el directorio del script a sys.path.
sys.path.insert(0, str(HERE))

CONFIG = HERE / "config.yaml"
EXAMPLE = HERE / "config.yaml.example"
MIN_PASSWORD = 8


def _cors(public_host: str, web_port: int) -> list[str]:
    hosts = []
    for h in (public_host, "localhost", "127.0.0.1"):
        if h and h not in hosts:
            hosts.append(h)
    return [f"{scheme}://{h}:{web_port}" for h in hosts for scheme in ("http", "https")]


def _load_yaml(path: Path) -> dict:
    import yaml
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _save_yaml(path: Path, data: dict) -> None:
    import yaml
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)
    tmp.replace(path)


def cmd_init_config(a) -> int:
    if CONFIG.exists() and not a.force:
        print(f"{CONFIG.name} ya existe: se conserva (usar --force para regenerarlo).")
        return 0
    cfg = _load_yaml(EXAMPLE)
    cfg["security"]["jwt"]["secret_key"] = secrets.token_hex(32)
    cfg["server"].update(host=a.bind, port=a.api_port, cors_origins=_cors(a.public_host, a.web_port))
    # Sin datos demo en producción. La contraseña sembrada es aleatoria y desechable:
    # el instalador la reemplaza enseguida con `set-password`.
    cfg["seed"].update(excel_path="", admin_password=secrets.token_urlsafe(24))
    if a.demo:
        cfg["seed"]["excel_path"] = a.demo
    _save_yaml(CONFIG, cfg)
    print(f"{CONFIG.name} generado (secret JWT aleatorio, CORS para {a.public_host}:{a.web_port}).")
    return 0


def cmd_set_cors(a) -> int:
    cfg = _load_yaml(CONFIG)
    cfg["server"]["cors_origins"] = _cors(a.public_host, a.web_port)
    if a.api_port:
        cfg["server"]["port"] = a.api_port
    _save_yaml(CONFIG, cfg)
    print("CORS actualizado:", ", ".join(cfg["server"]["cors_origins"]))
    return 0


def cmd_init_db(_a) -> int:
    from app.utils.seed import seed_all
    seed_all()
    print("Base de datos inicializada.")
    return 0


def cmd_set_password(a) -> int:
    from sqlalchemy import select
    from app import models as m
    from app.core.config import settings
    from app.core.database import SessionLocal
    from app.core.security import get_password_hash
    from app.utils.seed import seed_all

    seed_all()  # garantiza que existan las tablas
    username = a.username or settings.seed.admin_username
    while True:
        p1 = getpass.getpass(f"Nueva contraseña para '{username}': ")
        if len(p1) < MIN_PASSWORD:
            print(f"  Debe tener al menos {MIN_PASSWORD} caracteres.")
            continue
        if len(p1.encode()) > 72:
            print("  No puede superar 72 bytes (las tildes y la ñ cuentan doble).")
            continue
        if p1 != getpass.getpass("Repetir contraseña: "):
            print("  No coinciden, probá de nuevo.")
            continue
        break

    db = SessionLocal()
    try:
        u = db.execute(select(m.User).where(m.User.username == username)).scalar_one_or_none()
        if u:
            u.hashed_password = get_password_hash(p1)
            u.is_active = True
            msg = f"Contraseña de '{username}' actualizada."
        else:
            # Recuperación de acceso: se crea como superadmin (entra a todas las organizaciones).
            db.add(m.User(username=username, display_name=username,
                          hashed_password=get_password_hash(p1), is_superadmin=True,
                          is_active=True))
            msg = f"Usuario superadmin '{username}' creado."
        db.commit()
    finally:
        db.close()
    print(msg)
    return 0


def cmd_serve(_a) -> int:
    import uvicorn
    from app.core.config import settings
    s = settings.server
    ssl = {}
    if s.ssl_certfile and s.ssl_keyfile:
        ssl = {"ssl_certfile": s.ssl_certfile, "ssl_keyfile": s.ssl_keyfile}
    uvicorn.run("app.main:app", host=s.host, port=s.port, proxy_headers=False, **ssl)
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="manage.py", description="Operación de PlannerOT")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("init-config", help="Genera config.yaml para producción")
    sp.add_argument("--public-host", required=True, help="Nombre/IP con el que los usuarios acceden")
    sp.add_argument("--api-port", type=int, default=8000)
    sp.add_argument("--web-port", type=int, default=3000)
    sp.add_argument("--bind", default="0.0.0.0", help="Interfaz donde escucha la API")
    sp.add_argument("--demo", default="", help="Ruta a un .xlsx para sembrar datos (opcional)")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(fn=cmd_init_config)

    sp = sub.add_parser("set-cors", help="Actualiza CORS (y opcionalmente el puerto de la API)")
    sp.add_argument("--public-host", required=True)
    sp.add_argument("--web-port", type=int, default=3000)
    sp.add_argument("--api-port", type=int, default=0)
    sp.set_defaults(fn=cmd_set_cors)

    sub.add_parser("init-db", help="Crea tablas, admin y catálogos").set_defaults(fn=cmd_init_db)

    sp = sub.add_parser("set-password", help="Cambia o crea (como admin) un usuario")
    sp.add_argument("username", nargs="?", default="")
    sp.set_defaults(fn=cmd_set_password)

    sub.add_parser("serve", help="Arranca la API según config.yaml").set_defaults(fn=cmd_serve)

    a = p.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
