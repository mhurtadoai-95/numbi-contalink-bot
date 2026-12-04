"""Genera el tablero web (un solo archivo HTML, se abre en cualquier navegador)."""
import json
from datetime import datetime
from pathlib import Path

PLANTILLA = Path(__file__).with_name("tablero_plantilla.html")


def generar(ruta, periodo, resumen, hallazgos, errores, historial=None, demo=False):
    clientes = []
    for _, r in resumen.iterrows():
        hs = hallazgos[(hallazgos["Cliente"] == r["Cliente"])]
        clientes.append({
            "cliente": r["Cliente"], "rfc": r["RFC"], "contador": r["Contador"],
            "calificacion": int(r["Calificación"]), "semaforo": r["Semáforo"],
            "altos": int(r["Altos"]), "medios": int(r["Medios"]), "bajos": int(r["Bajos"]),
            "polizas": int(r.get("Pólizas del mes", 0)), "facturas_pend": int(r.get("Facturas sin contabilizar", 0)),
            "movs_pend": int(r.get("Movs. banco sin contabilizar", 0)),
            "hallazgos": [{"severidad": h["Severidad"], "regla": h["Regla"], "cuenta": h["Cuenta / póliza"],
                           "detalle": h["Detalle"], "accion": h["Qué hacer"]} for _, h in hs.iterrows()],
        })
    tendencia = {"periodos": [], "series": {}}
    if historial is not None and len(historial):
        piv = historial.pivot_table(index="Contador", columns="Periodo", values="Calificación", aggfunc="mean")
        piv = piv.reindex(sorted(piv.columns), axis=1)
        tendencia["periodos"] = list(piv.columns)
        tendencia["series"] = {k: [None if v != v else round(float(v), 1) for v in fila]
                               for k, fila in piv.iterrows()}
    datos = {"periodo": periodo, "generado": datetime.now().strftime("%d/%m/%Y %H:%M"), "demo": demo,
             "clientes": clientes, "tendencia": tendencia,
             "no_revisados": [{"cliente": e["Cliente"], "rfc": e["RFC"], "motivo": e["Motivo"]} for _, e in errores.iterrows()]}
    js = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    Path(ruta).write_text(PLANTILLA.read_text(encoding="utf-8").replace("__DATOS__", js), encoding="utf-8")
    return ruta
