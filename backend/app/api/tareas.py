from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..core.database import get_db
from ..core.deps import get_current_active_user
from ..core.websocket import notify
from ..crud.helpers import next_id, norm
from ..schemas import TareaCreate, TareaMove, TareaResponse, TareaUpdate
from .checklist import _dem

router = APIRouter()


def _check_persona(db: Session, pid: str | None) -> None:
    if pid is not None and not db.get(m.Persona, pid):
        raise HTTPException(404, "Persona no encontrada")


def _check_dates(ini, fin) -> None:
    if fin is not None and fin < ini:
        raise HTTPException(422, "La fecha 'fin' no puede ser anterior a 'inicio'")


@router.get("", response_model=list[TareaResponse])
def list_tareas(db: Session = Depends(get_db),
                u: m.User = Depends(get_current_active_user)):
    return list(db.execute(select(m.Tarea).order_by(
        m.Tarea.persona_id, m.Tarea.fecha_inicio, m.Tarea.orden, m.Tarea.id)).scalars())


@router.post("", response_model=TareaResponse, status_code=201)
def create_tarea(data: TareaCreate, db: Session = Depends(get_db),
                 u: m.User = Depends(get_current_active_user)):
    _check_persona(db, data.persona_id)
    _check_dates(data.fecha_inicio, data.fecha_fin)
    q = select(m.Tarea.orden)
    if data.persona_id:
        q = q.where(m.Tarea.persona_id == data.persona_id)
    mx = max((o for (o,) in db.execute(q)), default=0)
    t = m.Tarea(id=next_id(db, m.Tarea, "TAR-", 3), titulo=norm(data.titulo),
                persona_id=data.persona_id, fecha_inicio=data.fecha_inicio,
                fecha_fin=data.fecha_fin, horas_est=data.horas_est or None,
                demanda=_dem(data.demanda), notas=data.notas, orden=mx + 1)
    db.add(t)
    db.commit()
    db.refresh(t)
    notify(db)
    return t


@router.put("/{tid}", response_model=TareaResponse)
def update_tarea(tid: str, data: TareaUpdate, db: Session = Depends(get_db),
                 u: m.User = Depends(get_current_active_user)):
    t = db.get(m.Tarea, tid)
    if not t:
        raise HTTPException(404, "Tarea no encontrada")
    payload = data.model_dump(exclude_unset=True)
    if "persona_id" in payload:
        _check_persona(db, payload["persona_id"])
    if "titulo" in payload:
        payload["titulo"] = norm(payload["titulo"])
    if "demanda" in payload:
        payload["demanda"] = _dem(payload["demanda"])
    if "horas_est" in payload:
        payload["horas_est"] = payload["horas_est"] or None
    _check_dates(payload.get("fecha_inicio", t.fecha_inicio),
                 payload.get("fecha_fin", t.fecha_fin))
    for f, v in payload.items():
        setattr(t, f, v)
    db.commit()
    db.refresh(t)
    notify(db)
    return t


@router.post("/{tid}/move", response_model=TareaResponse)
def move_tarea(tid: str, data: TareaMove, db: Session = Depends(get_db),
               u: m.User = Depends(get_current_active_user)):
    t = db.get(m.Tarea, tid)
    if not t:
        raise HTTPException(404, "Tarea no encontrada")
    if data.reassign:
        _check_persona(db, data.persona_id)
        t.persona_id = data.persona_id
    if data.delta_days:
        t.fecha_inicio = t.fecha_inicio + timedelta(days=data.delta_days)
        if t.fecha_fin:
            t.fecha_fin = t.fecha_fin + timedelta(days=data.delta_days)
    db.commit()
    db.refresh(t)
    notify(db)
    return t


@router.delete("/{tid}", status_code=204)
def delete_tarea(tid: str, db: Session = Depends(get_db),
                 u: m.User = Depends(get_current_active_user)):
    t = db.get(m.Tarea, tid)
    if not t:
        raise HTTPException(404, "Tarea no encontrada")
    db.delete(t)
    db.commit()
    notify(db)