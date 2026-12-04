"""Datos de ejemplo para probar el bot sin entrar a Contalink (revisar.bat --demo)."""
from collections import defaultdict

from . import contalink

NOMBRES = {
    "101-01": "Caja general", "102-01": "Bancos BBVA", "105-01": "Clientes nacionales - Cliente A",
    "105-02": "Clientes nacionales - Cliente B", "107-01": "Deudores por identificar",
    "118-01": "IVA acreditable pagado", "201-01": "Proveedores nacionales", "209-01": "IVA trasladado no cobrado",
    "213-01": "Impuestos por pagar", "301-01": "Capital social", "401-01": "Ingresos por servicios",
    "601-01": "Gastos generales",
}
ACREEDORAS = ("2", "3", "4")

CLIENTES_DEMO = [
    # cliente, rfc, contador, errores
    ("Comercializadora Alfa SA de CV", "CAL150101AB1", "Ana López", []),
    ("Servicios Beta SC", "SBE180505CD2", "Ana López", ["transitoria", "fact_pend"]),
    ("Grupo Gamma SAPI de CV", "GGA200202EF3", "Luis Pérez", ["bancos_negativo", "imp_sin_pago", "duplicada"]),
    ("Delta Consultores SC", "DCO190909GH4", "Luis Pérez", ["descuadre", "iva_mal"]),
    ("Épsilon Logística SA de CV", "ELO170707IJ5", "Karla Ruiz", ["cliente_acreedor", "sin_bancos"]),
    ("Zeta Diseño SC", "ZDI210303KL6", "Karla Ruiz", ["sin_mov"]),
]


def _datos(errores, escala=1.0):
    ini = {"102-01": 200000, "105-01": 60000, "105-02": 40000, "201-01": -80000, "213-01": -20000, "301-01": -200000}
    debe, haber = defaultdict(float), defaultdict(float)
    pol = []

    def p(tipo, folio, lineas, desc=None, cuadra=True):
        for c, d, h in lineas:
            debe[c] += d
            haber[c] += h
        td, th = sum(x[1] for x in lineas), sum(x[2] for x in lineas)
        pol.append({"id": f"{tipo}{folio}{len(pol)}", "fecha": "15/11/2026", "folio": folio,
                    "origen": "Factura" if tipo != "Diario" else "Manual", "tipo": tipo,
                    "descripcion": desc if desc is not None else folio, "debe": td, "haber": th,
                    "movs": [{"cuenta": c, "debe": d, "haber": h} for c, d, h in lineas]})

    if "sin_mov" not in errores:
        v = 100000 * escala
        iva = v * (0.20 if "iva_mal" in errores else 0.16)
        p("Venta ( Ingreso )", "A101", [("105-01", v + iva, 0), ("401-01", 0, v), ("209-01", 0, iva)])
        g = 50000 * escala
        p("Compra ( Egreso )", "F-778", [("601-01", g, 0), ("118-01", g * .16, 0), ("201-01", 0, g * 1.16)])
        if "duplicada" in errores:
            p("Compra ( Egreso )", "F-778", [("601-01", g, 0), ("118-01", g * .16, 0), ("201-01", 0, g * 1.16)])
        if "sin_bancos" not in errores:
            p("Cobro ( Ingreso )", "A090", [("102-01", 90000 * escala, 0), ("105-01", 0, 90000 * escala)])
            if "cliente_acreedor" in errores:
                p("Cobro ( Ingreso )", "B012", [("102-01", 55000, 0), ("105-02", 0, 55000)])
            p("Pago ( Egreso )", "F-700", [("201-01", 60000, 0), ("102-01", 0, 60000)])
            if "imp_sin_pago" not in errores:
                p("Diario", "D-1", [("213-01", 20000, 0), ("102-01", 0, 20000)], desc="Pago de impuestos octubre")
            if "bancos_negativo" in errores:
                p("Pago ( Egreso )", "F-650", [("201-01", 300000, 0), ("102-01", 0, 300000)])
            if "transitoria" in errores:
                p("Diario", "D-2", [("107-01", 12500, 0), ("102-01", 0, 12500)], desc="")
            p("Diario", "D-3", [("101-01", 5000, 0), ("102-01", 0, 5000)], desc="Fondo de caja")
        if "descuadre" in errores:
            p("Diario", "D-9", [("601-01", 3480, 0)], desc="Gasto sin contrapartida")
    items = []
    for c in sorted(set(ini) | set(debe) | set(haber)):
        s = -1 if c[0] in ACREEDORAS else 1
        i, d, h = ini.get(c, 0), debe[c], haber[c]
        items.append({"id": c, "padre_id": c[:3], "numero_cuenta": c, "nombre": NOMBRES[c], "nivel_cuenta": "3",
                      "naturaleza": "2" if s < 0 else "1", "agrupador_sat": c[:3] + "." + c[4:6],
                      "initial_balance": s * i, "charges_sum": d, "payments_sum": h, "ending_balance": s * (i + d - h)})
    return items, pol


def balanza(errores, anio, mes, escala=1.0):
    return contalink.balanza(_datos(errores, escala)[0])


def polizas(errores, anio, mes):
    return contalink.polizas(_datos(errores)[1])


def no_contabilizados(errores):
    r = {"facturas": [], "movimientos": []}
    if "fact_pend" in errores:
        r["facturas"] = [{"fecha_expedicion": "20/08/2026", "folio": "A55", "total": "18560.00"},
                         {"fecha_expedicion": "12/11/2026", "folio": "A61", "total": "9280.00"}]
    if "sin_bancos" in errores:
        r["movimientos"] = [{"fecha": "05/11/2026", "referencia": "SPEI 112", "deposito": "90000", "retiro": "0"},
                            {"fecha": "20/11/2026", "referencia": "Pago prov", "deposito": "0", "retiro": "60000"}]
    return contalink.no_contabilizados(r)


def historia(errores, anio, mes, n):
    """Meses previos sin errores. Para Delta los ingresos previos eran mayores (provoca alerta de variación)."""
    factor = 2.4 if "iva_mal" in errores else 1.0
    escalas = [1.0, 0.95, 1.1, 1.05, 0.9, 1.0]
    return [balanza([], anio, mes, escalas[k % len(escalas)] * factor) for k in range(n)]


def historial(resumen, anio, mes):
    """Historial inventado de 6 meses para ver la tendencia en el demo."""
    import pandas as pd
    filas, ajustes = [], {"Ana López": [-14, -9, -6, -2, 1], "Luis Pérez": [8, 12, 4, 9, 3], "Karla Ruiz": [30, 22, 18, 10, 6]}
    for k in range(5, 0, -1):
        t = anio * 12 + (mes - 1) - k
        per = f"{t // 12}-{t % 12 + 1:02d}"
        for _, r in resumen.iterrows():
            filas.append({"Periodo": per, "Cliente": r["Cliente"], "Contador": r["Contador"],
                          "Calificación": max(0, min(100, r["Calificación"] + ajustes.get(r["Contador"], [0] * 5)[5 - k]))})
    for _, r in resumen.iterrows():
        filas.append({"Periodo": f"{anio}-{mes:02d}", "Cliente": r["Cliente"], "Contador": r["Contador"], "Calificación": r["Calificación"]})
    return pd.DataFrame(filas)
