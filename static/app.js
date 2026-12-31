const $ = (id) => document.getElementById(id);
let lastResult = null;
let toastTimer = null;

function notify(message, error = false) {
  const toast = $("toast");
  toast.textContent = message;
  toast.className = "toast show" + (error ? " error" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.className = "toast", 3200);
}
function setStatus(message, error = false) {
  $("status").textContent = message;
  $("status-dot").style.background = error ? "#f17b86" : "#4bd1a0";
}
async function api(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    let detail = "Ocurrió un error.";
    try { detail = (await response.json()).detail || detail; } catch (_) {}
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return response;
}
function currentPayload() {
  return {raw: $("raw").value, amount: $("amount").value};
}
function enableActions(enabled) {
  $("copy-message").disabled = !enabled;
  $("copy-phone").disabled = !enabled;
  $("generate").disabled = !enabled;
}
async function processRecord() {
  $("process").disabled = true;
  setStatus("Validando y preparando la vista previa…");
  try {
    const response = await api("/api/process", currentPayload());
    lastResult = await response.json();
    $("message").value = lastResult.message;
    $("folio").textContent = lastResult.folio;
    $("product").textContent = [lastResult.product, lastResult.model].filter(Boolean).join(" / ") || "—";
    $("amount-preview").textContent = lastResult.amount;
    $("preview-state").textContent = "LISTO PARA REVISAR";
    $("preview-state").classList.add("ready");
    enableActions(true);
    setStatus("Validación correcta. Revisa el mensaje antes de continuar.");
    notify("Registro procesado correctamente.");
  } catch (error) {
    lastResult = null;
    enableActions(false);
    setStatus(error.message, true);
    notify(error.message, true);
  } finally {
    $("process").disabled = false;
  }
}
async function copyText(value, label) {
  try {
    await navigator.clipboard.writeText(value);
  } catch (_) {
    const field = document.createElement("textarea");
    field.value = value;
    document.body.appendChild(field);
    field.select();
    document.execCommand("copy");
    field.remove();
  }
  notify(label + " copiado.");
  setStatus(label + " copiado al portapapeles.");
}
async function generatePdf() {
  if (!lastResult) return;
  try {
    let response = await api("/api/generate", {...currentPayload(), overwrite: false});
    await savePdf(response);
  } catch (error) {
    if (error.status === 409 && confirm("Ya existe un PDF con ese folio. ¿Deseas sobrescribirlo?")) {
      try {
        const response = await api("/api/generate", {...currentPayload(), overwrite: true});
        await savePdf(response);
      } catch (retryError) {
        notify(retryError.message, true);
        setStatus(retryError.message, true);
      }
    } else {
      notify(error.message, true);
      setStatus(error.message, true);
    }
  }
}
async function savePdf(response) {
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = response.headers.get("X-Output-Filename") || "resumen-interno.pdf";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
  notify("PDF interno generado y descargado.");
  setStatus("PDF generado en la carpeta orders y descargado en el navegador.");
}
async function openOrders() {
  try {
    await api("/api/open-orders", {});
    notify("Carpeta de órdenes abierta en el equipo.");
  } catch (error) {
    notify(error.message, true);
  }
}
function clearAll() {
  $("raw").value = "";
  $("amount").value = "";
  $("message").value = "";
  $("folio").textContent = "—";
  $("product").textContent = "—";
  $("amount-preview").textContent = "—";
  $("preview-state").textContent = "PENDIENTE";
  $("preview-state").classList.remove("ready");
  lastResult = null;
  enableActions(false);
  setStatus("Formulario limpio. Los datos anteriores ya no están en la vista.");
}
$("process").addEventListener("click", processRecord);
$("copy-message").addEventListener("click", () => lastResult && copyText(lastResult.message, "Mensaje"));
$("copy-phone").addEventListener("click", () => lastResult && copyText(lastResult.phone, "Número"));
$("generate").addEventListener("click", generatePdf);
$("open-orders").addEventListener("click", openOrders);
$("clear").addEventListener("click", clearAll);
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") processRecord();
});
fetch("/api/status").then(r => r.json()).then(data => {
  const text = data.text_template ? "Plantilla de texto ✓" : "Falta plantilla de texto";
  const pdf = data.pdf_template ? "PDF ✓" : "Falta plantilla PDF";
  $("template-status").textContent = text + " · " + pdf;
  if (!data.text_template || !data.pdf_template) {
    setStatus("El servicio inició, pero falta una plantilla externa.", true);
    notify("Comprueba text-template.txt y pdf-template.pdf.", true);
  } else {
    setStatus("Servicio local conectado. Los datos se procesan en este equipo.");
  }
}).catch(() => setStatus("No se pudo consultar el estado del servicio.", true));
