"""Excel de revisión con formato Numbi."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

VERDE_NUMBI, AZUL, OSCURO, ALTERNO = "70D9A9", "003F59", "0F3D30", "EAF8F1"
FUENTE = "Poppins"
SEM = {"Verde": ("D7F5E6", "0F7A4B"), "Amarillo": ("FFF3CD", "8A6100"), "Rojo": ("FADBD8", "A3241A")}
SEV = {"ALTO": ("FADBD8", "A3241A"), "MEDIO": ("FFF3CD", "8A6100"), "BAJO": ("E8EEF7", "1F3864")}
linea = Side(style="thin", color="D9E2DF")


def _encabezado(ws, titulo, subtitulo):
    ws.sheet_view.showGridLines = False
    ws["A1"] = "numbi"
    ws["A1"].font = Font(name=FUENTE, bold=True, size=22, color=VERDE_NUMBI)
    ws["A2"] = titulo
    ws["A2"].font = Font(name=FUENTE, bold=True, size=14, color=AZUL)
    ws["A3"] = subtitulo
    ws["A3"].font = Font(name=FUENTE, size=10, color="5F6B68")
    ws.row_dimensions[1].height = 30


def _tabla(ws, df, fila=5, anchos=None, moneda=(), porcentaje=(), colores=None):
    for j, c in enumerate(df.columns, 1):
        cel = ws.cell(row=fila, column=j, value=c)
        cel.font = Font(name=FUENTE, bold=True, color="FFFFFF", size=10)
        cel.fill = PatternFill("solid", fgColor=AZUL)
        cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[fila].height = 44
    for i, row in enumerate(df.itertuples(index=False), fila + 1):
        for j, v in enumerate(row, 1):
            col = df.columns[j - 1]
            cel = ws.cell(row=i, column=j, value=None if pd.isna(v) else v)
            cel.font = Font(name=FUENTE, size=10)
            cel.border = Border(bottom=linea)
            cel.alignment = Alignment(vertical="top", wrap_text=True)
            if (i - fila) % 2 == 0:
                cel.fill = PatternFill("solid", fgColor=ALTERNO)
            if col in moneda:
                cel.number_format = '"$"#,##0.00;[Red]-"$"#,##0.00'
            if col in porcentaje:
                cel.number_format = "0.0%"
            if colores and col in colores and v in colores[col]:
                fondo, texto = colores[col][v]
                cel.fill = PatternFill("solid", fgColor=fondo)
                cel.font = Font(name=FUENTE, size=10, bold=True, color=texto)
                cel.alignment = Alignment(horizontal="center", vertical="top")
    for j, w in enumerate(anchos or [], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = ws.cell(row=fila + 1, column=1)
    if len(df):
        ws.auto_filter.ref = f"A{fila}:{get_column_letter(len(df.columns))}{fila + len(df)}"


def generar(ruta, periodo, resumen, contadores, hallazgos, polizas, errores, tendencia):
    wb = Workbook()
    sub = f"Periodo revisado: {periodo} · Fuente: Contalink · Numbi México"

    ws = wb.active
    ws.title = "Resumen"
    _encabezado(ws, "Revisión de calidad contable por cliente", sub)
    _tabla(ws, resumen, anchos=[34, 16, 18, 13, 11, 7, 8, 7, 10, 13, 13, 16, 16],
           moneda=("Ingresos del mes", "Costos y gastos"), colores={"Semáforo": SEM})

    ws = wb.create_sheet("Por contador")
    _encabezado(ws, "Calidad por contador", sub)
    _tabla(ws, contadores, anchos=[22, 10, 14, 12, 14, 8, 8, 8, 34], colores={"Semáforo": SEM})

    ws = wb.create_sheet("Hallazgos")
    _encabezado(ws, "Detalle de hallazgos", sub + " · Ordenados por gravedad")
    _tabla(ws, hallazgos, anchos=[30, 18, 10, 30, 30, 16, 52, 52],
           moneda=("Importe",), colores={"Severidad": SEV})

    ws = wb.create_sheet("Pólizas")
    _encabezado(ws, "Pólizas del mes por cliente", sub + " · Libro diario de Contalink")
    _tabla(ws, polizas, anchos=[34, 18, 10, 13, 16, 80], moneda=("Importe total",))

    if len(tendencia):
        ws = wb.create_sheet("Tendencia")
        _encabezado(ws, "Calificación promedio por contador y mes", "Se arma con todas las corridas guardadas en historial.csv")
        _tabla(ws, tendencia, anchos=[22] + [12] * (len(tendencia.columns) - 1))

    if len(errores):
        ws = wb.create_sheet("No revisados")
        _encabezado(ws, "Clientes que no se pudieron revisar", sub)
        _tabla(ws, errores, anchos=[34, 18, 70])

    wb.save(ruta)
    return ruta
