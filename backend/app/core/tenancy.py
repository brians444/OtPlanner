"""Aislamiento por organización (multi-tenant sobre una única base).

- La organización activa de una sesión vive en ``session.info["org_id"]``. La fija la
  autenticación (``deps.get_token_user``): FastAPI cachea ``get_db`` por request, así que el
  endpoint recibe esa misma sesión ya acotada, sin cambios en los endpoints.
- ``do_orm_execute`` agrega ``WHERE organizacion_id = X`` a todo SELECT / UPDATE / DELETE del
  ORM sobre modelos de organización (incluye ``Session.get``).
- ``before_flush`` completa ``organizacion_id`` en los objetos nuevos e impide escribir o
  mover datos hacia otra organización.
- Fail-closed: una consulta sobre modelos de organización sin organización activa lanza
  ``TenancyError`` en vez de devolver datos de todas. La única excepción explícita es
  ``execution_options(all_orgs=True)`` (IDs globales, migraciones, mantenimiento).
"""
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session, with_loader_criteria

ORG_KEY = "org_id"
ALL_ORGS = "all_orgs"


class TenancyError(RuntimeError):
    pass


def set_org(session: Session, org_id: int | None) -> None:
    session.info[ORG_KEY] = org_id


def get_org(session: Session) -> int | None:
    return session.info.get(ORG_KEY)


def install(tenant_models: list[type]) -> None:
    tenant_models = tuple(tenant_models)
    tenant_mappers = {inspect(cls) for cls in tenant_models}

    @event.listens_for(Session, "do_orm_execute")
    def _scope(state):
        # Cargas de columnas/relaciones de objetos ya cargados: ya pasaron el filtro.
        if state.is_column_load or state.is_relationship_load:
            return
        if not (state.is_select or state.is_update or state.is_delete):
            return
        if state.execution_options.get(ALL_ORGS):
            return
        if not tenant_mappers.intersection(state.all_mappers):
            return
        org = get_org(state.session)
        if org is None:
            raise TenancyError("Consulta de datos sin organización activa")
        # Expresión con parámetro y NO lambda: una lambda con el valor en un default arg
        # queda en la caché de sentencias (p.ej. de Session.get) con la org de la primera
        # llamada y filtraría con la organización equivocada.
        state.statement = state.statement.options(*(
            with_loader_criteria(cls, cls.organizacion_id == org, include_aliases=True)
            for cls in tenant_models))

    @event.listens_for(Session, "before_flush")
    def _stamp(session, _ctx, _instances):
        org = get_org(session)
        for obj in session.new:
            if not isinstance(obj, tenant_models):
                continue
            if obj.organizacion_id is None:
                if org is None:
                    raise TenancyError(
                        f"Alta de {type(obj).__name__} sin organización activa")
                obj.organizacion_id = org
            elif org is not None and obj.organizacion_id != org:
                raise TenancyError("No se pueden crear datos en otra organización")
        for obj in session.dirty:
            if isinstance(obj, tenant_models) and \
                    inspect(obj).attrs.organizacion_id.history.has_changes():
                raise TenancyError("No se puede mover datos entre organizaciones")
