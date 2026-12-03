"""Genera el libro de Excel de trazabilidad con openpyxl: Consultas, Simulaciones y Estilos (tablas con filtros)."""
import io
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

from app.analitica.domain.reporte import Reporte

LIMA = timezone(timedelta(hours=-5))
TINTA, GRIS = "18171A", "5F5C66"

F_FECHA_HORA = "dd/mm/yyyy hh:mm"
F_DECIMAL = "0.0"
F_DECIMAL2 = "0.00"
F_PORCENTAJE = "0%"


def _lima(dt: datetime | None) -> datetime | None:
    """Excel no admite zonas horarias: se muestran en hora de Lima."""
    return dt.astimezone(LIMA).replace(tzinfo=None) if dt else None


def _si_no(v: bool) -> str:
    return "Sí" if v else "No"


@dataclass(frozen=True)
class Columna:
    titulo: str
    valor: Callable
    ancho: int = 14
    formato: str | None = None


COLUMNAS_CONSULTAS = [
    Columna("Consulta", lambda f: f.codigo, 10),
    Columna("ID (BD)", lambda f: f.id_corto, 11),
    Columna("Estilista", lambda f: f.estilista, 22),
    Columna("Inicio", lambda f: _lima(f.iniciada_en), 17, F_FECHA_HORA),
    Columna("Fin", lambda f: _lima(f.finalizada_en), 17, F_FECHA_HORA),
    Columna("Estado", lambda f: f.estado, 26),
    Columna("Duración (min)", lambda f: f.duracion_min, 14, F_DECIMAL),
    Columna("Looks probados", lambda f: f.looks_probados, 14),
    Columna("Look elegido", lambda f: f.look_elegido, 30),
    Columna("Origen del elegido", lambda f: f.origen_elegido, 17),
    Columna("Tipo de cambio elegido", lambda f: f.tipo_cambio_elegido, 20),
    Columna("Tiempo hasta decidir (min)", lambda f: f.tiempo_decision_min, 22, F_DECIMAL),
    Columna("Satisfacción (1-10)", lambda f: f.satisfaccion, 17),
    Columna("Versión consentimiento", lambda f: f.consentimiento_version, 20),
    Columna("Foto eliminada", lambda f: _lima(f.datos_eliminados_en), 17, F_FECHA_HORA),
]

COLUMNAS_SIMULACIONES = [
    Columna("Consulta", lambda f: f.codigo_consulta, 10),
    Columna("N.° de prueba", lambda f: f.prueba, 12),
    Columna("Estilista", lambda f: f.estilista, 22),
    Columna("Fecha y hora", lambda f: _lima(f.creada_en), 17, F_FECHA_HORA),
    Columna("Min. desde inicio", lambda f: f.minutos_desde_inicio, 15, F_DECIMAL),
    Columna("Origen del pedido", lambda f: f.origen, 16),
    Columna("Look", lambda f: f.look, 32),
    Columna("Estilo del catálogo", lambda f: f.estilo_catalogo, 24),
    Columna("Servicio", lambda f: f.servicio, 10),
    Columna("Instrucción del cliente", lambda f: f.instruccion, 36),
    Columna("Tipo de cambio", lambda f: f.tipo_cambio, 14),
    Columna("Interpretado por", lambda f: f.interprete, 24),
    Columna("Motor", lambda f: f.motor, 15),
    Columna("Latencia (s)", lambda f: f.latencia_s, 12, F_DECIMAL2),
    Columna("Dentro del límite", lambda f: _si_no(f.dentro_limite), 15),
    Columna("¿Elegido?", lambda f: _si_no(f.elegido), 11),
]

COLUMNAS_ESTILOS = [
    Columna("Look / estilo", lambda f: f.look, 34),
    Columna("Categoría", lambda f: f.categoria, 14),
    Columna("Veces probado", lambda f: f.veces_probado, 14),
    Columna("Consultas", lambda f: f.consultas, 11),
    Columna("Veces elegido", lambda f: f.veces_elegido, 14),
    Columna("Conversión (elegido/probado)", lambda f: f.conversion, 24, F_PORCENTAJE),
    Columna("Latencia promedio (s)", lambda f: f.latencia_promedio_s, 19, F_DECIMAL2),
]


class GeneradorExcelOpenpyxl:
    def generar(self, r: Reporte) -> bytes:
        wb = Workbook()
        consultas = wb.active
        consultas.title = "Consultas"
        self._tabla(consultas, "TablaConsultas", COLUMNAS_CONSULTAS, r.consultas)
        self._tabla(wb.create_sheet("Simulaciones"), "TablaSimulaciones", COLUMNAS_SIMULACIONES, r.simulaciones)
        self._tabla(wb.create_sheet("Estilos"), "TablaEstilos", COLUMNAS_ESTILOS, r.estilos)
        wb.properties.title = "LookFirst · Trazabilidad de consultas"
        wb.properties.creator = "LookFirst"
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    # ---------- hojas ----------
    def _tabla(self, ws: Worksheet, nombre: str, columnas: list[Columna], filas: list) -> None:
        for j, col in enumerate(columnas, start=1):
            ws.column_dimensions[get_column_letter(j)].width = col.ancho
        if not filas:
            self._encabezado(ws, 1, [c.titulo for c in columnas])
            ws.cell(2, 1, "Sin datos en el periodo seleccionado.").font = Font(italic=True, color=GRIS)
            return
        for j, col in enumerate(columnas, start=1):
            ws.cell(1, j, col.titulo)
        for i, f in enumerate(filas, start=2):
            for j, col in enumerate(columnas, start=1):
                celda = ws.cell(i, j, col.valor(f))
                if col.formato:
                    celda.number_format = col.formato
        # Tabla de Excel: filtros, orden y base directa para tablas dinámicas
        ref = f"A1:{get_column_letter(len(columnas))}{len(filas) + 1}"
        tabla = Table(displayName=nombre, ref=ref)
        tabla.tableStyleInfo = TableStyleInfo(name="TableStyleMedium15", showRowStripes=True)
        ws.add_table(tabla)
        for j in range(1, len(columnas) + 1):
            ws.cell(1, j).alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[1].height = 32
        ws.freeze_panes = "B2"

    # ---------- utilidades ----------
    @staticmethod
    def _encabezado(ws: Worksheet, fila: int, titulos: list[str]) -> None:
        for j, t in enumerate(titulos, start=1):
            c = ws.cell(fila, j, t)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=TINTA)
            c.alignment = Alignment(vertical="center")
