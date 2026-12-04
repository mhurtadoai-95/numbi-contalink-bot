"""Entra a Contalink con tu propia sesión (navegador guardado) y lee datos.

Todo es de SOLO LECTURA: el bot únicamente abre páginas y consulta reportes.
Nunca da clic en botones que creen, contabilicen, borren o timbren nada.

Primera vez:  revisar.bat --login   (abre el navegador; inicias sesión en Contalink)
Después:      el bot reutiliza esa sesión guardada en la carpeta sesion/.
"""
import re
import time

from . import config as C

# ---------- JavaScript que corre dentro de la página (lectura) ----------

JS_BALANZA = """
async ({rfc, ini, fin}) => {
  const u = `/api/v3/cuenta_contables/balanza_aggregate_accounting/${rfc}?start_date=${encodeURIComponent(ini)}`
          + `&end_date=${encodeURIComponent(fin)}&rfc=${rfc}&periodo_13=false&cuentas_orden=false`;
  const r = await fetch(u, {credentials: 'include', headers: {Accept: 'application/json'}});
  let data = null; try { data = await r.json(); } catch (e) {}
  return {status: r.status, data};
}
"""

JS_POLIZAS = """
async ({ini, fin, maxPaginas}) => {
  const num = s => parseFloat(String(s || '').replace(/[$,\\s]/g, '')) || 0;
  const base = `/libro_diario?beginning_date=${encodeURIComponent(ini)}&ending_date=${encodeURIComponent(fin)}`
             + `&classify=all&type=all&poliza_folio=&grouped=true`;
  const polizas = [], vistos = new Set(); let empresa = '';
  for (let p = 1; p <= maxPaginas; p++) {
    const r = await fetch(base + (p > 1 ? `&page=${p}` : ''), {credentials: 'include'});
    const d = new DOMParser().parseFromString(await r.text(), 'text/html');
    if (p === 1) empresa = (d.title || '').replace(/^ContaLink\\s*\\|?\\s*/, '').trim();
    const filas = [...d.querySelectorAll('#invoices-grid-table-polizas tr[data-folio]')];
    let nuevas = 0;
    for (const tr of filas) {
      const id = tr.dataset.manual_policy_id || (tr.dataset.folio + tr.cells[2].textContent);
      if (vistos.has(id)) continue; vistos.add(id); nuevas++;
      const c = [...tr.cells].map(x => x.textContent.trim());
      const tipo = ((tr.querySelector('.modal-header') || {}).textContent || '')
                     .replace(/[×\\s]+/g, ' ').replace(/^ ?Pólizas - /, '').trim();
      const movs = [...tr.querySelectorAll('.view-policies-table tr')].slice(1)
        .map(m => [...m.cells].map(x => x.textContent.trim()))
        .filter(m => m.length >= 3 && m[0])
        .map(m => ({cuenta: m[0].split('~')[0].trim(), nombre: (m[0].split('~')[1] || '').trim(),
                    debe: num(m[1]), haber: num(m[2])}));
      polizas.push({id, fecha: c[2], folio: tr.dataset.folio || '', origen: tr.dataset.type || '',
                    tipo, descripcion: tr.dataset.description || c[3], debe: num(c[4]), haber: num(c[5]), movs});
    }
    if (filas.length < 50 || nuevas === 0) break;
  }
  return {empresa, polizas};
}
"""

JS_NO_CONTABILIZADOS = """
async ({rfc}) => {
  const esperar = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 40 && !(window.jQuery && jQuery.fn.dataTable && jQuery.fn.dataTable.tables().length >= 2); i++) await esperar(500);
  if (!(window.jQuery && jQuery.fn.dataTable)) return {error: 'No cargó la tabla de documentos no contabilizados'};
  const out = {ajax: [], facturas: [], movimientos: []};
  for (const [id, campo] of [['invoices_table', 'facturas'], ['status_accounts_table', 'movimientos']]) {
    const dt = jQuery('#' + id).DataTable();
    const s = dt.settings()[0];
    out.ajax.push(s.sAjaxSource || (typeof s.ajax === 'string' ? s.ajax : (s.ajax && s.ajax.url)) || '');
    await Promise.race([new Promise(ok => { dt.one('draw', ok); dt.page.len(5000).draw(); }), esperar(30000)]);
    out[campo] = dt.rows().data().toArray().map(x => {
      const o = {}; for (const k in x) if (!k.startsWith('DT_')) o[k] = String(x[k]).replace(/<[^>]+>/g, '').trim();
      return o;
    });
  }
  out.rfc_ok = out.ajax.every(a => a.toUpperCase().includes(rfc.toUpperCase()));
  return out;
}
"""

def limpiar_rfc(rfc: str) -> str:
    return re.sub(r"[^A-Z0-9&Ñ]", "", (rfc or "").upper())


class SesionExpirada(Exception):
    pass


class Navegador:
    def __init__(self, visible=False):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self.ctx = self._pw.chromium.launch_persistent_context(
            str(C.SESION_DIR), headless=not visible, accept_downloads=False,
            viewport={"width": 1366, "height": 850}, locale="es-MX")
        self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        self.page.set_default_timeout(60000)

    def cerrar(self):
        try:
            self.ctx.close()
        finally:
            self._pw.stop()

    # ---- sesión ----
    def login_interactivo(self):
        p = self.page
        p.goto(C.CONTALINK_WEB)
        input("\nInicia sesión en Contalink en la ventana que se abrió y espera a ver tu despacho.\n"
              "Cuando termines, presiona ENTER aquí... ")
        print("Sesión guardada. Ya puedes correr el bot normalmente.")

    def _ir(self, url):
        self.page.goto(url, wait_until="domcontentloaded")
        if re.search(r"(sign_in|login|iniciar)", self.page.url, re.I):
            raise SesionExpirada("La sesión venció. Corre:  revisar.bat --login")

    # ---- Contalink ----
    def entrar_contalink(self):
        """Abre el despacho y regresa los RFC que tienes en Contalink."""
        self._ir(C.CONTALINK_WEB + "/app/despachos/obligaciones")
        for _ in range(30):
            texto = self.page.inner_text("body")
            rfcs = set(re.findall(r"\b[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}\b", texto))
            if len(rfcs) > 1:
                return rfcs
            time.sleep(1)
        return set()

    def balanza(self, rfc, anio, mes):
        ini, fin = C.fechas_mes(anio, mes)
        r = self.page.evaluate(JS_BALANZA, {"rfc": rfc, "ini": ini, "fin": fin})
        if r["status"] in (401, 403):
            raise SesionExpirada("Contalink rechazó la sesión. Corre:  revisar.bat --login")
        if r["status"] != 200 or not isinstance(r["data"], list):
            raise RuntimeError(f"Contalink no entregó la balanza {anio}-{mes:02d} (HTTP {r['status']}). "
                               "¿El RFC está dado de alta en tu despacho?")
        time.sleep(C.PAUSA_ENTRE_LLAMADAS)
        return r["data"]

    def activar_empresa(self, rfc):
        """Selecciona la empresa en Contalink abriendo su pantalla de facturas (solo vista)."""
        self._ir(f"{C.CONTALINK_WEB}/ingresos/{rfc}")
        time.sleep(1.5)

    def no_contabilizados(self, rfc):
        self._ir(C.CONTALINK_WEB + "/invoices_without_accounting")
        r = self.page.evaluate(JS_NO_CONTABILIZADOS, {"rfc": rfc})
        if r.get("error"):
            raise RuntimeError(r["error"])
        if not r.get("rfc_ok"):
            raise RuntimeError("Contalink no cambió a esta empresa (la pantalla mostraba otro RFC)")
        return r

    def polizas(self, anio, mes):
        ini, fin = C.fechas_mes(anio, mes)
        return self.page.evaluate(JS_POLIZAS, {"ini": ini, "fin": fin, "maxPaginas": C.MAX_PAGINAS_POLIZAS})
