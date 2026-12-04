import io

import openpyxl


def _persona(client, auth, nombre="Ana Gómez"):
    r = client.post("/api/personal", headers=auth, json={"nombre": nombre})
    assert r.status_code == 201, r.text
    return r.json()


def _tarea(client, auth, **kw):
    payload = {"titulo": "Revisar bombas", "fecha_inicio": "2026-03-02",
               "fecha_fin": "2026-03-04", "horas_est": 6}
    payload.update(kw)
    r = client.post("/api/tareas", headers=auth, json=payload)
    assert r.status_code == 201, r.text
    return r.json()


def test_tarea_crud(client, auth):
    p = _persona(client, auth)
    t = _tarea(client, auth, persona_id=p["id"])
    assert t["id"] == "TAR-001" and t["orden"] == 1 and t["demanda"] == "Media"
    r = client.put(f"/api/tareas/{t['id']}", headers=auth,
                   json={"hecha": True, "horas_est": 0, "demanda": "Alta"})
    assert r.status_code == 200
    j = r.json()
    assert j["hecha"] is True and j["horas_est"] is None and j["demanda"] == "Alta"
    r = client.put(f"/api/tareas/{t['id']}", headers=auth, json={"persona_id": None})
    assert r.json()["persona_id"] is None
    assert client.delete(f"/api/tareas/{t['id']}", headers=auth).status_code == 204
    assert client.get("/api/tareas", headers=auth).json() == []


def test_tarea_validaciones(client, auth):
    assert client.post("/api/tareas", headers=auth, json={
        "titulo": "X", "fecha_inicio": "2026-03-05",
        "fecha_fin": "2026-03-01"}).status_code == 422
    assert client.post("/api/tareas", headers=auth, json={
        "titulo": "X", "fecha_inicio": "2026-03-05",
        "persona_id": "PER-999"}).status_code == 404
    assert client.put("/api/tareas/TAR-999", headers=auth,
                      json={"hecha": True}).status_code == 404


def test_tarea_move_y_reassign(client, auth):
    p1 = _persona(client, auth, "Ana Gómez")
    p2 = _persona(client, auth, "Luis Pérez")
    t = _tarea(client, auth, persona_id=p1["id"])
    r = client.post(f"/api/tareas/{t['id']}/move", headers=auth,
                    json={"delta_days": 3, "persona_id": p2["id"], "reassign": True})
    assert r.status_code == 200
    j = r.json()
    assert j["fecha_inicio"] == "2026-03-05" and j["fecha_fin"] == "2026-03-07"
    assert j["persona_id"] == p2["id"]
    r = client.post(f"/api/tareas/{t['id']}/move", headers=auth,
                    json={"delta_days": -1, "persona_id": None, "reassign": True})
    j = r.json()
    assert j["persona_id"] is None and j["fecha_inicio"] == "2026-03-04"


def test_delete_persona_deja_tareas_sin_asignar(client, auth):
    p = _persona(client, auth)
    t = _tarea(client, auth, persona_id=p["id"])
    assert client.delete(f"/api/personal/{p['id']}", headers=auth).status_code == 204
    snap = client.get("/api/snapshot", headers=auth).json()
    assert snap["tareas"][0]["id"] == t["id"]
    assert snap["tareas"][0]["persona_id"] is None


def test_tareas_excel_roundtrip(client, auth):
    p = _persona(client, auth)
    _tarea(client, auth, persona_id=p["id"], notas="cambio de sello")
    _tarea(client, auth, titulo="Tarea suelta", fecha_fin=None, horas_est=None)
    r = client.get("/api/excel/export", headers=auth)
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert "Tareas" in wb.sheetnames
    r = client.post("/api/excel/import", headers=auth,
                    files={"file": ("bd.xlsx", r.content,
                                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert r.status_code == 200, r.text
    assert r.json()["imported"]["tareas"] == 2
    snap = client.get("/api/snapshot", headers=auth).json()
    con_persona = [t for t in snap["tareas"] if t["persona_id"] == p["id"]]
    assert len(con_persona) == 1
    assert con_persona[0]["fecha_fin"] == "2026-03-04"
    assert con_persona[0]["notas"] == "cambio de sello"
    suelta = [t for t in snap["tareas"] if t["titulo"] == "Tarea suelta"][0]
    assert suelta["fecha_fin"] is None and suelta["horas_est"] is None