// Glutenvrije aanbiedingen – zijbalkpaneel ("folder") voor Home Assistant
const COLORS = { ah: "#00a0e2", jumbo: "#eeb717", lidl: "#0050aa", aldi: "#00005f", plus: "#e2001a", ekoplaza: "#6c9a1f" };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const euro = (v) => (v == null ? "" : "€" + Number(v).toFixed(2).replace(".", ","));
const datum = (iso) => (iso ? new Date(iso).toLocaleDateString("nl-NL", { weekday: "short", day: "numeric", month: "short" }) : "");
const tijd = (iso) => (iso ? new Date(iso).toLocaleString("nl-NL", { dateStyle: "medium", timeStyle: "short" }) : "nog niet");

class GlutenvrijPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._winkel = new URLSearchParams(location.search).get("winkel");
    this._error = null;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._load();
      this._timer = setInterval(() => this._load(), 60000);
    }
    const mb = this.shadowRoot.querySelector("ha-menu-button");
    if (mb) mb.hass = hass;
  }

  set narrow(v) {
    this._narrow = v;
    const mb = this.shadowRoot.querySelector("ha-menu-button");
    if (mb) mb.narrow = v;
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer = null;
    this._hass = null;
  }

  async _load() {
    try {
      this._data = await this._hass.callWS({ type: "glutenvrij_aanbiedingen/data" });
      this._error = null;
    } catch (e) {
      this._error = e.message || String(e);
    }
    this._render();
  }

  async _refresh() {
    await this._hass.callWS({ type: "glutenvrij_aanbiedingen/refresh" });
    this._data = { ...(this._data || {}), refreshing: true };
    this._render();
    setTimeout(() => this._load(), 5000);
  }

  _card(o) {
    const valid = o.valid_to ? `t/m ${datum(o.valid_to)}` : "";
    const from = o.valid_from && o.valid_from > new Date().toISOString().slice(0, 10) ? ` · vanaf ${datum(o.valid_from)}` : "";
    return `<a class="card" href="${esc(o.url || "#")}" target="_blank" rel="noopener">
      ${o.is_new ? '<span class="new">NIEUW</span>' : ""}
      ${o.discount_pct ? `<span class="pct">-${o.discount_pct}%</span>` : ""}
      ${o.image ? `<img src="${esc(o.image)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : '<div class="noimg">🌾</div>'}
      <div class="b">
        ${o.brand ? `<div class="brand">${esc(o.brand)}</div>` : ""}
        <div class="name">${esc(o.name)}</div>
        ${o.promo_text ? `<span class="promo">${esc(o.promo_text)}</span>` : ""}
        <div class="price">${o.price ? `<span class="now">${euro(o.price)}</span>` : ""}${o.old_price ? `<span class="old">${euro(o.old_price)}</span>` : ""}</div>
        ${valid ? `<div class="valid">${valid}${from}</div>` : ""}
        <div class="why">herkend op: ${esc(o.match_reason)}</div>
      </div></a>`;
  }

  _render() {
    const d = this._data;
    const stores = d?.stores || {};
    const chips = [`<button class="chip ${!this._winkel ? "on" : ""}" data-w="">Alles${d ? ` (${d.total})` : ""}</button>`]
      .concat(Object.entries(stores).map(([k, s]) => `<button class="chip ${this._winkel === k ? "on" : ""}" data-w="${k}">${esc(s.name)} (${s.count})</button>`))
      .join("");

    const sections = Object.entries(stores)
      .filter(([k]) => !this._winkel || this._winkel === k)
      .map(([k, s]) => {
        const items = (d.offers || []).filter((o) => o.store === k);
        const near = s.nearby?.length
          ? "📍 " + s.nearby.map((f) => `${esc(f.adres || f.naam)} (${f.afstand_km} km)`).join(" · ")
          : d.nearby_error ? "Filialen tijdelijk niet beschikbaar" : d.nearby_loading ? "Filialen zoeken…" : d.postcode ? `Geen filiaal binnen ${d.radius_km} km` : "";
        const err = s.run && !s.run.ok ? `<div class="err">⚠️ Ophalen mislukt (${tijd(s.run.last_run)}): ${esc(s.run.error)}</div>` : "";
        return `<section style="--c:${COLORS[k] || "var(--primary-color)"}">
          <div class="sh"><h2>${esc(s.name)}${s.experimental ? '<span class="badge">experimenteel</span>' : ""}</h2><div class="near">${near}</div></div>
          ${err}
          ${items.length ? `<div class="grid">${items.map((o) => this._card(o)).join("")}</div>` : '<div class="empty">Geen glutenvrije aanbiedingen gevonden.</div>'}
        </section>`;
      })
      .join("");

    const meta = d
      ? `${d.total} aanbiedingen${d.new_count ? ` · <b class="hl">${d.new_count} nieuw</b>` : ""} · bijgewerkt ${tijd(d.updated)}${d.postcode ? ` · filialen binnen ${d.radius_km} km van ${esc(d.postcode)}` : " · stel een postcode-helper in voor filialen"}`
      : "";

    this.shadowRoot.innerHTML = `<style>${CSS}</style>
      <div class="toolbar"><ha-menu-button></ha-menu-button><div class="title">Glutenvrije aanbiedingen</div>
        <button class="refresh" ${d?.refreshing ? "disabled" : ""}>${d?.refreshing ? "Bezig met ophalen…" : "Nu ophalen"}</button></div>
      <div class="wrap">
        ${this._error ? `<div class="err">Kan gegevens niet laden: ${esc(this._error)}</div>` : ""}
        <div class="meta">${meta}</div>
        <nav>${chips}</nav>
        ${d ? sections : '<div class="empty">Laden…</div>'}
      </div>`;

    const mb = this.shadowRoot.querySelector("ha-menu-button");
    if (mb) { mb.hass = this._hass; mb.narrow = this._narrow; }
    this.shadowRoot.querySelector(".refresh").onclick = () => this._refresh();
    this.shadowRoot.querySelectorAll(".chip").forEach((b) => (b.onclick = () => {
      this._winkel = b.dataset.w || null;
      const u = new URL(location.href);
      this._winkel ? u.searchParams.set("winkel", this._winkel) : u.searchParams.delete("winkel");
      history.replaceState(null, "", u);
      this._render();
    }));
  }
}

const CSS = `
:host{display:block;background:var(--primary-background-color);color:var(--primary-text-color);min-height:100vh;font-family:var(--paper-font-body1_-_font-family, system-ui)}
.toolbar{display:flex;align-items:center;gap:8px;height:var(--header-height,56px);padding:0 12px;background:var(--app-header-background-color,var(--primary-color));color:var(--app-header-text-color,#fff);position:sticky;top:0;z-index:2}
.toolbar .title{flex:1;font-size:20px}
.refresh{background:rgba(255,255,255,.15);color:inherit;border:1px solid rgba(255,255,255,.4);border-radius:18px;padding:6px 14px;cursor:pointer;font:inherit;font-size:13px}
.refresh[disabled]{opacity:.6;cursor:default}
.wrap{max-width:1200px;margin:auto;padding:16px}
.meta{color:var(--secondary-text-color);font-size:13px}.hl{color:var(--warning-color,#d9480f)}
nav{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 4px}
.chip{padding:6px 12px;border:1px solid var(--divider-color);border-radius:999px;background:var(--card-background-color);color:var(--primary-text-color);font:inherit;font-size:13px;cursor:pointer}
.chip.on{background:var(--primary-color);border-color:var(--primary-color);color:var(--text-primary-color,#fff)}
section{margin-top:24px}
.sh{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap;border-bottom:3px solid var(--c);padding-bottom:6px}
.sh h2{margin:0;font-size:20px;font-weight:600}.near{color:var(--secondary-text-color);font-size:13px}
.badge{font-size:11px;padding:2px 6px;border-radius:4px;background:var(--divider-color);color:var(--secondary-text-color);margin-left:6px;vertical-align:middle;font-weight:400}
.err{color:var(--error-color,#db4437);font-size:13px;margin-top:6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px;margin-top:12px}
.card{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:var(--ha-card-border-radius,12px);overflow:hidden;display:flex;flex-direction:column;position:relative;text-decoration:none;color:inherit}
.card img{width:100%;aspect-ratio:1;object-fit:contain;background:#fff;padding:10px;box-sizing:border-box}
.noimg{aspect-ratio:1;display:grid;place-items:center;font-size:40px}
.b{padding:10px;display:flex;flex-direction:column;gap:4px;flex:1}
.brand{font-size:11px;color:var(--secondary-text-color);text-transform:uppercase;letter-spacing:.03em}
.name{font-weight:600;font-size:14px}
.promo{background:#ffd43b;color:#1d1d1b;font-weight:700;font-size:12px;padding:2px 6px;border-radius:4px;align-self:flex-start}
.price{margin-top:auto;display:flex;gap:8px;align-items:baseline}
.now{font-size:20px;font-weight:800;color:var(--success-color,#2f7d4f)}.old{text-decoration:line-through;color:var(--secondary-text-color);font-size:13px}
.valid{font-size:12px;color:var(--secondary-text-color)}.why{font-size:11px;color:var(--secondary-text-color)}
.new{position:absolute;top:8px;left:8px;background:var(--warning-color,#d9480f);color:#fff;font-size:11px;font-weight:700;padding:2px 6px;border-radius:4px}
.pct{position:absolute;top:8px;right:8px;background:var(--success-color,#2f7d4f);color:#fff;font-size:12px;font-weight:700;padding:2px 6px;border-radius:4px}
.empty{color:var(--secondary-text-color);padding:12px 0}`;

customElements.define("glutenvrij-panel", GlutenvrijPanel);
