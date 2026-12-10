"""Multi-organización: aislamiento de datos, registro con código, membresías y roles."""
import io
import re

from app import models as m
from app.core.security import get_password_hash
from conftest import TestingSession

CODIGO_A = "TESTCODE0001"  # organización 1 ("Org Test") del conftest


def H(tok: dict) -> dict:
    return {"Authorization": f"Bearer {tok['access_token']}"}


def login(client, username, password="secreto12"):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def registrar_org(client, org="Org B", username="bea"):
    r = client.post("/api/auth/registro-organizacion", json={
        "organizacion": org, "username": username, "password": "secreto12",
        "display_name": username.title()})
    assert r.status_code == 201, r.text
    return r.json()


def nuevo_proyecto(client, h, nombre="P"):
    r = client.post("/api/proyectos", headers=h, json={
        "proyecto": nombre, "responsable": "Ana", "estado": "Pendiente"})
    assert r.status_code == 201, r.text
    return r.json()


def test_registro_organizacion_queda_aislada(client, auth, proyecto):
    tb = registrar_org(client)
    assert tb["organizacion_id"] is not None
    hb = H(tb)
    me = client.get("/api/auth/me", headers=hb).json()
    assert me["organizacion"]["nombre"] == "Org B" and me["is_admin"] is True

    snap = client.get("/api/snapshot", headers=hb).json()
    assert snap["proyectos"] == [] and snap["historial"] == []
    # La organización nueva arranca con sus propios catálogos y etiquetas.
    assert {e["etiqueta"] for e in snap["etiquetas"]} >= {"Urgente", "Mejora"}
    assert any(lv["catalog"] == "Estado" for lv in snap["listas"])

    pid = proyecto["id"]
    assert client.put(f"/api/proyectos/{pid}", headers=hb,
                      json={"proyecto": "hackeado"}).status_code == 404
    assert client.patch(f"/api/proyectos/{pid}/estado", headers=hb,
                        json={"estado": "Completado"}).status_code == 404
    client.delete(f"/api/proyectos/{pid}", headers=hb)
    client.post(f"/api/proyectos/{pid}/duplicate", headers=hb)
    r = client.post("/api/actividades", headers=hb, json={
        "proyecto_id": pid, "actividad": "intrusa",
        "fecha_inicio": "2026-01-05", "fecha_fin": "2026-01-06"})
    assert r.status_code in (404, 422)

    # La organización A no vio nada de eso.
    snap_a = client.get("/api/snapshot", headers=auth).json()
    assert [p["proyecto"] for p in snap_a["proyectos"]] == ["Planta Demo Compresora"]
    assert all(a["actividad"] != "intrusa" for a in snap_a["actividades"])

    # IDs globales: el primer proyecto de B no repite el de A.
    pb = nuevo_proyecto(client, hb, "Proyecto B")
    assert pb["id"] != pid
    assert [p["id"] for p in client.get("/api/snapshot", headers=hb).json()["proyectos"]] \
        == [pb["id"]]


def test_mismo_nombre_de_etiqueta_y_persona_en_dos_orgs(client, auth):
    hb = H(registrar_org(client))
    for h in (auth, hb):
        assert client.post("/api/etiquetas", headers=h, json={
            "etiqueta": "Soldadura", "categoria": "Tipo"}).status_code == 201
        assert client.post("/api/personal", headers=h,
                           json={"nombre": "Juan Pérez"}).status_code == 201


def test_registro_con_codigo_ve_los_proyectos_de_la_org(client, auth, proyecto):
    r = client.post("/api/auth/registro", json={
        "codigo": "test-code-0001", "username": "carla", "password": "secreto12"})
    assert r.status_code == 201, r.text
    hc = H(r.json())
    snap = client.get("/api/snapshot", headers=hc).json()
    assert [p["id"] for p in snap["proyectos"]] == [proyecto["id"]]
    me = client.get("/api/auth/me", headers=hc).json()
    assert me["is_admin"] is False and me["organizacion"]["rol"] == "miembro"
    # Un miembro no ve el código ni administra usuarios.
    assert client.get("/api/organizacion", headers=hc).json()["codigo_invitacion"] is None
    assert client.get("/api/users", headers=hc).status_code == 403


def test_codigo_invalido_desactivado_y_regenerado(client, auth):
    def registro(codigo, user):
        return client.post("/api/auth/registro", json={
            "codigo": codigo, "username": user, "password": "secreto12"}).status_code

    assert registro("NOEXISTE0000", "x1") == 404
    assert client.put("/api/organizacion", headers=auth,
                      json={"invitacion_activa": False}).status_code == 200
    assert registro(CODIGO_A, "x2") == 404
    client.put("/api/organizacion", headers=auth, json={"invitacion_activa": True})
    nuevo = client.post("/api/organizacion/regenerar-codigo", headers=auth).json()
    assert nuevo["codigo_invitacion"] != CODIGO_A
    assert registro(CODIGO_A, "x3") == 404
    assert registro(nuevo["codigo_invitacion"], "x4") == 201


def test_usuario_en_varias_orgs_elige_al_entrar(client, auth, proyecto):
    hb = H(registrar_org(client))
    pb = nuevo_proyecto(client, hb, "Proyecto B")
    # bea se suma también a la organización A con su código.
    r = client.post("/api/auth/unirse", headers=hb, json={"codigo": CODIGO_A})
    assert r.status_code == 200 and r.json()["organizacion_id"] == 1

    t = login(client, "bea")
    assert t["organizacion_id"] is None  # dos organizaciones: tiene que elegir
    h = H(t)
    assert client.get("/api/snapshot", headers=h).json()["detail"]["code"] == "org_required"
    opciones = client.get("/api/auth/organizaciones", headers=h).json()
    assert sorted(o["nombre"] for o in opciones) == ["Org B", "Org Test"]
    rol = {o["nombre"]: o["rol"] for o in opciones}
    assert rol == {"Org B": "admin", "Org Test": "miembro"}

    org_b = next(o["id"] for o in opciones if o["nombre"] == "Org B")
    ta = client.post("/api/auth/seleccionar", headers=h, json={"organizacion_id": 1}).json()
    tb = client.post("/api/auth/seleccionar", headers=h,
                     json={"organizacion_id": org_b}).json()
    ids = lambda tok: [p["id"] for p in client.get("/api/snapshot", headers=H(tok)).json()["proyectos"]]
    assert ids(ta) == [proyecto["id"]] and ids(tb) == [pb["id"]]

    # El refresh conserva la organización elegida.
    r = client.post("/api/auth/refresh", params={"refresh_token": tb["refresh_token"]})
    assert r.json()["organizacion_id"] == org_b


def test_no_puede_seleccionar_org_ajena(client, auth):
    hb = H(registrar_org(client))
    assert client.post("/api/auth/seleccionar", headers=hb,
                       json={"organizacion_id": 1}).status_code == 403


def test_rechazado_no_puede_volver_con_el_codigo(client, auth):
    viejo = client.post("/api/auth/registro", json={
        "codigo": CODIGO_A, "username": "dani", "password": "secreto12"}).json()
    uid = client.get("/api/auth/me", headers=H(viejo)).json()["id"]
    client.put(f"/api/users/{uid}", headers=auth, json={"estado": "rechazado"})
    t = login(client, "dani")
    assert t["organizacion_id"] is None
    assert client.get("/api/auth/organizaciones", headers=H(t)).json() == []
    r = client.post("/api/auth/unirse", headers=H(t), json={"codigo": CODIGO_A})
    assert r.status_code == 403
    # El refresh de un token emitido antes del rechazo tampoco devuelve la organización.
    r = client.post("/api/auth/refresh", params={"refresh_token": viejo["refresh_token"]})
    assert r.status_code == 200 and r.json()["organizacion_id"] is None
    # Y el admin puede reactivarlo.
    assert client.put(f"/api/users/{uid}", headers=auth,
                      json={"estado": "activo"}).status_code == 200
    assert login(client, "dani")["organizacion_id"] == 1


def test_la_org_conserva_al_menos_un_admin(client, auth):
    me = client.get("/api/auth/me", headers=auth).json()
    assert client.put(f"/api/users/{me['id']}", headers=auth,
                      json={"is_admin": False}).status_code == 422
    r = client.post("/api/users", headers=auth, json={
        "username": "segundo", "password": "secreto12", "is_admin": True})
    h2 = H(login(client, "segundo"))
    # Con dos admins, uno puede quitarle el rol al otro, pero no al último.
    assert client.put(f"/api/users/{me['id']}", headers=h2,
                      json={"is_admin": False}).status_code == 200
    assert client.put(f"/api/users/{r.json()['id']}", headers=auth,
                      json={"is_admin": False}).status_code == 403  # auth ya no es admin


def test_admin_de_org_no_toca_cuentas_compartidas(client, auth):
    # bea es admin de B y miembro de A: el admin de A no puede cambiarle la contraseña.
    hb = H(registrar_org(client))
    client.post("/api/auth/unirse", headers=hb, json={"codigo": CODIGO_A})
    bea = next(u for u in client.get("/api/users", headers=auth).json()
               if u["username"] == "bea")
    assert bea["otras_organizaciones"] == 1
    assert client.put(f"/api/users/{bea['id']}", headers=auth,
                      json={"password": "tomada123"}).status_code == 403
    # Quitarla de A no borra su cuenta ni su organización B.
    assert client.delete(f"/api/users/{bea['id']}", headers=auth).status_code == 204
    assert login(client, "bea")["organizacion_id"] is not None


def test_superadmin(client, auth):
    db = TestingSession()
    db.add(m.User(username="root", display_name="Root", is_superadmin=True,
                  hashed_password=get_password_hash("secreto12")))
    db.commit()
    db.close()
    registrar_org(client)
    assert client.get("/api/admin/organizaciones", headers=auth).status_code == 403

    t = login(client, "root")
    assert t["organizacion_id"] is None  # dos organizaciones en la plataforma
    hr = H(t)
    orgs = client.get("/api/admin/organizaciones", headers=hr).json()
    assert sorted(o["nombre"] for o in orgs) == ["Org B", "Org Test"]
    # Entra a cualquiera como admin aunque no sea miembro.
    opciones = client.get("/api/auth/organizaciones", headers=hr).json()
    assert all(o["rol"] == "admin" and not o["es_miembro"] for o in opciones)
    ta = client.post("/api/auth/seleccionar", headers=hr, json={"organizacion_id": 1}).json()
    assert client.get("/api/users", headers=H(ta)).status_code == 200
    r = client.post("/api/admin/organizaciones", headers=hr, json={"nombre": "Org C"})
    assert r.status_code == 201


def test_registro_abierto_desactivado(client, auth, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings.organizaciones, "registro_abierto", False)
    r = client.post("/api/auth/registro-organizacion", json={
        "organizacion": "Org X", "username": "zz", "password": "secreto12"})
    assert r.status_code == 403
    assert client.post("/api/auth/crear-organizacion", headers=auth,
                       json={"nombre": "Otra"}).status_code == 403
    # Con código se puede seguir sumando gente.
    assert client.post("/api/auth/registro", json={
        "codigo": CODIGO_A, "username": "zz", "password": "secreto12"}).status_code == 201


def test_import_excel_de_otra_org_renumera_ids(client, auth, proyecto):
    pid = proyecto["id"]
    a1 = client.post("/api/actividades", headers=auth, json={
        "proyecto_id": pid, "actividad": "A1",
        "fecha_inicio": "2026-01-05", "fecha_fin": "2026-01-09"}).json()
    client.post("/api/actividades", headers=auth, json={
        "proyecto_id": pid, "actividad": "A2", "depende_de": a1["id"],
        "fecha_inicio": "2026-01-12", "fecha_fin": "2026-01-16"})
    xlsx = client.get("/api/excel/export", headers=auth).content
    antes_a = client.get("/api/snapshot", headers=auth).json()

    hb = H(registrar_org(client))
    r = client.post("/api/excel/import", headers=hb, files={"file": (
        "a.xlsx", io.BytesIO(xlsx),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert r.status_code == 200, r.text
    assert r.json()["imported"]["ids_renumerados"] > 0

    snap_b = client.get("/api/snapshot", headers=hb).json()
    assert len(snap_b["proyectos"]) == 1
    pb = snap_b["proyectos"][0]["id"]
    assert pb != pid
    acts = {a["actividad"]: a for a in snap_b["actividades"]}
    assert {a["proyecto_id"] for a in acts.values()} == {pb}
    # La dependencia apunta a la copia de A1 en B, no a la original de A.
    assert acts["A2"]["depende_de"] == acts["A1"]["id"] != a1["id"]

    # La organización A quedó exactamente igual.
    despues_a = client.get("/api/snapshot", headers=auth).json()
    for k in ("proyectos", "actividades", "etiquetas", "personal"):
        assert despues_a[k] == antes_a[k], k


def test_import_reemplaza_solo_la_org_activa(client, auth, proyecto):
    hb = H(registrar_org(client))
    nuevo_proyecto(client, hb, "Proyecto B")
    xlsx_b = client.get("/api/excel/export", headers=hb).content
    # Reimportar en B (reemplazo) no borra los datos de A.
    client.post("/api/excel/import", headers=hb, files={"file": (
        "b.xlsx", io.BytesIO(xlsx_b),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert [p["id"] for p in client.get("/api/snapshot", headers=auth).json()["proyectos"]] \
        == [proyecto["id"]]
    # Y el historial de A no se puede borrar desde B.
    client.delete("/api/historial", headers=hb)
    assert client.get("/api/snapshot", headers=auth).json()["historial"]


def test_ninguna_ruta_de_datos_responde_sin_organizacion(client, auth):
    """Recorre todas las rutas: con un token sin organización activa ninguna puede
    devolver datos (2xx) ni romper (500). Atrapa endpoints nuevos sin la dependencia."""
    from app.main import app

    hb = H(registrar_org(client))
    client.post("/api/auth/unirse", headers=hb, json={"codigo": CODIGO_A})
    h = H(login(client, "bea"))  # dos organizaciones: token sin organización
    publicas = ("/api/auth/", "/api/health")
    probadas = 0
    for path, ops in app.openapi()["paths"].items():
        if path.startswith(publicas):
            continue
        url = re.sub(r"\{[^}]+\}", "1", path)
        for method in ops:
            r = client.request(method.upper(), url, headers=h, json={})
            assert r.status_code in (401, 403, 422), (method, path, r.status_code, r.text[:80])
            probadas += 1
    assert probadas > 40, probadas


def test_token_con_org_revocada_queda_sin_organizacion(client, auth):
    """Tras el rechazo, el token viejo sigue sirviendo para el selector (no queda trabado)."""
    t = client.post("/api/auth/registro", json={
        "codigo": CODIGO_A, "username": "eli", "password": "secreto12"}).json()
    h = H(t)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    client.put(f"/api/users/{uid}", headers=auth, json={"estado": "rechazado"})
    r = client.get("/api/snapshot", headers=h)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "org_required"
    me = client.get("/api/auth/me", headers=h)
    assert me.status_code == 200 and me.json()["organizacion"] is None
    assert client.get("/api/auth/organizaciones", headers=h).json() == []
    # Puede crear su propia organización y seguir.
    r = client.post("/api/auth/crear-organizacion", headers=h, json={"nombre": "Org Eli"})
    assert r.status_code == 201 and r.json()["organizacion_id"] is not None
