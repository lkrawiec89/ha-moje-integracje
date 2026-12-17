/* Karta ZAKSA (część integracji zaksa): mecz, następne mecze, ostatnie wyniki, forma i tabela.
 * Użycie w dashboardzie:  type: custom:zaksa-card   (opcjonalnie entity: sensor.zaksa_mecz)
 */
const renderZaksa = (entity) => {
  const a = (entity && entity.attributes) || {};
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const isZ = (n) => /zaksa/i.test(n || '');
  const short = (n) => String(n || '').replace('Kędzierzyn-Koźle', '').trim();
  const logo = (u, s) => u ? `<img src="${esc(u)}" style="width:${s}px;height:${s}px;object-fit:contain;flex-shrink:0;">` : `<span style="width:${s}px;height:${s}px;flex-shrink:0;"></span>`;
  const live = a.na_zywo === true;
  const GREEN = '#10b981', RED = '#f43f5e', BLUE = '#38bdf8', MUTED = '#94a3b8', DIM = '#64748b';

  if (!a.gospodarz && !(a.ostatnie_wyniki || []).length) {
    return `<div style="color:${MUTED};font-size:0.85rem;padding:8px 0;">🏐 ZAKSA: brak danych o meczach.</div>`;
  }

  // --- nagłówek: pozycja w tabeli i forma ---
  const t = a.tabela || {};
  const formDots = String(a.forma || '').split('').map(c =>
    `<span style="display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;border-radius:50%;font-size:10px;font-weight:800;color:#0b1020;background:${c === 'W' ? GREEN : RED};">${c}</span>`).join('');
  const tableChip = t.poz ? `<span style="font-size:0.7rem;font-weight:700;color:${BLUE};background:rgba(56,189,248,0.12);border:1px solid rgba(56,189,248,0.25);padding:2px 8px;border-radius:8px;">${t.poz}. miejsce · ${t.pkt} pkt</span>` : '';
  const header = `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:12px;flex-wrap:wrap;">
      <div style="font-size:1rem;font-weight:700;color:#f8fafc;display:flex;align-items:center;gap:8px;"><span>🏐</span><span>ZAKSA Kędzierzyn-Koźle</span></div>
      <div style="display:flex;align-items:center;gap:8px;">${tableChip}<span style="display:flex;gap:3px;">${formDots}</span></div>
    </div>`;

  // --- główny mecz ---
  let main = '';
  if (a.gospodarz) {
    const host = a.gospodarz, guest = a.gosc;
    let center;
    if (live) {
      const sc = a.wynik || '0 : 0';
      center = `<div style="display:flex;flex-direction:column;align-items:center;flex-shrink:0;padding:0 6px;">
        <span style="font-size:0.62rem;font-weight:800;color:#ef4444;background:rgba(239,68,68,0.15);border:1px solid rgba(239,68,68,0.35);padding:1px 6px;border-radius:6px;">🔴 NA ŻYWO</span>
        <span style="font-size:1.35rem;font-weight:900;color:#fff;margin-top:2px;letter-spacing:1px;">${esc(sc)}</span>
        <span style="font-size:0.6rem;color:${MUTED};">sety</span></div>`;
    } else {
      center = `<div style="display:flex;flex-direction:column;align-items:center;flex-shrink:0;padding:0 6px;">
        <span style="font-size:0.72rem;font-weight:800;color:${BLUE};background:rgba(56,189,248,0.12);border:1px solid rgba(56,189,248,0.25);padding:2px 7px;border-radius:8px;">VS</span></div>`;
    }
    const nameStyle = (n) => `font-size:0.8rem;font-weight:${isZ(n) ? 800 : 600};color:${isZ(n) ? '#fbbf24' : '#e2e8f0'};line-height:1.15;`;
    main = `
      <div style="display:flex;align-items:center;justify-content:space-between;background:rgba(255,255,255,0.04);border:1px solid ${live ? 'rgba(239,68,68,0.35)' : 'rgba(255,255,255,0.08)'};border-radius:12px;padding:10px;margin-bottom:8px;">
        <div style="display:flex;flex-direction:column;align-items:center;gap:4px;flex:1;min-width:0;text-align:center;">${logo(a.herb_gospodarz, 36)}<span style="${nameStyle(host)}">${esc(short(host) || 'ZAKSA')}</span></div>
        ${center}
        <div style="display:flex;flex-direction:column;align-items:center;gap:4px;flex:1;min-width:0;text-align:center;">${logo(a.herb_gosc, 36)}<span style="${nameStyle(guest)}">${esc(short(guest) || 'ZAKSA')}</span></div>
      </div>`;
    if (live && a.sety_szczegoly) {
      const sets = String(a.sety_szczegoly).split(', ');
      main += `<div style="display:flex;justify-content:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;">` + sets.map((s, i) => {
        const cur = i === sets.length - 1;
        return `<span style="font-size:0.72rem;font-weight:700;font-family:monospace;padding:2px 8px;border-radius:8px;color:${cur ? '#fff' : MUTED};background:${cur ? 'rgba(239,68,68,0.2)' : 'rgba(255,255,255,0.05)'};border:1px solid ${cur ? 'rgba(239,68,68,0.4)' : 'rgba(255,255,255,0.08)'};">Set ${i + 1}: ${esc(s)}</span>`;
      }).join('') + `</div>`;
    }
    const row = (ico, label, val) => val ? `<div style="display:flex;align-items:center;gap:8px;"><span>${ico}</span><span><strong style="color:#f8fafc;">${label}:</strong> ${val}</span></div>` : '';
    main += `<div style="display:flex;flex-direction:column;gap:5px;font-size:0.78rem;color:#cbd5e1;margin-bottom:4px;">
      ${row('📅', live ? 'Start' : 'Termin', esc(a.nastepny_mecz) + (!live && a.odliczanie ? ` <span style="color:${BLUE};font-weight:600;">(${esc(a.odliczanie)})</span>` : ''))}
      ${row('📍', 'Miejsce', esc(a.miejsce) + (a.hala ? ' • ' + esc(a.hala) : ''))}
      ${row('📺', 'Transmisja', esc(a.transmisja && a.transmisja !== 'Brak danych' ? a.transmisja : ''))}
      ${row('🏆', 'Rozgrywki', esc(a.rozgrywki))}
    </div>`;
  }

  const sectionTitle = (txt) => `<div style="border-top:1px solid rgba(255,255,255,0.08);margin:12px 0 8px 0;"></div><div style="font-size:0.7rem;font-weight:700;color:${MUTED};text-transform:uppercase;letter-spacing:0.5px;margin-bottom:6px;">${txt}</div>`;
  const chip = (txt, col) => `<span style="font-size:0.6rem;font-weight:700;color:${col};border:1px solid ${col}55;background:${col}1a;padding:1px 6px;border-radius:6px;flex-shrink:0;">${txt}</span>`;

  // --- następne mecze ---
  const upcoming = a.kolejne_mecze || [];
  let upHtml = '';
  if (upcoming.length) {
    upHtml = sectionTitle('Następne mecze') + upcoming.map(m => {
      let when = m.data;
      if (m.data_iso) {
        const d = new Date(m.data_iso);
        const wd = d.toLocaleDateString('pl-PL', { weekday: 'short' });
        when = `${wd} ${d.getDate()}.${String(d.getMonth() + 1).padStart(2, '0')}` + (/godzina/.test(m.data) ? '' : `, ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`);
      }
      return `<div style="display:flex;align-items:center;gap:8px;padding:5px 0;font-size:0.76rem;border-bottom:1px solid rgba(255,255,255,0.04);">
        <span style="color:${DIM};min-width:84px;flex-shrink:0;font-size:0.7rem;">${esc(when)}</span>
        ${logo(m.herb_rywal, 18)}
        <span style="color:#cbd5e1;flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(m.rywal)}</span>
        ${chip(m.miejsce === 'Dom' ? 'DOM' : 'WYJ.', m.miejsce === 'Dom' ? GREEN : '#f59e0b')}
        ${m.transmisja ? '<span title="' + esc(m.transmisja) + '">📺</span>' : ''}
      </div>`;
    }).join('');
  }

  // --- ostatnie wyniki ---
  const results = a.ostatnie_wyniki || [];
  let resHtml = '';
  if (results.length) {
    resHtml = sectionTitle('Ostatnie wyniki') + results.map(m => {
      const home = m.miejsce === 'Dom';
      const rivalLogo = home ? m.herb_gosc : m.herb_gospodarz;
      const parts = String(m.wynik).split(' : ');
      const zs = home ? parts[0] : parts[1], rs = home ? parts[1] : parts[0];
      return `<div style="display:flex;align-items:center;gap:8px;padding:5px 0;font-size:0.76rem;border-bottom:1px solid rgba(255,255,255,0.04);">
        <span style="color:${DIM};min-width:38px;flex-shrink:0;font-size:0.7rem;">${esc(m.data)}</span>
        ${logo(rivalLogo, 18)}
        <span style="color:#cbd5e1;flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(m.rywal)}</span>
        ${chip(home ? 'DOM' : 'WYJ.', home ? GREEN : '#f59e0b')}
        <span style="font-weight:800;font-family:monospace;min-width:38px;text-align:center;color:${m.wygrana ? GREEN : RED};">${esc(zs)}:${esc(rs)}</span>
      </div>`;
    }).join('');
  }

  // --- pełna tabela ---
  const liga = a.tabela_liga || [];
  let tabHtml = '';
  const zi = liga.findIndex(r => r.zaksa);
  if (zi >= 0) {
    const rows = liga;
    tabHtml = sectionTitle('Tabela PlusLigi') + rows.map(r => `
      <div style="display:flex;align-items:center;gap:8px;padding:4px 6px;font-size:0.76rem;border-radius:8px;${r.zaksa ? 'background:rgba(251,191,36,0.1);' : ''}">
        <span style="color:${DIM};min-width:18px;">${r.poz}.</span>
        <span style="flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:${r.zaksa ? '#fbbf24' : '#cbd5e1'};font-weight:${r.zaksa ? 800 : 500};">${esc(r.druzyna)}</span>
        <span style="color:${DIM};font-size:0.68rem;">${r.rozegrane} m.</span>
        <span style="font-weight:700;color:#f1f5f9;min-width:46px;text-align:right;">${r.pkt} pkt</span>
      </div>`).join('') +
      (t.wygrane != null ? `<div style="font-size:0.68rem;color:${DIM};margin-top:4px;">ZAKSA: ${t.wygrane} wygranych, ${t.przegrane} przegranych • sety ${esc(t.sety)}</div>` : '');
  }

  return `<div style="width:100%;box-sizing:border-box;text-align:left;">${header}${main}${upHtml}${resHtml}${tabHtml}</div>`;
};

class ZaksaCard extends HTMLElement {
  setConfig(config) {
    this._config = { entity: "sensor.zaksa_mecz", ...config };
    if (!this._root) {
      this._root = this.attachShadow({ mode: "open" });
      this._root.innerHTML = `
        <style>
          ha-card {
            background: rgba(22, 28, 48, 0.72);
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 20px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
            overflow: hidden;
            padding: 18px;
            cursor: pointer;
          }
        </style>
        <ha-card><div id="c"></div></ha-card>`;
      this._root.querySelector("ha-card").addEventListener("click", () => {
        this.dispatchEvent(new CustomEvent("hass-more-info", {
          bubbles: true, composed: true, detail: { entityId: this._config.entity },
        }));
      });
    }
  }

  set hass(hass) {
    if (!this._config) return;
    const entity = hass.states[this._config.entity];
    const key = entity ? entity.last_updated + "|" + entity.state : "none";
    if (key === this._key) return;
    this._key = key;
    this._root.getElementById("c").innerHTML = renderZaksa(entity);
  }

  getCardSize() { return 12; }

  static getStubConfig() { return { entity: "sensor.zaksa_mecz" }; }
}

if (!customElements.get("zaksa-card")) customElements.define("zaksa-card", ZaksaCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "zaksa-card",
  name: "ZAKSA Kędzierzyn-Koźle",
  description: "Mecz, wyniki na żywo, ostatnie wyniki, forma i tabela PlusLigi",
});
