"""Exportación de la trazabilidad a Excel (Analítica)."""
import io
import uuid


from openpyxl import load_workbook

from app.analitica.domain.reporte import SimulacionDetalle, ranking_estilos
from app.consulta.domain.consulta import VERSION_CONSENTIMIENTO
from app.shared.kernel import ahora
from tests.conftest import foto_jpg, token

CONSENT = {"acepta_consentimiento": True, "version_consentimiento": VERSION_CONSENTIMIENTO}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _consulta_completa(client, h, satisfaccion=9):
    cid = client.post("/consultas", headers=h, json=CONSENT).json()["id"]
    analisis = client.post(f"/consultas/{cid}/foto", headers=h, files={"file": ("f.jpg", foto_jpg(), "image/jpeg")}).json()
    tinte = next(e for e in analisis["recomendaciones"] if e["tipo"] == "tinte")
    client.post(f"/consultas/{cid}/simulaciones", headers=h, json={"origen": "catalogo", "estilo_id": tinte["id"]})
    sim = client.post(f"/consultas/{cid}/simulaciones", headers=h,
                      json={"origen": "voz", "instruccion": "quiero un bob cobrizo"}).json()
    client.post(f"/consultas/{cid}/simulaciones/{sim['id']}/elegir", headers=h)
    client.post(f"/consultas/{cid}/finalizar", headers=h, json={"satisfaccion": satisfaccion})
    return tinte["nombre"]


def _libro(resp):
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == XLSX
    assert "attachment" in resp.headers["content-disposition"]
    return load_workbook(io.BytesIO(resp.content))


def _filas(ws):
    encabezado = [c.value for c in ws[1]]
    return [dict(zip(encabezado, (c.value for c in fila))) for fila in ws.iter_rows(min_row=2)]


def test_exporta_trazabilidad_completa(client, estilista):
    nombre_tinte = _consulta_completa(client, estilista)
    wb = _libro(client.get("/metricas/exportacion", headers=estilista))
    assert wb.sheetnames == ["Consultas", "Simulaciones", "Estilos"]

    consultas = _filas(wb["Consultas"])
    assert len(consultas) == 1
    c = consultas[0]
    assert c["Consulta"] == "C-001" and c["Estilista"] == "Ana Estilista" and c["Looks probados"] == 2
    assert c["Look elegido"] == "“quiero un bob cobrizo”" and c["Origen del elegido"] == "Voz"
    assert c["Satisfacción (1-10)"] == 9 and c["Estado"] == "Finalizada" and c["Foto eliminada"] is not None

    sims = _filas(wb["Simulaciones"])
    assert [s["N.° de prueba"] for s in sims] == [1, 2]
    assert sims[0]["Origen del pedido"] == "Catálogo" and sims[0]["Estilo del catálogo"] == nombre_tinte
    assert sims[0]["Tipo de cambio"] == "Solo color" and sims[0]["¿Elegido?"] == "No"
    assert sims[1]["Instrucción del cliente"] == "quiero un bob cobrizo" and sims[1]["Tipo de cambio"] == "Medio"
    assert sims[1]["¿Elegido?"] == "Sí" and sims[1]["Interpretado por"] == "Palabras clave"

    estilos = {e["Look / estilo"]: e for e in _filas(wb["Estilos"])}
    assert estilos["Pedido libre · Medio"]["Veces elegido"] == 1
    assert estilos[nombre_tinte]["Conversión (elegido/probado)"] == 0



def test_el_estilista_solo_exporta_lo_suyo(client, admin, estilista):
    _consulta_completa(client, estilista)
    client.post("/usuarios", headers=admin, json={"nombre": "Luis", "email": "luis@salon.pe", "password": "estilista2"})
    luis = token(client, "luis@salon.pe", "estilista2")
    _consulta_completa(client, luis, satisfaccion=7)

    # Aunque pida las de Ana, el estilista solo recibe las suyas
    ana_id = next(u["id"] for u in client.get("/usuarios", headers=admin).json() if u["email"] == "ana@salon.pe")
    propias = _filas(_libro(client.get(f"/metricas/exportacion?estilista_id={ana_id}", headers=luis))["Consultas"])
    assert [c["Estilista"] for c in propias] == ["Luis"]

    todas = _filas(_libro(client.get("/metricas/exportacion", headers=admin))["Consultas"])
    assert sorted(c["Estilista"] for c in todas) == ["Ana Estilista", "Luis"]
    solo_ana = _libro(client.get(f"/metricas/exportacion?estilista_id={ana_id}", headers=admin))
    assert [c["Estilista"] for c in _filas(solo_ana["Consultas"])] == ["Ana Estilista"]


def test_periodo_sin_datos_y_validaciones(client, estilista):
    wb = _libro(client.get("/metricas/exportacion?desde=2020-01-01&hasta=2020-01-31", headers=estilista))
    assert wb["Consultas"]["A2"].value == "Sin datos en el periodo seleccionado."
    assert client.get("/metricas/exportacion?desde=2026-02-01&hasta=2026-01-01", headers=estilista).status_code == 422
    assert client.get("/metricas/exportacion?desde=2024-01-01&hasta=2026-01-01", headers=estilista).status_code == 422
    assert client.get("/metricas/exportacion").status_code == 401


def test_ranking_agrupa_pedidos_libres_por_tipo_de_cambio():
    c, t = uuid.uuid4(), ahora()
    def sim(estilo=None, tipo_corte="conservar", elegida=False, instr=None):
        return SimulacionDetalle(uuid.uuid4(), c, t, "texto" if instr else "catalogo", estilo, "tinte" if estilo else None,
                                 instr, tipo_corte, "llm", "ia_generativa", 4000, t if elegida else None)
    r = ranking_estilos([sim("Cobrizo"), sim("Cobrizo", elegida=True), sim(instr="rubio"), sim(instr="rojo")], {c})
    assert [(f.look, f.veces_probado, f.veces_elegido, f.conversion) for f in r] == [
        ("Cobrizo", 2, 1, 0.5), ("Pedido libre · Solo color", 2, 0, 0.0)]
