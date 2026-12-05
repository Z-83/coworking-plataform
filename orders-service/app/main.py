"""orders-service: reservas del coworking (base del LAB 12) con observabilidad.

Ejecutar en local:  uvicorn app.main:app --reload --port 8000
"""
import os
import time
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import Boolean, Column, Integer, String, create_engine, func, select, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

import metrics
from telemetry import setup_telemetry

# ---------------------------------------------------------------------------
# Base de datos (PostgreSQL en Docker; SQLite si no se define DATABASE_URL)
# ---------------------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./orders.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()

OPEN_HOUR, CLOSE_HOUR = 7, 20

# Catalogo de espacios (en el LAB 12 vivia en main.py)
SPACES = [
    {"id": "ESP001", "name": "Sala Ejecutiva", "capacity": 6, "price_per_hour": 40000},
    {"id": "ESP002", "name": "Oficina Privada", "capacity": 2, "price_per_hour": 25000},
    {"id": "ESP003", "name": "Escritorio Compartido", "capacity": 1, "price_per_hour": 8000},
    {"id": "ESP004", "name": "Sala de Conferencias", "capacity": 15, "price_per_hour": 90000},
    {"id": "ESP005", "name": "Sala Creativa", "capacity": 4, "price_per_hour": 30000},
]
SPACES_BY_ID = {s["id"]: s for s in SPACES}


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, autoincrement=True)
    space_id = Column(String(10), nullable=False)
    day = Column(String(10), nullable=False)
    start_hour = Column(Integer, nullable=False)
    hours = Column(Integer, nullable=False)
    name = Column(String(80), nullable=False)
    active = Column(Boolean, nullable=False, default=True)

    def to_dict(self):
        return {"id": self.id, "space_id": self.space_id, "date": self.day,
                "start_hour": self.start_hour, "hours": self.hours,
                "name": self.name, "active": self.active}


class OrderIn(BaseModel):
    space_id: str
    date: str
    start_hour: int
    hours: int = 2
    name: str


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def refresh_active_gauge(db: Session) -> None:
    n = db.scalar(select(func.count()).select_from(Order).where(Order.active.is_(True)))
    metrics.ORDERS_ACTIVE.set(n or 0)


# ---------------------------------------------------------------------------
# Aplicacion
# ---------------------------------------------------------------------------
app = FastAPI(title="orders-service (Coworking)")
app.middleware("http")(metrics.metrics_middleware)
setup_telemetry(app, engine)

FRONTEND_INDEX = Path(__file__).parent / "static" / "index.html"


@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND_INDEX)


@app.on_event("startup")
def startup():
    # PostgreSQL puede tardar unos segundos en aceptar conexiones: reintentos.
    for intento in range(30):
        try:
            Base.metadata.create_all(engine)
            break
        except Exception as exc:  # noqa: BLE001
            print(f"Esperando la base de datos ({intento + 1}/30): {exc}", flush=True)
            time.sleep(2)
    else:
        raise RuntimeError("No se pudo conectar a la base de datos")
    with SessionLocal() as db:
        refresh_active_gauge(db)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def metrics_route():
    return metrics.metrics_endpoint()


@app.get("/spaces")
def list_spaces():
    metrics.CATALOG_CALLS.inc()
    return SPACES


@app.get("/orders")
def list_orders(db: Session = Depends(get_db)):
    return [o.to_dict() for o in db.scalars(select(Order).order_by(Order.id))]


@app.post("/orders", status_code=201)
def create_order(body: OrderIn, db: Session = Depends(get_db)):
    metrics.CATALOG_CALLS.inc()  # se consulta el catalogo para validar el espacio
    if body.space_id not in SPACES_BY_ID:
        raise HTTPException(404, "El espacio no existe.")
    if not body.name.strip():
        raise HTTPException(422, "Escribe un nombre para la reserva.")
    try:
        d = date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(422, "Fecha invalida (usa AAAA-MM-DD).")
    if d < date.today():
        raise HTTPException(422, "No se puede reservar en una fecha pasada.")
    if body.hours < 1 or body.start_hour < OPEN_HOUR or body.start_hour + body.hours > CLOSE_HOUR:
        raise HTTPException(422, f"El horario debe estar entre las {OPEN_HOUR}:00 y las {CLOSE_HOUR}:00.")

    fin = body.start_hour + body.hours
    choque = db.scalar(
        select(Order.id).where(
            Order.space_id == body.space_id, Order.day == body.date, Order.active.is_(True),
            Order.start_hour < fin, Order.start_hour + Order.hours > body.start_hour,
        ).limit(1)
    )
    if choque:
        raise HTTPException(409, "Ese espacio ya esta reservado en ese horario.")

    order = Order(space_id=body.space_id, day=body.date, start_hour=body.start_hour,
                  hours=body.hours, name=body.name.strip())
    db.add(order)
    db.commit()
    db.refresh(order)
    metrics.ORDERS_CREATED.inc()
    refresh_active_gauge(db)
    return order.to_dict()


@app.delete("/orders/{order_id}")
def cancel_order(order_id: int, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if not order or not order.active:
        raise HTTPException(404, "La orden no existe.")
    order.active = False
    db.commit()
    refresh_active_gauge(db)
    return {"cancelled": order_id}
