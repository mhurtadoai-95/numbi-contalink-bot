"""Orquestador: lee tu cartera (clientes.xlsx), revisa cada cliente en Contalink, arma el Excel y manda el correo."""
import argparse
from datetime import date, datetime

import pandas as pd
from dotenv import load_dotenv

from . import config as C
from . import contalink, correo, demo, reglas, reporte_excel, tablero

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
ORDEN_SEV = {"ALTO": 0, "MEDIO": 1, "BAJO": 2}


def mes_anterior(anio, mes, k=1):
    t = anio * 12 + (mes - 1) - k
    return t // 12, t % 12 + 1


def cartera(es_demo):
    """Tu cartera asignada: clientes.xlsx (copiada del Plan de Cartera del portal, filtro Marco Hurtado)."""
    if es_demo:
        return [{"cliente": c, "rfc": r, "contador": k, "_err": e} for c, r, k, e in demo.CLIENTES_DEMO]
    from .navegador import limpiar_rfc
    if not C.CLIENTES_XLSX.exists():
        raise SystemExit("No encuentro clientes.xlsx con tu cartera.")
    df = pd.read_excel(C.CLIENTES_XLSX, dtype=str).fillna("")
    if "Revisar" in df.columns:
        df = df[df["Revisar"].str.strip().str.lower().isin(["sí", "si", "s", "x", "1"])]
    return [{"cliente": r["Cliente"].strip(), "rfc": limpiar_rfc(r["RFC"]),
             "contador": r.get("Contador", "").strip() or "Sin asignar"} for _, r in df.iterrows()]


def emparejar(rfc, rfcs_contalink):
    """El portal a veces trae el RFC incompleto o con guiones; busca el equivalente en Contalink."""
    if not rfcs_contalink or rfc in rfcs_contalink:
        return rfc
    cand = [r for r in rfcs_contalink if r.startswith(rfc) or rfc.startswith(r)]
    return cand[0] if len(cand) == 1 else rfc


def revisar_cliente(nav, cli, anio, mes, es_demo):
    if es_demo:
        e = cli["_err"]
        bal, hist = demo.balanza(e, anio, mes), demo.historia(e, anio, mes, C.MESES_HISTORIA)
        pol = demo.polizas(e, anio, mes)
        fac, mov = demo.no_contabilizados(e)
        return bal, hist, pol, fac, mov, []
    avisos = []
    rfc = cli["rfc"]
    bal = contalink.balanza(nav.balanza(rfc, anio, mes))
    hist = []
    for k in range(1, C.MESES_HISTORIA + 1):
        try:
            hist.append(contalink.balanza(nav.balanza(rfc, *mes_anterior(anio, mes, k))))
        except Exception:
            pass
    pol = contalink.polizas([])
    fac = mov = None
    try:
        nav.activar_empresa(rfc)
        fac, mov = contalink.no_contabilizados(nav.no_contabilizados(rfc))
        pol = contalink.polizas(nav.polizas(anio, mes)["polizas"])
    except Exception as e:
        if e.__class__.__name__ == "SesionExpirada":
            raise
        avisos.append(f"No se revisaron pólizas ni pendientes: {e}")
    return bal, hist, pol, fac, mov, avisos


def correr(anio, mes, es_demo=False, mandar=True, solo=None, abrir=True):
    load_dotenv(C.BASE / ".env")
    C.SALIDA_DIR.mkdir(exist_ok=True)
    periodo = f"{MESES[mes - 1].capitalize()} {anio}"

    nav = None
    if not es_demo:
        from .navegador import Navegador
        nav = Navegador(visible=False)
    try:
        lista = cartera(es_demo)
        if solo:
            lista = [c for c in lista if solo.lower() in c["cliente"].lower() or solo.upper() == c["rfc"]]
        rfcs_cl = set() if es_demo else nav.entrar_contalink()
        print(f"Cartera: {len(lista)} clientes activos · periodo {periodo}\n")

        res, hall, errs, pols = [], [], [], []
        for cli in lista:
            cli["rfc"] = emparejar(cli["rfc"], rfcs_cl)
            print(f"→ {cli['cliente'][:45]:45} ", end="", flush=True)
            try:
                bal, hist, pol, fac, mov, avisos = revisar_cliente(nav, cli, anio, mes, es_demo)
            except Exception as e:
                if e.__class__.__name__ == "SesionExpirada":
                    raise
                print("NO REVISADO")
                errs.append({"Cliente": cli["cliente"], "RFC": cli["rfc"], "Motivo": str(e)})
                continue
            hs = reglas.revisar(bal, anio, mes, hist) + reglas.bancos_sin_movimiento(bal) \
                + reglas.revisar_polizas(pol, fac, mov, anio, mes)
            pts, sem = reglas.calificar(hs)
            print(f"{pts:3d} pts · {len(pol)} pólizas · {len(hs)} hallazgos")
            for a in avisos:
                errs.append({"Cliente": cli["cliente"], "RFC": cli["rfc"], "Motivo": a})
            n = lambda s: sum(h.severidad == s for h in hs)
            res.append({"Cliente": cli["cliente"], "RFC": cli["rfc"], "Contador": cli["contador"],
                        "Calificación": pts, "Semáforo": sem, "Altos": n("ALTO"), "Medios": n("MEDIO"), "Bajos": n("BAJO"),
                        "Pólizas del mes": len(pol),
                        "Facturas sin contabilizar": 0 if fac is None else len(fac),
                        "Movs. banco sin contabilizar": 0 if mov is None else len(mov),
                        "Ingresos del mes": round(reglas.ingresos_mes(bal), 2),
                        "Costos y gastos": round(reglas.gastos_mes(bal), 2)})
            tipos = pol.groupby("tipo").size().to_dict() if len(pol) else {}
            pols.append({"Cliente": cli["cliente"], "Contador": cli["contador"], "Pólizas": len(pol),
                         "Descuadradas": int(((pol.debe - pol.haber).abs() > C.TOLERANCIA_CUADRE).sum()) if len(pol) else 0,
                         "Importe total": round(float(pol.debe.sum()), 2) if len(pol) else 0.0,
                         "Por tipo": ", ".join(f"{k}: {v}" for k, v in sorted(tipos.items(), key=lambda x: -x[1]))})
            for h in hs:
                d = h.dict()
                hall.append({"Cliente": cli["cliente"], "Contador": cli["contador"], "Severidad": d["severidad"],
                             "Regla": d["regla"], "Cuenta / póliza": d["cuenta"], "Importe": d["importe"],
                             "Detalle": d["detalle"], "Qué hacer": d["accion"]})
    finally:
        if nav:
            nav.cerrar()

    resumen = pd.DataFrame(res)
    if len(resumen):
        resumen = resumen.sort_values("Calificación")
    hallazgos = pd.DataFrame(hall, columns=["Cliente", "Contador", "Severidad", "Regla", "Cuenta / póliza",
                                            "Importe", "Detalle", "Qué hacer"])
    hallazgos = hallazgos.sort_values(["Severidad", "Cliente"],
                                      key=lambda s: s.map(ORDEN_SEV) if s.name == "Severidad" else s)
    errores = pd.DataFrame(errs, columns=["Cliente", "RFC", "Motivo"])
    polizas = pd.DataFrame(pols)

    filas = []
    for k, g in (resumen.groupby("Contador") if len(resumen) else []):
        prom = round(g["Calificación"].mean(), 1)
        peor = g.sort_values("Calificación").iloc[0]
        filas.append({"Contador": k, "Clientes": len(g), "Calificación promedio": prom,
                      "Peor calificación": int(peor["Calificación"]),
                      "Semáforo": next(s for lim, s in C.SEMAFORO if prom >= lim),
                      "Altos": int(g["Altos"].sum()), "Medios": int(g["Medios"].sum()), "Bajos": int(g["Bajos"].sum()),
                      "Peor cliente": f"{peor['Cliente']} ({int(peor['Calificación'])})"})
    contadores = pd.DataFrame(filas, columns=["Contador", "Clientes", "Calificación promedio", "Peor calificación",
                                              "Semáforo", "Altos", "Medios", "Bajos", "Peor cliente"])
    contadores = contadores.sort_values("Calificación promedio")

    tendencia = pd.DataFrame()
    hist = None
    if es_demo:
        hist = demo.historial(resumen, anio, mes)
    if not es_demo and len(resumen):
        nuevo = resumen[["Cliente", "Contador", "Calificación"]].assign(
            Periodo=f"{anio}-{mes:02d}", Corrida=datetime.now().strftime("%Y-%m-%d %H:%M"))
        hist = pd.concat([pd.read_csv(C.HISTORIAL_CSV), nuevo]) if C.HISTORIAL_CSV.exists() else nuevo
        hist = hist.drop_duplicates(["Periodo", "Cliente"], keep="last")
        hist.to_csv(C.HISTORIAL_CSV, index=False)
        tendencia = hist.pivot_table(index="Contador", columns="Periodo", values="Calificación",
                                     aggfunc="mean").round(1).reset_index()

    sufijo = "_DEMO" if es_demo else ""
    ruta = C.SALIDA_DIR / f"Revision_Contalink_{anio}-{mes:02d}{sufijo}.xlsx"
    reporte_excel.generar(ruta, periodo, resumen, contadores, hallazgos, polizas, errores, tendencia)

    kpis = {"Clientes revisados": len(resumen),
            "Calificación promedio": f"{resumen['Calificación'].mean():.0f}" if len(resumen) else "–",
            "Hallazgos altos": int(resumen["Altos"].sum()) if len(resumen) else 0,
            "En rojo": int((resumen["Semáforo"] == "Rojo").sum()) if len(resumen) else 0}
    top = hallazgos[hallazgos["Severidad"] == "ALTO"][["Cliente", "Contador", "Severidad", "Regla", "Detalle"]].head(20)
    cuerpo = correo.armar_html(periodo, kpis, contadores, top, errores)
    (C.SALIDA_DIR / f"Correo_{anio}-{mes:02d}{sufijo}.html").write_text(cuerpo, encoding="utf-8")
    ruta_tab = C.SALIDA_DIR / f"Tablero_{anio}-{mes:02d}{sufijo}.html"
    tablero.generar(ruta_tab, periodo, resumen, hallazgos, errores, hist, demo=es_demo)
    print(f"\nExcel:   {ruta}\nTablero: {ruta_tab}")
    if abrir:
        import webbrowser
        webbrowser.open(ruta_tab.resolve().as_uri())

    if mandar:
        asunto = f"Revisión de calidad contable · {periodo}" + (" (DEMO)" if es_demo else "")
        para = correo.enviar(asunto, cuerpo, [ruta, ruta_tab])
        print(f"Correo enviado a: {', '.join(para)}")
    return ruta


def cli():
    ap = argparse.ArgumentParser(description="Bot Numbi de revisión de contabilidad en Contalink")
    ap.add_argument("--login", action="store_true", help="Abre el navegador para iniciar sesión (primera vez)")
    ap.add_argument("--mes", help="Periodo a revisar AAAA-MM (por omisión, el mes anterior)")
    ap.add_argument("--demo", action="store_true", help="Usa datos de ejemplo, sin Contalink")
    ap.add_argument("--sin-correo", action="store_true", help="Solo genera el Excel")
    ap.add_argument("--no-abrir", action="store_true", help="No abrir el tablero al terminar")
    ap.add_argument("--cliente", help="Revisar solo un cliente (parte del nombre o RFC)")
    a = ap.parse_args()
    if a.login:
        from .navegador import Navegador
        nav = Navegador(visible=True)
        try:
            nav.login_interactivo()
        finally:
            nav.cerrar()
        return
    if a.mes:
        anio, mes = map(int, a.mes.split("-"))
    else:
        hoy = date.today()
        anio, mes = mes_anterior(hoy.year, hoy.month)
    try:
        correr(anio, mes, es_demo=a.demo, mandar=not a.sin_correo, solo=a.cliente, abrir=not a.no_abrir)
    except Exception as e:
        if e.__class__.__name__ == "SesionExpirada":
            raise SystemExit(f"\n{e}")
        raise
