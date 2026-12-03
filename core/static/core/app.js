(() => {
  const $ = (s) => document.querySelector(s);
  const csrf = () => document.cookie.split("; ").find((c) => c.startsWith("csrftoken="))?.split("=")[1] ?? "";
  const DIAS = ["D", "L", "M", "M", "J", "V", "S"];
  const fmtFecha = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("es-CL", { weekday: "short", day: "numeric", month: "short" });

  async function api(path, opts = {}) {
    const res = await fetch("/api/" + path, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
      ...opts,
    });
    if (res.status === 403 || res.status === 401) { location.href = "/login/"; return; }
    const data = res.status === 204 ? null : await res.json();
    if (!res.ok) throw data;
    return data;
  }

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };

  // ---------- Hábitos ----------
  function habitoCard(h) {
    const card = el("article", "item habito");
    card.style.setProperty("--c", h.color);

    const check = el("button", "check" + (h.hecho_hoy ? " on" : ""));
    check.setAttribute("aria-label", "Marcar hoy: " + h.nombre);
    check.setAttribute("aria-pressed", h.hecho_hoy);
    check.textContent = h.hecho_hoy ? "✓" : "";
    check.onclick = async () => { await api(`habitos/${h.id}/marcar/`, { method: "POST", body: "{}" }); load(); };

    const body = el("div", "body");
    body.append(el("strong", "", h.nombre));
    body.append(el("small", "", `${h.cumplidos_semana}/${h.meta_semanal} esta semana · racha ${h.racha} ${h.racha === 1 ? "día" : "días"}`));

    const dots = el("div", "dots");
    h.ultimos_7_dias.forEach((d) => {
      const dot = el("button", "dot" + (d.hecho ? " on" : ""), DIAS[new Date(d.fecha + "T12:00:00").getDay()]);
      dot.title = fmtFecha(d.fecha);
      dot.onclick = async () => { await api(`habitos/${h.id}/marcar/`, { method: "POST", body: JSON.stringify({ fecha: d.fecha }) }); load(); };
      dots.append(dot);
    });
    body.append(dots);

    const del = el("button", "icon", "×");
    del.title = "Eliminar hábito";
    del.onclick = async () => { if (confirm(`¿Eliminar "${h.nombre}" y su historial?`)) { await api(`habitos/${h.id}/`, { method: "DELETE" }); load(); } };

    card.append(check, body, del);
    return card;
  }

  // ---------- Entrenamientos ----------
  function entCard(e) {
    const card = el("article", "item ent");
    card.append(el("span", "tag " + e.tipo, e.tipo_display));
    const body = el("div", "body");
    body.append(el("strong", "", e.titulo));
    body.append(el("small", "", `${fmtFecha(e.fecha)} · ${e.duracion_min} min · intensidad ${"●".repeat(e.intensidad)}${"○".repeat(5 - e.intensidad)}`));
    if (e.notas) body.append(el("small", "nota", e.notas));
    const del = el("button", "icon", "×");
    del.title = "Eliminar";
    del.onclick = async () => { if (confirm("¿Eliminar este entrenamiento?")) { await api(`entrenamientos/${e.id}/`, { method: "DELETE" }); load(); } };
    card.append(body, del);
    return card;
  }

  function renderChart(items) {
    const box = $("#chart");
    box.replaceChildren();
    const max = Math.max(30, ...items.map((i) => i.minutos));
    items.forEach((i) => {
      const col = el("div", "col");
      const bar = el("div", "bar");
      bar.style.height = (i.minutos / max) * 100 + "%";
      bar.title = `${i.minutos} min`;
      col.append(el("span", "val", i.minutos || ""), bar, el("span", "lbl", DIAS[new Date(i.fecha + "T12:00:00").getDay()]));
      box.append(col);
    });
  }

  async function load() {
    const [habitos, ents, resumen] = await Promise.all([api("habitos/"), api("entrenamientos/"), api("resumen/")]);
    $("#habitos").replaceChildren(...habitos.map(habitoCard));
    $("#habitos-vacio").hidden = habitos.length > 0;
    $("#entrenamientos").replaceChildren(...ents.slice(0, 15).map(entCard));
    $("#ent-vacio").hidden = ents.length > 0;
    $("#st-cumpl").textContent = resumen.cumplimiento_semana + "%";
    $("#st-racha").textContent = resumen.mejor_racha;
    $("#st-ses").textContent = resumen.sesiones_semana;
    $("#st-min").textContent = resumen.minutos_semana;
    renderChart(resumen.minutos_por_dia);
  }

  // ---------- Diálogos ----------
  function wire(dlgSel, formSel, openSel, endpoint, prepare) {
    const dlg = $(dlgSel), form = $(formSel);
    $(openSel).onclick = () => { form.reset(); form.querySelector("[data-err]").textContent = ""; prepare?.(form); dlg.showModal(); };
    dlg.querySelector("[data-close]").onclick = () => dlg.close();
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const data = Object.fromEntries(new FormData(form));
      try {
        await api(endpoint, { method: "POST", body: JSON.stringify(data) });
        dlg.close();
        load();
      } catch (err) {
        form.querySelector("[data-err]").textContent = Object.values(err).flat().join(" ");
      }
    });
  }

  const hoyISO = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  wire("#dlg-habito", "#f-habito", "#btn-nuevo-habito", "habitos/");
  wire("#dlg-ent", "#f-ent", "#btn-nuevo-ent", "entrenamientos/", (f) => { f.fecha.value = hoyISO(); f.fecha.max = hoyISO(); });

  load();
})();
