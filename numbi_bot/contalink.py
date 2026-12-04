"""Convierte lo que entrega Contalink a tablas uniformes para las reglas."""
import re
from datetime import datetime

import pandas as pd

COLS = ["id", "padre_id", "numero", "cuenta", "nivel", "ini", "debe", "haber", "fin", "agrupador"]


def _num(v):
    if v is None or v == "":
        return 0.0
    if isinstance(v, str):
        v = v.replace(",", "").replace("$", "").strip()
    try:
        return float(v)
    except ValueError:
        return 0.0


def balanza(items) -> pd.DataFrame:
    """Balanza de Contalink (pantalla web). Los saldos vienen con el signo de la naturaleza de la cuenta
    (naturaleza '1' = deudora, '2' = acreedora); aquí se pasan a saldo deudor positivo / acreedor negativo."""
    filas = []
    for it in items:
        signo = -1 if str(it.get("naturaleza")) == "2" else 1
        filas.append({
            "id": str(it.get("id", "")), "padre_id": str(it.get("padre_id") or ""),
            "numero": str(it.get("numero_cuenta", "")).strip(), "cuenta": str(it.get("nombre", "")).strip(),
            "nivel": int(_num(it.get("nivel_cuenta") or it.get("account_level"))),
            "ini": signo * _num(it.get("initial_balance")),
            "debe": _num(it.get("charges_sum")), "haber": _num(it.get("payments_sum")),
            "fin": signo * _num(it.get("ending_balance")),
            "agrupador": str(it.get("agrupador_sat") or ""),
        })
    return preparar(pd.DataFrame(filas, columns=COLS))


def preparar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    def mayor(r):
        agr = re.sub(r"\D", "", str(r.get("agrupador", "")).split(".")[0])   # "102.01" -> "102"
        if len(agr) >= 3:
            return agr[:3]
        dig = re.sub(r"\D", "", str(r["numero"]))                          # "102-01-001" -> "102"
        return dig[:3] if len(dig) >= 3 else ""
    df["mayor"] = df.apply(mayor, axis=1) if len(df) else []
    if len(df) and df["padre_id"].astype(bool).any():
        df["hoja"] = ~df["id"].isin(set(df["padre_id"]))
    else:
        nums = list(df["numero"])
        df["hoja"] = [not any(o != n and o.startswith(n) for o in nums) for n in nums]
    return df


def fecha(s):
    try:
        return datetime.strptime(s.strip()[:10], "%d/%m/%Y").date()
    except Exception:
        return None


def polizas(lista) -> pd.DataFrame:
    filas = []
    for p in lista:
        movs = p.get("movs") or []
        filas.append({"id": p.get("id"), "fecha": fecha(p.get("fecha", "")), "folio": p.get("folio", ""),
                      "origen": p.get("origen", ""), "tipo": p.get("tipo", ""),
                      "descripcion": (p.get("descripcion") or "").strip(),
                      "debe": _num(p.get("debe")), "haber": _num(p.get("haber")),
                      "lineas": len(movs), "cuentas": ", ".join(sorted({m.get("cuenta", "") for m in movs}))})
    return pd.DataFrame(filas, columns=["id", "fecha", "folio", "origen", "tipo", "descripcion",
                                        "debe", "haber", "lineas", "cuentas"])


def no_contabilizados(r):
    fac = pd.DataFrame([{"fecha": fecha(x.get("fecha_expedicion", "")), "folio": x.get("folio", ""),
                         "total": _num(x.get("total"))} for x in r.get("facturas", [])],
                       columns=["fecha", "folio", "total"])
    mov = pd.DataFrame([{"fecha": fecha(x.get("fecha", "")), "referencia": x.get("referencia", ""),
                         "deposito": _num(x.get("deposito")), "retiro": _num(x.get("retiro"))}
                        for x in r.get("movimientos", [])], columns=["fecha", "referencia", "deposito", "retiro"])
    return fac, mov
