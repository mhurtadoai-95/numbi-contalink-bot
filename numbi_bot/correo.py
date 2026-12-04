"""Correo HTML con formato Numbi y el Excel adjunto (SMTP, por ejemplo Gmail con contraseña de aplicación)."""
import html
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

SEMC = {"Verde": "#0F7A4B", "Amarillo": "#8A6100", "Rojo": "#A3241A"}
SEVC = {"ALTO": "#A3241A", "MEDIO": "#8A6100", "BAJO": "#1F3864"}
F = "font-family:Poppins,Arial,sans-serif;"


def _tabla(df, color_col=None, colores=None):
    th = "".join(f'<th style="{F}background:#003F59;color:#fff;padding:8px 10px;font-size:12px;text-align:left">{html.escape(str(c))}</th>' for c in df.columns)
    filas = []
    for i, r in enumerate(df.itertuples(index=False)):
        bg = "#EAF8F1" if i % 2 else "#ffffff"
        tds = []
        for c, v in zip(df.columns, r):
            txt = f"${v:,.2f}" if isinstance(v, float) and c in ("Importe",) else html.escape(str(v))
            estilo = f"{F}padding:7px 10px;font-size:12px;border-bottom:1px solid #D9E2DF;"
            if c == color_col and v in colores:
                estilo += f"color:{colores[v]};font-weight:bold;"
            tds.append(f'<td style="{estilo}">{txt}</td>')
        filas.append(f'<tr style="background:{bg}">{"".join(tds)}</tr>')
    return f'<table cellspacing="0" style="border-collapse:collapse;width:100%">{"<tr>" + th + "</tr>"}{"".join(filas)}</table>'


def armar_html(periodo, kpis, contadores, top_altos, errores):
    tarjetas = "".join(
        f'<td style="background:#0F3D30;color:#fff;padding:14px 16px;border-radius:8px;{F}">'
        f'<div style="font-size:11px;color:#70D9A9">{html.escape(k)}</div>'
        f'<div style="font-size:22px;font-weight:bold">{html.escape(str(v))}</div></td><td style="width:8px"></td>'
        for k, v in kpis.items())
    cont = _tabla(contadores[["Contador", "Clientes", "Calificación promedio", "Semáforo", "Altos", "Medios", "Peor cliente"]],
                  "Semáforo", SEMC)
    altos = (_tabla(top_altos, "Severidad", SEVC) if len(top_altos)
             else f'<p style="{F}font-size:13px">Sin hallazgos de gravedad alta. 🎉</p>')
    err = ""
    if len(errores):
        err = (f'<h3 style="{F}color:#003F59;font-size:15px">No se pudieron revisar ({len(errores)})</h3>' + _tabla(errores))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>
<div style="max-width:760px;margin:auto;{F}color:#1d2b28">
<div style="font-size:28px;font-weight:bold;color:#70D9A9">numbi</div>
<h2 style="{F}color:#003F59;margin:4px 0 2px">Revisión de calidad contable · {html.escape(periodo)}</h2>
<p style="font-size:12px;color:#5F6B68;margin-top:0">Revisión automática de balanzas, pólizas y documentos pendientes en Contalink. Adjuntos: el tablero interactivo (ábrelo en tu navegador) y el Excel con el detalle.</p>
<table style="margin:14px 0"><tr>{tarjetas}</tr></table>
<h3 style="{F}color:#003F59;font-size:15px">Por contador</h3>{cont}
<h3 style="{F}color:#003F59;font-size:15px">Hallazgos de gravedad alta</h3>{altos}
{err}
<p style="font-size:11px;color:#5F6B68;margin-top:24px;border-top:1px solid #D9E2DF;padding-top:10px">
Numbi México, S.A.P.I. de C.V. · Numbi Contadores</p></div></body></html>"""


def enviar(asunto, cuerpo_html, adjuntos):
    host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    puerto = int(os.getenv("SMTP_PORT", "465"))
    usuario, clave = os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD")
    para = [x.strip() for x in os.getenv("EMAIL_TO", usuario or "").split(",") if x.strip()]
    if not (usuario and clave and para):
        raise RuntimeError("Faltan SMTP_USER, SMTP_PASSWORD o EMAIL_TO en el archivo .env")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = asunto, usuario, ", ".join(para)
    msg.set_content("Tu cliente de correo no muestra HTML. Revisa el Excel adjunto.")
    msg.add_alternative(cuerpo_html, subtype="html")
    for a in adjuntos:
        a = Path(a)
        tipo = ("text", "html") if a.suffix == ".html" else ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        msg.add_attachment(a.read_bytes(), maintype=tipo[0], subtype=tipo[1], filename=a.name)
    with smtplib.SMTP_SSL(host, puerto) as s:
        s.login(usuario, clave)
        s.send_message(msg)
    return para
