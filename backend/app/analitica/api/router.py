import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.analitica.application.servicio_metricas import ServicioMetricas
from app.analitica.infrastructure.consultas_sql import LectorMetricasSQL
from app.analitica.infrastructure.excel_openpyxl import GeneradorExcelOpenpyxl
from app.iam.api.dependencias import usuario_actual
from app.iam.domain.usuario import Usuario
from app.shared.api import get_db

router = APIRouter(prefix="/metricas", tags=["Analítica"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _periodo(desde: date | None, hasta: date | None) -> tuple[date, date]:
    hasta = hasta or date.today()
    return desde or hasta - timedelta(days=30), hasta


def _servicio(request: Request, db: Session) -> ServicioMetricas:
    return ServicioMetricas(LectorMetricasSQL(db), request.app.state.settings.tiempo_decision_tradicional_min,
                            GeneradorExcelOpenpyxl())


@router.get("")
def resumen(request: Request, desde: date | None = None, hasta: date | None = None,
            estilista_id: uuid.UUID | None = None, u: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    # El estilista solo ve sus propias consultas; el administrador ve todas o filtra por estilista.
    filtro = estilista_id if u.es_admin else u.id
    return _servicio(request, db).resumen(*_periodo(desde, hasta), filtro)


@router.get("/exportacion", response_class=Response,
            responses={200: {"content": {XLSX: {}}, "description": "Libro de Excel con la trazabilidad"}})
def exportar(request: Request, desde: date | None = None, hasta: date | None = None,
             estilista_id: uuid.UUID | None = None, u: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """Descarga la trazabilidad del periodo en Excel. Mismas reglas de acceso que /metricas."""
    filtro = estilista_id if u.es_admin else u.id
    d, h = _periodo(desde, hasta)
    contenido = _servicio(request, db).exportar(d, h, filtro, generado_por=u.nombre)
    nombre = f"lookfirst_trazabilidad_{d.isoformat()}_a_{h.isoformat()}.xlsx"
    return Response(contenido, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{nombre}"'})
