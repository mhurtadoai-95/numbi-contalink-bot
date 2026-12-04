"""Reglas de revisión de calidad sobre la balanza de comprobación de un mes."""
from dataclasses import dataclass, asdict

import pandas as pd

from . import config as C


@dataclass
class Hallazgo:
    severidad: str
    regla: str
    cuenta: str
    importe: float
    detalle: str

    def dict(self):
        d = asdict(self)
        d["accion"] = C.ACCION.get(self.regla, "")
        return d


def naturaleza(mayor: str):
    if mayor in C.NATURALEZA_EXCEPCIONES:
        return C.NATURALEZA_EXCEPCIONES[mayor]
    return C.NATURALEZA_GRUPO.get(mayor[:1]) if mayor else None


def _suma(df, mayores, campo):
    h = df[df.hoja & df.mayor.isin(mayores)]
    return float(h[campo].sum())


def _mov_resultados(df, prefijos):
    h = df[df.hoja & df.mayor.str[:1].isin(prefijos)]
    return float((h.debe - h.haber).sum())


def ingresos_mes(df):
    return -_mov_resultados(df[df.mayor.isin(C.INGRESOS)], ("4",))


def gastos_mes(df):
    return _mov_resultados(df, C.COSTOS_GASTOS_PREFIJOS)


def m(v):
    return f"${v:,.2f}"


def revisar(df: pd.DataFrame, anio: int, mes: int, historia: list) -> list:
    """df = balanza del mes; historia = balanzas de meses previos (más reciente primero)."""
    H = []
    hojas = df[df.hoja]
    MIN = C.IMPORTE_MINIMO

    # 1. Cuadre
    dif_mov = hojas.debe.sum() - hojas.haber.sum()
    dif_fin = hojas.fin.sum()
    if abs(dif_mov) > C.TOLERANCIA_CUADRE or abs(dif_fin) > C.TOLERANCIA_CUADRE:
        H.append(Hallazgo("ALTO", "Balanza descuadrada", "", round(max(abs(dif_mov), abs(dif_fin)), 2),
                          f"Movimientos debe-haber: {m(dif_mov)}; saldos finales: {m(dif_fin)}"))

    # 2. Sin movimientos
    if hojas.debe.sum() + hojas.haber.sum() == 0:
        H.append(Hallazgo("ALTO", "Sin movimientos en el mes", "", 0.0,
                          "La balanza del mes no tiene ningún cargo ni abono."))
        return H  # lo demás no tiene sentido sin movimientos

    # 3 y 4. Saldos contrarios a su naturaleza
    for _, r in hojas.iterrows():
        nat = naturaleza(r.mayor)
        if not nat or abs(r.fin) < MIN:
            continue
        contrario = (nat == "D" and r.fin < 0) or (nat == "A" and r.fin > 0)
        if not contrario:
            continue
        tipo = "deudor" if r.fin > 0 else "acreedor"
        if r.mayor in C.CAJA_BANCOS:
            H.append(Hallazgo("ALTO", "Caja o bancos en negativo", f"{r.numero} {r.cuenta}", round(r.fin, 2),
                              f"Saldo {tipo} de {m(abs(r.fin))} en una cuenta de efectivo."))
        else:
            sev = "MEDIO" if r.mayor[:1] in "123" else "BAJO"
            H.append(Hallazgo(sev, "Saldo contrario a su naturaleza", f"{r.numero} {r.cuenta}", round(r.fin, 2),
                              f"Cuenta de naturaleza {'deudora' if nat == 'D' else 'acreedora'} con saldo {tipo} de {m(abs(r.fin))}."))

    # 5 y 6. Proporción de IVA
    ing, gas = ingresos_mes(df), gastos_mes(df)
    iva_t = -(_suma(df, C.IVA_TRASLADADO, "debe") - _suma(df, C.IVA_TRASLADADO, "haber"))
    iva_a = _suma(df, C.IVA_ACREDITABLE, "debe") - _suma(df, C.IVA_ACREDITABLE, "haber")
    if ing > MIN and iva_t / ing > C.IVA_MAX:
        H.append(Hallazgo("MEDIO", "IVA trasladado fuera de proporción", "208/209", round(iva_t, 2),
                          f"IVA trasladado {m(iva_t)} = {iva_t/ing:.1%} de ingresos {m(ing)}."))
    if ing <= MIN and iva_t > MIN:
        H.append(Hallazgo("MEDIO", "IVA trasladado fuera de proporción", "208/209", round(iva_t, 2),
                          f"Hay IVA trasladado {m(iva_t)} sin ingresos registrados en el mes."))
    if gas > MIN and iva_a / gas > C.IVA_MAX:
        H.append(Hallazgo("MEDIO", "IVA acreditable fuera de proporción", "118/119", round(iva_a, 2),
                          f"IVA acreditable {m(iva_a)} = {iva_a/gas:.1%} de costos y gastos {m(gas)}."))

    # 7. Cuentas transitorias
    for _, r in hojas.iterrows():
        nombre = r.cuenta.lower()
        if abs(r.fin) >= MIN and any(k in nombre for k in C.CUENTAS_TRANSITORIAS):
            H.append(Hallazgo("MEDIO", "Cuenta transitoria con saldo", f"{r.numero} {r.cuenta}", round(r.fin, 2),
                              f"Saldo de {m(abs(r.fin))} pendiente de reclasificar."))

    # 8 y 9. Comparación con meses previos
    if historia:
        ing_prev = [ingresos_mes(h) for h in historia]
        gas_prev = [gastos_mes(h) for h in historia]
        prom_i, prom_g = sum(ing_prev) / len(ing_prev), sum(gas_prev) / len(gas_prev)
        if ing <= MIN and prom_i > MIN:
            H.append(Hallazgo("MEDIO", "Sin ingresos este mes", "401", 0.0,
                              f"Promedio de los {len(historia)} meses previos: {m(prom_i)}."))
        elif prom_i > MIN and abs(ing / prom_i - 1) > C.VARIACION_MAX:
            H.append(Hallazgo("BAJO", "Variación fuerte vs meses previos", "Ingresos", round(ing, 2),
                              f"Ingresos {m(ing)} vs promedio {m(prom_i)} ({ing/prom_i-1:+.0%})."))
        if prom_g > MIN and abs(gas / prom_g - 1) > C.VARIACION_MAX:
            H.append(Hallazgo("BAJO", "Variación fuerte vs meses previos", "Costos y gastos", round(gas, 2),
                              f"Costos y gastos {m(gas)} vs promedio {m(prom_g)} ({gas/prom_g-1:+.0%})."))

    # 10. Cierre anual
    if mes == 1:
        res = hojas[hojas.mayor.str[:1].isin(["4", "5", "6", "7"])]
        arrastre = res.ini.abs().sum()
        if arrastre > MIN:
            H.append(Hallazgo("ALTO", "Cierre anual no aplicado", "4xx-7xx", round(arrastre, 2),
                              f"Las cuentas de resultados iniciaron enero con {m(arrastre)} de saldo."))

    # 11. Impuestos del mes anterior sin pago
    imp = hojas[hojas.mayor.isin(C.IMPUESTOS_POR_PAGAR)]
    for _, r in imp.iterrows():
        pendiente = -r.ini  # acreedor positivo
        if pendiente >= MIN and r.debe < 0.5 * pendiente:
            H.append(Hallazgo("MEDIO", "Impuestos del mes anterior sin pago", f"{r.numero} {r.cuenta}", round(pendiente, 2),
                              f"Saldo inicial {m(pendiente)} y solo {m(r.debe)} pagado en el mes."))
    return H


def calificar(hallazgos: list) -> tuple:
    pts = max(0, 100 - sum(C.PUNTOS[h.severidad] for h in hallazgos))
    for h in hallazgos:  # errores que por sí solos dejan al cliente en rojo
        if h.regla in C.TOPE_CALIFICACION:
            pts = min(pts, C.TOPE_CALIFICACION[h.regla])
    semaforo = next(s for lim, s in C.SEMAFORO if pts >= lim)
    return pts, semaforo


def bancos_sin_movimiento(df):
    """Hay operaciones en el mes pero bancos/caja no se movieron: no se registraron cobros ni pagos."""
    hojas = df[df.hoja]
    ban = hojas[hojas.mayor.isin(C.CAJA_BANCOS)]
    ops = hojas.debe.sum()
    if len(ban) and ops > C.IMPORTE_MINIMO and (ban.debe.sum() + ban.haber.sum()) == 0:
        return [Hallazgo("MEDIO", "Bancos sin movimientos", "101/102", 0.0,
                         f"Hubo {m(ops)} de cargos en el mes pero ningún cobro o pago en caja/bancos.")]
    return []


def revisar_polizas(pol, fac, mov, anio, mes) -> list:
    """pol = pólizas del mes; fac/mov = facturas y movimientos bancarios sin contabilizar."""
    from datetime import date
    import calendar
    H = []
    fin_mes = date(anio, mes, calendar.monthrange(anio, mes)[1])

    if len(pol):
        dif = (pol.debe - pol.haber).abs()
        for _, p in pol[dif > C.TOLERANCIA_CUADRE].iterrows():
            H.append(Hallazgo("ALTO", "Póliza descuadrada", f"{p.tipo} {p.folio}", round(p.debe - p.haber, 2),
                              f"{p.fecha:%d/%m/%Y} · Debe {m(p.debe)} vs Haber {m(p.haber)}."))
        for _, p in pol[(pol.debe < 0.01) | (pol.lineas < 2)].iterrows():
            H.append(Hallazgo("MEDIO", "Póliza en ceros o incompleta", f"{p.tipo} {p.folio}", round(p.debe, 2),
                              f"{p.fecha:%d/%m/%Y} · {p.lineas} movimiento(s), importe {m(p.debe)}."))
        clave = pol.assign(k=pol.tipo + "|" + pol.folio.astype(str) + "|" + pol.debe.round(2).astype(str))
        clave = clave[clave.folio.astype(str).str.strip() != ""]
        for k, g in clave.groupby("k"):
            if len(g) > 1:
                p = g.iloc[0]
                H.append(Hallazgo("MEDIO", "Póliza posiblemente duplicada", f"{p.tipo} {p.folio}", round(p.debe, 2),
                                  f"{len(g)} pólizas con mismo tipo, folio e importe ({m(p.debe)})."))
        manual = pol[~pol.origen.str.lower().isin(["factura"])]
        sin_desc = manual[manual.descripcion.str.lower().str.strip().isin(C.DESCRIPCIONES_GENERICAS)]
        if len(sin_desc):
            H.append(Hallazgo("BAJO", "Póliza manual sin descripción", "", round(sin_desc.debe.sum(), 2),
                              f"{len(sin_desc)} póliza(s) manuales sin descripción útil."))

    for df, regla, col, quien in ((fac, "Facturas sin contabilizar", "total", "factura(s)"),
                                  (mov, "Movimientos bancarios sin contabilizar", None, "movimiento(s)")):
        if df is None or not len(df):
            continue
        d = df[df.fecha.notna() & (df.fecha <= fin_mes)]
        if not len(d):
            continue
        imp = d[col].sum() if col else (d.deposito + d.retiro).sum()
        dias = (fin_mes - d.fecha.min()).days
        sev = "ALTO" if dias > C.DIAS_ATRASO_ALTO else "MEDIO"
        H.append(Hallazgo(sev, regla, "", round(imp, 2),
                          f"{len(d)} {quien} hasta el cierre del mes por {m(imp)}; la más antigua del {d.fecha.min():%d/%m/%Y}."))
    return H
