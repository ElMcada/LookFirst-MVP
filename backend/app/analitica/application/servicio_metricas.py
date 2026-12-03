import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Protocol

from app.analitica.domain.metricas import calcular
from app.analitica.domain.reporte import Reporte, construir_reporte
from app.shared.errores import EntradaInvalida
from app.shared.kernel import ahora

MAX_DIAS_EXPORTACION = 366


class LectorMetricas(Protocol):
    def filas(self, desde: datetime, hasta: datetime, estilista_id: uuid.UUID | None): ...
    def detalle(self, desde: datetime, hasta: datetime, estilista_id: uuid.UUID | None): ...
    def nombre_usuario(self, usuario_id: uuid.UUID) -> str | None: ...


class GeneradorReporte(Protocol):
    def generar(self, reporte: Reporte) -> bytes: ...


def _rango_utc(desde: date, hasta: date) -> tuple[datetime, datetime]:
    if hasta < desde:
        raise EntradaInvalida("La fecha final debe ser posterior a la inicial.")
    # Fechas locales de Lima (UTC-5) convertidas a UTC
    lima = timezone(timedelta(hours=-5))
    d = datetime.combine(desde, time.min, lima).astimezone(timezone.utc)
    h = datetime.combine(hasta + timedelta(days=1), time.min, lima).astimezone(timezone.utc)
    return d, h


class ServicioMetricas:
    def __init__(self, lector: LectorMetricas, tiempo_tradicional_min: float, generador: GeneradorReporte | None = None):
        self.lector, self.tradicional, self.generador = lector, tiempo_tradicional_min, generador

    def resumen(self, desde: date, hasta: date, estilista_id: uuid.UUID | None) -> dict:
        consultas, sims = self.lector.filas(*_rango_utc(desde, hasta), estilista_id)
        return {"desde": desde.isoformat(), "hasta": hasta.isoformat(), **calcular(consultas, sims, self.tradicional)}

    def exportar(self, desde: date, hasta: date, estilista_id: uuid.UUID | None, generado_por: str) -> bytes:
        """Libro de Excel con la trazabilidad del periodo (qué se probó, qué se eligió, cuánto tardó)."""
        if (hasta - desde).days > MAX_DIAS_EXPORTACION:
            raise EntradaInvalida("Exporta como máximo un año a la vez.")
        consultas, sims = self.lector.detalle(*_rango_utc(desde, hasta), estilista_id)
        filtro = "Todo el salón"
        if estilista_id:
            filtro = self.lector.nombre_usuario(estilista_id) or "Estilista no encontrado"
        reporte = construir_reporte(consultas, sims, desde=desde, hasta=hasta, filtro_estilista=filtro,
                                    generado_por=generado_por, generado_en=ahora())
        return self.generador.generar(reporte)
