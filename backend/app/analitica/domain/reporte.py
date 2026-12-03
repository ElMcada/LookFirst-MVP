"""Reporte de trazabilidad para exportar (Excel). Funciones puras: arman filas listas para analizar KPIs.

Nunca incluye datos biométricos: no hay fotos, rasgos ni forma de rostro; el cliente es anónimo.
"""
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime

from app.analitica.domain.metricas import LIMITE_LATENCIA_S

ORIGEN = {"catalogo": "Catálogo", "texto": "Texto", "voz": "Voz"}
TIPO_CAMBIO = {"conservar": "Solo color", "calvo": "Rapado", "corto": "Corto", "medio": "Medio", "largo": "Largo"}
INTERPRETE = {"catalogo": "Catálogo (sin interpretar)", "llm": "IA (LLM)", "palabras_clave": "Palabras clave"}
MOTOR = {"ia_generativa": "IA generativa", "respaldo_local": "Respaldo local"}
ESTADO = {"activa": "Activa", "finalizada": "Finalizada", "cancelada": "Cancelada (retiró consentimiento)",
          "expirada": "Expirada (sin cerrar)"}
SERVICIO = {"corte": "Corte", "tinte": "Tinte"}


@dataclass(frozen=True)
class ConsultaDetalle:
    id: uuid.UUID
    estilista: str
    estado: str
    iniciada_en: datetime
    finalizada_en: datetime | None
    datos_eliminados_en: datetime | None
    satisfaccion: int | None
    consentimiento_version: str


@dataclass(frozen=True)
class SimulacionDetalle:
    id: uuid.UUID
    consulta_id: uuid.UUID
    creada_en: datetime
    origen: str
    estilo_nombre: str | None
    estilo_tipo: str | None
    instruccion: str | None
    tipo_corte: str
    fuente_prompt: str
    modo: str
    latencia_ms: int
    elegida_en: datetime | None


# ---------- filas del reporte ----------
@dataclass
class FilaReporteConsulta:
    codigo: str                 # C-001, C-002… (orden cronológico dentro del reporte)
    id_corto: str               # primeros 8 caracteres del UUID, para cruzar con la BD
    estilista: str
    iniciada_en: datetime
    finalizada_en: datetime | None
    estado: str
    duracion_min: float | None
    looks_probados: int
    look_elegido: str | None
    origen_elegido: str | None
    tipo_cambio_elegido: str | None
    tiempo_decision_min: float | None
    satisfaccion: int | None
    consentimiento_version: str
    datos_eliminados_en: datetime | None


@dataclass
class FilaReporteSimulacion:
    codigo_consulta: str
    prueba: int                 # 1.ª, 2.ª… prueba dentro de la consulta
    estilista: str
    creada_en: datetime
    origen: str
    look: str
    estilo_catalogo: str | None
    servicio: str | None
    instruccion: str | None
    tipo_cambio: str
    interprete: str
    motor: str
    latencia_s: float
    dentro_limite: bool
    elegido: bool
    minutos_desde_inicio: float


@dataclass
class FilaReporteEstilo:
    look: str
    categoria: str              # Corte / Tinte / Pedido libre
    veces_probado: int
    consultas: int
    veces_elegido: int
    conversion: float
    latencia_promedio_s: float


@dataclass
class Reporte:
    desde: date
    hasta: date
    filtro_estilista: str
    generado_por: str
    generado_en: datetime
    consultas: list[FilaReporteConsulta] = field(default_factory=list)
    simulaciones: list[FilaReporteSimulacion] = field(default_factory=list)
    estilos: list[FilaReporteEstilo] = field(default_factory=list)


def _minutos(a: datetime | None, b: datetime | None) -> float | None:
    return round((b - a).total_seconds() / 60, 2) if a and b else None


def _nombre_look(s: SimulacionDetalle) -> str:
    return s.estilo_nombre or f"“{(s.instruccion or '').strip()}”"


def construir_reporte(consultas: list[ConsultaDetalle], sims: list[SimulacionDetalle], *, desde: date, hasta: date,
                      filtro_estilista: str, generado_por: str, generado_en: datetime) -> Reporte:
    consultas = sorted(consultas, key=lambda c: c.iniciada_en)
    sims = sorted(sims, key=lambda s: s.creada_en)
    codigos = {c.id: f"C-{i:03d}" for i, c in enumerate(consultas, start=1)}
    inicio = {c.id: c.iniciada_en for c in consultas}
    estilista = {c.id: c.estilista for c in consultas}
    por_consulta: dict[uuid.UUID, list[SimulacionDetalle]] = defaultdict(list)
    for s in sims:
        if s.consulta_id in codigos:
            por_consulta[s.consulta_id].append(s)

    filas_c: list[FilaReporteConsulta] = []
    filas_s: list[FilaReporteSimulacion] = []
    for c in consultas:
        propias = por_consulta[c.id]
        elegido = next((s for s in propias if s.elegida_en), None)
        filas_c.append(FilaReporteConsulta(
            codigo=codigos[c.id], id_corto=str(c.id)[:8], estilista=c.estilista, iniciada_en=c.iniciada_en,
            finalizada_en=c.finalizada_en, estado=ESTADO.get(c.estado, c.estado),
            duracion_min=_minutos(c.iniciada_en, c.finalizada_en), looks_probados=len(propias),
            look_elegido=_nombre_look(elegido) if elegido else None,
            origen_elegido=ORIGEN.get(elegido.origen) if elegido else None,
            tipo_cambio_elegido=TIPO_CAMBIO.get(elegido.tipo_corte) if elegido else None,
            tiempo_decision_min=_minutos(c.iniciada_en, elegido.elegida_en) if elegido else None,
            satisfaccion=c.satisfaccion, consentimiento_version=c.consentimiento_version,
            datos_eliminados_en=c.datos_eliminados_en))
        for n, s in enumerate(propias, start=1):
            filas_s.append(FilaReporteSimulacion(
                codigo_consulta=codigos[c.id], prueba=n, estilista=estilista[c.id], creada_en=s.creada_en,
                origen=ORIGEN.get(s.origen, s.origen), look=_nombre_look(s), estilo_catalogo=s.estilo_nombre,
                servicio=SERVICIO.get(s.estilo_tipo) if s.estilo_tipo else None, instruccion=s.instruccion,
                tipo_cambio=TIPO_CAMBIO.get(s.tipo_corte, s.tipo_corte),
                interprete=INTERPRETE.get(s.fuente_prompt, s.fuente_prompt), motor=MOTOR.get(s.modo, s.modo),
                latencia_s=round(s.latencia_ms / 1000, 2), dentro_limite=s.latencia_ms / 1000 <= LIMITE_LATENCIA_S,
                elegido=s.elegida_en is not None, minutos_desde_inicio=_minutos(inicio[c.id], s.creada_en) or 0.0))

    return Reporte(desde=desde, hasta=hasta, filtro_estilista=filtro_estilista, generado_por=generado_por,
                   generado_en=generado_en, consultas=filas_c, simulaciones=filas_s,
                   estilos=ranking_estilos(sims, set(codigos)))


def ranking_estilos(sims: list[SimulacionDetalle], consultas_validas: set[uuid.UUID]) -> list[FilaReporteEstilo]:
    """Qué se prueba y qué se elige. Los pedidos libres se agrupan por tipo de cambio (no por texto exacto)."""
    grupos: dict[tuple[str, str], list[SimulacionDetalle]] = defaultdict(list)
    for s in sims:
        if s.consulta_id not in consultas_validas:
            continue
        if s.estilo_nombre:
            clave = (s.estilo_nombre, SERVICIO.get(s.estilo_tipo or "", "Catálogo"))
        else:
            clave = (f"Pedido libre · {TIPO_CAMBIO.get(s.tipo_corte, s.tipo_corte)}", "Pedido libre")
        grupos[clave].append(s)
    filas = []
    for (look, categoria), lista in grupos.items():
        elegidos = sum(1 for s in lista if s.elegida_en)
        filas.append(FilaReporteEstilo(
            look=look, categoria=categoria, veces_probado=len(lista), consultas=len({s.consulta_id for s in lista}),
            veces_elegido=elegidos, conversion=round(elegidos / len(lista), 4),
            latencia_promedio_s=round(sum(s.latencia_ms for s in lista) / len(lista) / 1000, 2)))
    return sorted(filas, key=lambda f: (-f.veces_elegido, -f.veces_probado, f.look))
