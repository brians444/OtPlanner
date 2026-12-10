from datetime import date, datetime

from sqlalchemy import (Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from ..core.database import Base

ROL_ADMIN = "admin"
ROL_MIEMBRO = "miembro"
ESTADO_ACTIVO = "activo"
ESTADO_RECHAZADO = "rechazado"


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    hashed_password: Mapped[str] = mapped_column(String(128))
    # Administra la plataforma completa: crea organizaciones y entra a cualquiera.
    is_superadmin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # No son columnas: rol y organización activa del request, los fija deps.get_token_user.
    is_admin = False
    organizacion_activa = None


class Organizacion(Base):
    __tablename__ = "organizaciones"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150))
    # Código aleatorio para registrarse/unirse; se puede regenerar o desactivar.
    codigo_invitacion: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    invitacion_activa: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Membresia(Base):
    """Pertenencia de un usuario a una organización (un usuario puede estar en varias)."""
    __tablename__ = "membresias"
    __table_args__ = (UniqueConstraint("user_id", "organizacion_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    organizacion_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organizaciones.id", ondelete="CASCADE"), index=True)
    rol: Mapped[str] = mapped_column(String(20), default=ROL_MIEMBRO)
    estado: Mapped[str] = mapped_column(String(20), default=ESTADO_ACTIVO)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class TenantMixin:
    """Datos que pertenecen a una organización. El filtro en las consultas y el valor al
    insertar los pone app.core.tenancy a partir de la organización activa de la sesión."""

    @declared_attr
    def organizacion_id(cls) -> Mapped[int]:
        return mapped_column(Integer, ForeignKey("organizaciones.id", ondelete="CASCADE"),
                             index=True)


class Proyecto(TenantMixin, Base):
    __tablename__ = "proyectos"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # PRY-001
    proyecto: Mapped[str] = mapped_column(String(300))
    descripcion: Mapped[str] = mapped_column(Text, default="")
    responsable: Mapped[str] = mapped_column(String(150), default="")
    responsable_tecnico: Mapped[str] = mapped_column(String(150), default="")
    project_leader: Mapped[str] = mapped_column(String(150), default="")
    area: Mapped[str] = mapped_column(String(120), default="")
    yacimiento: Mapped[str] = mapped_column(String(120), default="")
    instalacion: Mapped[str] = mapped_column(String(120), default="")
    estado: Mapped[str] = mapped_column(String(80), default="Pendiente")
    prioridad: Mapped[str] = mapped_column(String(40), default="Media")
    fecha_inicio: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_fin_estimada: Mapped[date | None] = mapped_column(Date, nullable=True)
    avance: Mapped[int] = mapped_column(Integer, default=0)
    sprint: Mapped[str] = mapped_column(String(80), default="")
    fase: Mapped[str] = mapped_column(String(80), default="")
    etiqueta_1: Mapped[str] = mapped_column(String(120), default="")
    etiqueta_2: Mapped[str] = mapped_column(String(120), default="")
    etiqueta_3: Mapped[str] = mapped_column(String(120), default="")
    etiqueta_4: Mapped[str] = mapped_column(String(120), default="")
    etiqueta_5: Mapped[str] = mapped_column(String(120), default="")
    comentarios: Mapped[str] = mapped_column(Text, default="")
    ultima_actualizacion: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    enlaces: Mapped[str] = mapped_column(Text, default="")
    modo_tareas: Mapped[str] = mapped_column(String(20), default="Gantt")


class Actividad(TenantMixin, Base):
    __tablename__ = "actividades"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # ACT-001
    proyecto_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("proyectos.id", ondelete="CASCADE"), index=True)
    actividad: Mapped[str] = mapped_column(String(300))
    fecha_inicio: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    avance: Mapped[int] = mapped_column(Integer, default=0)
    etiqueta: Mapped[str] = mapped_column(String(120), default="")
    estado: Mapped[str] = mapped_column(String(80), default="Pendiente")
    depende_de: Mapped[str] = mapped_column(String(20), default="")
    peso: Mapped[float] = mapped_column(Float, default=1.0)
    orden: Mapped[int] = mapped_column(Integer, default=0)


class Comentario(TenantMixin, Base):
    __tablename__ = "comentarios"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # COM-001
    actividad_id: Mapped[str] = mapped_column(String(20), default="", index=True)
    proyecto_id: Mapped[str] = mapped_column(String(20), default="", index=True)
    autor: Mapped[str] = mapped_column(String(120), default="")
    fecha_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    comentario: Mapped[str] = mapped_column(Text)


class Subtarea(TenantMixin, Base):
    __tablename__ = "subtareas"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # SUB-001
    actividad_id: Mapped[str] = mapped_column(String(20), index=True)
    proyecto_id: Mapped[str] = mapped_column(String(20), default="")
    texto: Mapped[str] = mapped_column(Text)
    hecha: Mapped[bool] = mapped_column(Boolean, default=False)
    orden: Mapped[int] = mapped_column(Integer, default=0)
    horas_est: Mapped[float | None] = mapped_column(Float, nullable=True)
    demanda: Mapped[str] = mapped_column(String(20), default="Media")


class ChecklistItem(TenantMixin, Base):
    __tablename__ = "checklist_proyecto"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # CHK-0001
    proyecto_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("proyectos.id", ondelete="CASCADE"), index=True)
    texto: Mapped[str] = mapped_column(Text)
    hecha: Mapped[bool] = mapped_column(Boolean, default=False)
    orden: Mapped[int] = mapped_column(Integer, default=0)
    horas_est: Mapped[float | None] = mapped_column(Float, nullable=True)
    demanda: Mapped[str] = mapped_column(String(20), default="Media")


class Hito(TenantMixin, Base):
    __tablename__ = "hitos"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # HITO-001
    proyecto_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("proyectos.id", ondelete="CASCADE"), index=True)
    hito: Mapped[str] = mapped_column(String(300))
    fecha: Mapped[date | None] = mapped_column(Date, nullable=True)
    estado: Mapped[str] = mapped_column(String(40), default="Pendiente")


class Etiqueta(TenantMixin, Base):
    __tablename__ = "etiquetas"
    __table_args__ = (UniqueConstraint("organizacion_id", "etiqueta"),)
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # ET-01
    etiqueta: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[str] = mapped_column(String(80), default="Otro")
    color_hex: Mapped[str] = mapped_column(String(10), default="2C7BE5")
    activa: Mapped[bool] = mapped_column(Boolean, default=True)


class ListaValor(TenantMixin, Base):
    __tablename__ = "lista_valores"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    catalog: Mapped[str] = mapped_column(String(40), index=True)
    value: Mapped[str] = mapped_column(String(150))
    position: Mapped[int] = mapped_column(Integer, default=0)


class Persona(TenantMixin, Base):
    __tablename__ = "personal"
    __table_args__ = (UniqueConstraint("organizacion_id", "nombre"),)
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # PER-001
    nombre: Mapped[str] = mapped_column(String(150))
    puesto: Mapped[str] = mapped_column(String(120), default="")
    area: Mapped[str] = mapped_column(String(120), default="")
    legajo: Mapped[str] = mapped_column(String(60), default="")
    base: Mapped[str] = mapped_column(String(120), default="")
    francos_disponibles: Mapped[int] = mapped_column(Integer, default=0)
    francos_generados: Mapped[int] = mapped_column(Integer, default=0)
    notas: Mapped[str] = mapped_column(Text, default="")


class Ausencia(TenantMixin, Base):
    __tablename__ = "ausencias"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # AUS-0001
    persona_id: Mapped[str] = mapped_column(
        String(20), ForeignKey("personal.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(40))
    desde: Mapped[date] = mapped_column(Date)
    hasta: Mapped[date] = mapped_column(Date)
    notas: Mapped[str] = mapped_column(Text, default="")


class Tarea(TenantMixin, Base):
    __tablename__ = "tareas"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # TAR-001
    titulo: Mapped[str] = mapped_column(String(300))
    persona_id: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    fecha_inicio: Mapped[date] = mapped_column(Date)
    fecha_fin: Mapped[date | None] = mapped_column(Date, nullable=True)
    horas_est: Mapped[float | None] = mapped_column(Float, nullable=True)
    demanda: Mapped[str] = mapped_column(String(20), default="Media")
    hecha: Mapped[bool] = mapped_column(Boolean, default=False)
    notas: Mapped[str] = mapped_column(Text, default="")
    orden: Mapped[int] = mapped_column(Integer, default=0)


class HistorialCambio(TenantMixin, Base):
    __tablename__ = "historial_cambios"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)  # CH-0001
    proyecto_id: Mapped[str] = mapped_column(String(20), default="", index=True)
    campo: Mapped[str] = mapped_column(String(80))
    valor_anterior: Mapped[str] = mapped_column(Text, default="")
    valor_nuevo: Mapped[str] = mapped_column(Text, default="")
    usuario: Mapped[str] = mapped_column(String(120), default="")
    fecha_hora: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


TENANT_MODELS = [Proyecto, Actividad, Comentario, Subtarea, ChecklistItem, Hito, Etiqueta,
                 ListaValor, Persona, Ausencia, Tarea, HistorialCambio]

from ..core.tenancy import install as _install_tenancy  # noqa: E402

_install_tenancy(TENANT_MODELS)
