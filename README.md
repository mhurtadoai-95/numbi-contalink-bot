# Bot Numbi · Revisión de calidad contable en Contalink

Cada mes el bot:
1. Toma **tu cartera asignada** de `clientes.xlsx` (los 31 clientes de tu Plan de Cartera en el portal Numbi).
2. Entra a **Contalink con tu usuario de despacho** y, para cada RFC, revisa:
   - la **balanza de comprobación** del mes y la de los 3 meses anteriores,
   - el **libro diario**: todas las pólizas del mes con sus movimientos,
   - los **documentos no contabilizados**: facturas y movimientos bancarios pendientes.
3. Califica a cada cliente de 0 a 100, agrupa por contador y manda un Excel con formato Numbi por correo.

**Solo lee.** El bot abre pantallas y consulta reportes; nunca contabiliza, edita, borra ni timbra nada.

## 1. Instalación (una sola vez, en tu computadora)

1. Instala Python 3.10 o más reciente (en Windows, marca "Add Python to PATH").
2. Descomprime esta carpeta, por ejemplo en `Documentos/numbi-contalink-bot`.
3. Copia `.env.example` como `.env` y pon la contraseña de aplicación de Gmail (ver sección 3).
4. Prueba con datos de ejemplo: `revisar.bat --demo --sin-correo`.
   La primera vez instala todo (tarda unos minutos). El Excel queda en `reportes/`.

## 2. Iniciar sesión (una sola vez)

```
revisar.bat --login
```
Se abre un navegador del bot. Inicia sesión en Contalink y presiona ENTER en la ventana negra. La sesión queda guardada en la carpeta `sesion/` (no la compartas). Si algún día vence, el bot te avisa y repites este paso.

## 3. Correo

Con Gmail crea una **contraseña de aplicación**: Cuenta de Google → Seguridad → Verificación en 2 pasos → Contraseñas de aplicaciones. Pégala en `SMTP_PASSWORD` del `.env`.

## 4. Tu cartera: `clientes.xlsx`

> `clientes.xlsx` no se sube a GitHub (trae RFC de clientes). Guárdalo junto al bot en tu computadora; columnas: Cliente, RFC, Contador, Revisar.

Ya trae tus 31 clientes asignados. Llena la columna **Contador** de cada uno (vacío = "Sin asignar"). Si te asignan o quitan un cliente, agrega o borra el renglón, o pon `No` en la columna **Revisar**.

## 5. Uso

```
revisar.bat                          revisa el mes anterior y manda el correo
revisar.bat --mes 2026-11            un mes específico
revisar.bat --sin-correo             solo genera el Excel
revisar.bat --cliente "Amoblando"    solo un cliente (nombre o RFC), útil para probar
```

**Programarlo (Windows):** Programador de tareas → Crear tarea básica → Mensual (por ejemplo el día 12) → Iniciar programa `revisar.bat`. La computadora debe estar encendida.

## 6. Qué revisa

**Balanza**

| Regla | Gravedad |
|---|---|
| Balanza descuadrada | Alta · tope 60 pts |
| Sin movimientos en el mes (contabilidad atrasada) | Alta · 0 pts |
| Caja o bancos con saldo negativo | Alta · tope 69 pts |
| Cierre anual no aplicado | Alta · tope 69 pts |
| Bancos sin movimientos aunque hubo operaciones | Media |
| Saldo contrario a su naturaleza | Media (balance) / Baja (resultados) |
| IVA trasladado o acreditable > 16.5% de su base | Media |
| Cuentas transitorias o "por identificar" con saldo | Media |
| Impuestos del mes anterior sin pago registrado | Media |
| Sin ingresos cuando los meses previos sí tenían | Media |
| Variación > 50% en ingresos o gastos vs promedio de 3 meses | Baja |

**Pólizas y pendientes**

| Regla | Gravedad |
|---|---|
| Póliza descuadrada | Alta · tope 60 pts |
| Póliza en ceros o con un solo movimiento | Media |
| Póliza posiblemente duplicada (mismo tipo, folio e importe) | Media |
| Pólizas manuales sin descripción | Baja |
| Facturas sin contabilizar hasta el cierre del mes | Media; Alta si la más antigua tiene más de 60 días |
| Movimientos bancarios sin contabilizar | Media; Alta si el más antiguo tiene más de 60 días |

Calificación: 100 − 15 por alta − 6 por media − 2 por baja. Verde ≥ 85, Amarillo 70–84, Rojo < 70. Todo se ajusta en `numbi_bot/config.py`.

## 7. El tablero

Al terminar, el bot abre `reportes/Tablero_AAAA-MM.html` en tu navegador (también va adjunto en el correo). Tiene:
- tarjetas con el resumen del mes,
- calificación promedio por contador y su tendencia mes a mes,
- los errores más frecuentes por gravedad,
- la lista de clientes: da clic en uno para ver sus hallazgos y qué hacer.

Los filtros de arriba (contador, semáforo, búsqueda) cambian todo el tablero. Para que no se abra solo, usa `--no-abrir`.

## 8. El Excel

Hojas: **Resumen** (por cliente), **Por contador**, **Hallazgos** (cada error con qué hacer), **Pólizas** (cuántas y de qué tipo por cliente), **Tendencia** (evolución mensual por contador) y **No revisados** (RFC que no se encontraron en Contalink o que fallaron).
