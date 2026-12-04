"""Configuración del bot. Ajusta aquí umbrales y reglas sin tocar el resto del código."""
import calendar
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CLIENTES_XLSX = BASE / "clientes.xlsx"        # tu cartera asignada y el contador de cada cliente
SALIDA_DIR = BASE / "reportes"
HISTORIAL_CSV = BASE / "reportes" / "historial.csv"
SESION_DIR = BASE / "sesion"                  # sesión guardada del navegador (no compartir)

# --- Sitios ---
CONTALINK_WEB = "https://app.contalink.com"
PAUSA_ENTRE_LLAMADAS = 0.4      # segundos entre consultas, para no saturar Contalink
MESES_HISTORIA = 3              # meses previos que se bajan para comparar variaciones
MAX_PAGINAS_POLIZAS = 60        # 50 pólizas por página


def fechas_mes(anio: int, mes: int):
    """Formato que usa Contalink en pantalla: dd/mm/aaaa."""
    ultimo = calendar.monthrange(anio, mes)[1]
    return date(anio, mes, 1).strftime("%d/%m/%Y"), date(anio, mes, ultimo).strftime("%d/%m/%Y")


# --- Calificación ---
PUNTOS = {"ALTO": 15, "MEDIO": 6, "BAJO": 2}
SEMAFORO = [(85, "Verde"), (70, "Amarillo"), (0, "Rojo")]
# Calificación máxima posible cuando aparece una de estas reglas
TOPE_CALIFICACION = {"Sin movimientos en el mes": 0, "Balanza descuadrada": 60, "Póliza descuadrada": 60,
                     "Caja o bancos en negativo": 69, "Cierre anual no aplicado": 69}

# --- Umbrales ---
TOLERANCIA_CUADRE = 1.00        # pesos de diferencia aceptada entre debe y haber
IMPORTE_MINIMO = 100.00         # no reportar saldos menores a esto (centavos, redondeos)
IVA_MAX = 0.165                 # IVA/base mayor a 16.5% es sospechoso
VARIACION_MAX = 0.50            # 50% arriba o abajo del promedio de los meses previos
DIAS_ATRASO_ALTO = 60           # documento sin contabilizar con más de estos días = gravedad alta

# --- Catálogo (código agrupador SAT: los 3 primeros dígitos) ---
NATURALEZA_GRUPO = {"1": "D", "2": "A", "3": "A", "4": "A", "5": "D", "6": "D", "7": "D", "8": None}
NATURALEZA_EXCEPCIONES = {
    "171": "A",  # Depreciación acumulada de activo fijo
    "172": "A",  # Pérdida por deterioro de activo fijo
    "183": "A",  # Amortización acumulada de activo diferido
    "304": None, # Resultado de ejercicios anteriores (puede ser pérdida)
    "305": None, # Resultado del ejercicio
    "402": "D",  # Devoluciones, descuentos y bonificaciones sobre ingresos
    "503": "A",  # Devoluciones, descuentos y bonificaciones sobre compras
    "702": "A",  # Productos financieros
    "704": "A",  # Otros productos
}
CAJA_BANCOS = {"101", "102"}
IVA_TRASLADADO = {"208", "209"}
IVA_ACREDITABLE = {"118", "119"}
IMPUESTOS_POR_PAGAR = {"213", "216"}
INGRESOS = {"401"}
COSTOS_GASTOS_PREFIJOS = ("5", "6")
CUENTAS_TRANSITORIAS = ["por identificar", "transitoria", "puente", "por aplicar", "suspenso", "pendiente de identificar"]
DESCRIPCIONES_GENERICAS = {"", "poliza", "póliza", "diario", "ajuste", "varios", "x", "-", "."}

ACCION = {
    "Balanza descuadrada": "Revisar pólizas descuadradas o capturadas a medias en el periodo.",
    "Sin movimientos en el mes": "Confirmar si la contabilidad del mes ya se registró; posible atraso.",
    "Caja o bancos en negativo": "Conciliar contra el estado de cuenta; faltan depósitos o hay pagos duplicados.",
    "Saldo contrario a su naturaleza": "Revisar la subcuenta: anticipos sin reclasificar, pagos duplicados o cuentas mal usadas.",
    "IVA trasladado fuera de proporción": "Comparar IVA cobrado contra ingresos del mes; revisar tasas y cuentas usadas.",
    "IVA acreditable fuera de proporción": "Comparar IVA acreditable contra gastos; puede haber IVA de gastos no deducibles o mal clasificado.",
    "Cuenta transitoria con saldo": "Identificar y reclasificar los movimientos antes del cierre.",
    "Sin ingresos este mes": "Validar con el cliente si no facturó o si faltan pólizas de ingresos.",
    "Variación fuerte vs meses previos": "Explicar la variación (estacionalidad, nuevo contrato) o corregir el registro.",
    "Cierre anual no aplicado": "Hacer la póliza de cierre del ejercicio anterior.",
    "Impuestos del mes anterior sin pago": "Verificar si se pagaron impuestos/retenciones y registrar el pago.",
    "Bancos sin movimientos": "Cargar y conciliar el estado de cuenta del mes (cobros y pagos).",
    "Póliza descuadrada": "Abrir la póliza y corregir el movimiento faltante.",
    "Póliza en ceros o incompleta": "Revisar la póliza: no tiene importe o le falta una contrapartida.",
    "Póliza posiblemente duplicada": "Comparar las pólizas; si es duplicado, eliminar una.",
    "Póliza manual sin descripción": "Agregar una descripción que explique el registro.",
    "Facturas sin contabilizar": "Contabilizar las facturas pendientes del periodo.",
    "Movimientos bancarios sin contabilizar": "Contabilizar o conciliar los movimientos bancarios pendientes.",
}
