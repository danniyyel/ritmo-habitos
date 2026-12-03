(() => {
  const csrf = () => document.cookie.split("; ").find((c) => c.startsWith("csrftoken="))?.split(";")[0].split("=")[1] ?? "";
  const clp = (n) => "$" + Number(n).toLocaleString("es-CL");
  const box = document.createElement("section");
  box.id = "plan-card";
  box.style.cssText = "margin:0 0 1rem;padding:.8rem 1rem;border:1px solid currentColor;border-radius:12px;display:flex;gap:.8rem;align-items:center;flex-wrap:wrap";
  document.querySelector("main")?.prepend(box);

  const avisos = { ok: "Pago aprobado. Ya eres Ritmo Pro.", error: "El pago no se pudo completar.", anulado: "Pago anulado." };
  const q = new URLSearchParams(location.search).get("pago");
  if (q && avisos[q]) { const p = document.createElement("strong"); p.textContent = avisos[q]; box.before(p); history.replaceState({}, "", "/"); }

  async function cargar() {
    const plan = await (await fetch("/api/plan/", { credentials: "same-origin" })).json();
    if (plan.plan === "pro") { box.innerHTML = "<strong>Plan Ritmo Pro</strong><span>Habitos ilimitados y estadisticas avanzadas (/api/estadisticas/).</span>"; return; }
    box.innerHTML = `<strong>Plan gratis</strong><span>${plan.habitos_usados}/${plan.limite_habitos} habitos</span>
      <button type="button" id="btn-pro">Pasar a Pro ${clp(plan.precio_pro)} (Webpay, modo prueba)</button>`;
    document.getElementById("btn-pro").onclick = async () => {
      const r = await fetch("/api/pagos/iniciar/", { method: "POST", credentials: "same-origin", headers: { "X-CSRFToken": csrf() } });
      const d = await r.json();
      if (!r.ok) { alert(d.detail || "Error"); return; }
      const f = document.createElement("form"); f.method = "POST"; f.action = d.url;
      const i = document.createElement("input"); i.type = "hidden"; i.name = "token_ws"; i.value = d.token;
      f.appendChild(i); document.body.appendChild(f); f.submit();
    };
  }
  cargar();
})();
