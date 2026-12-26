// Origin map on the statistics page: a globe, or a flat map of Europe or of one
// country with its wine regions (static/europe-map.json).

const data = window.ORIGIN_MAP;
const canvas = document.getElementById('globeCanvas');
const svg = document.getElementById('regionMap');
const list = document.getElementById('originList');
const viewButtons = document.getElementById('originViews');

const EUROPE_FRAME = ['IT', 'FR', 'ES', 'PT', 'DE', 'AT', 'CH'];
const countryNames = new Intl.DisplayNames([document.documentElement.lang], { type: 'region' });
const regionMap = data.views.length > 1
  ? fetch(INGRESS + '/static/europe-map.json').then(r => r.json())
  : null;

let view = null;

const isCountryView = v => v !== 'world' && v !== 'europe';
const placeName = id => data.places[id]?.name || countryNames.of(id.slice(0, 2));
const viewName = v => v === 'world' ? T.origin_world : v === 'europe' ? T.origin_europe : countryNames.of(v);
const sum = entries => entries.reduce((total, [, place]) => total + place.qty, 0);
const placesOf = country => Object.entries(data.places).filter(([id]) => id.slice(0, 2) === country);

// ── Views ────────────────────────────────────────────────────────────────────

function preferredView() {
  const mode = localStorage.getItem('wine-origin-map');
  if (mode === 'country') return data.views.find(isCountryView) || data.views[1] || 'world';
  if (mode === 'europe' || mode === 'world') return data.views.includes(mode) ? mode : 'world';
  return data.auto;
}

async function showView(next) {
  view = next;
  document.getElementById('chartTooltip').style.display = 'none';   // its place on the map goes away
  viewButtons.hidden = data.views.length < 2;
  viewButtons.innerHTML = data.views.map(v =>
    `<button type="button" class="origin-view" data-view="${v}" aria-pressed="${v === view}">${escapeHtml(viewName(v))}</button>`
  ).join('');
  renderList();
  const flat = view !== 'world';
  canvas.style.display = flat ? 'none' : '';
  svg.style.display = flat ? '' : 'none';
  stopGlobe();
  if (!flat) { startGlobe(); return; }
  const map = await regionMap;
  if (view === next) renderMap(map);
}

// ── List ─────────────────────────────────────────────────────────────────────

function row(label, qty, attributes, zoom) {
  const tag = zoom ? 'button' : 'div';
  return `<${tag} class="origin-row${zoom ? '' : ' chart-hover'}" ${attributes}>`
    + `<span class="origin-name">${escapeHtml(label)}</span><span class="origin-qty">${qty}</span>`
    + `${zoom ? '<i class="lucide lucide-chevron-right"></i>' : ''}</${tag}>`;
}

function renderList() {
  const zoomTo = v => `type="button" data-view="${v}"`;
  const wines = id => `data-chart="origin" data-key="${id}"`;
  const all = Object.entries(data.places);
  const inView = isCountryView(view) ? placesOf(view)
    : view === 'europe' ? all.filter(([id]) => data.europe.includes(id.slice(0, 2)))
    : all;
  const rows = isCountryView(view)
    ? inView.map(([id, place]) => [id.length > 2 ? place.name : T.origin_no_region, place.qty, wines(id)])
    : [...new Set(inView.map(([id]) => id.slice(0, 2)))].map(country => [
        countryNames.of(country), sum(placesOf(country)),
        data.views.includes(country) ? zoomTo(country) : wines(country + '*'), data.views.includes(country)]);
  const isRest = r => r[0] === T.origin_no_region;
  rows.sort((a, b) => isRest(a) - isRest(b) || b[1] - a[1] || a[0].localeCompare(b[0]));

  const elsewhere = sum(all) - sum(inView);
  if (elsewhere) {
    const outsideEurope = all.some(([id]) => !data.europe.includes(id.slice(0, 2)));
    rows.push([T.origin_elsewhere, elsewhere, zoomTo(outsideEurope ? 'world' : 'europe'), true]);
  }
  if (data.unknown.length) {
    rows.push([T.origin_unknown, data.unknown.reduce((total, w) => total + w.q, 0), wines('unknown')]);
  }
  list.innerHTML = rows.map(r => row(...r)).join('');
}

// Called by the chart tooltip in stats.html
window.originWines = key => {
  if (key === 'unknown') return { title: T.origin_unknown, wines: data.unknown };
  if (key.endsWith('*')) {
    const country = key.slice(0, 2);
    return { title: countryNames.of(country), wines: placesOf(country).flatMap(([, place]) => place.wines) };
  }
  return { title: placeName(key), wines: data.places[key]?.wines || [] };
};

// ── Flat map ─────────────────────────────────────────────────────────────────

function frame(map) {
  const countries = isCountryView(view) ? [view]
    : EUROPE_FRAME.concat(Object.keys(data.places).map(id => id.slice(0, 2)).filter(c => data.europe.includes(c)));
  const boxes = countries.map(c => map.places[c].box);
  const x0 = Math.min(...boxes.map(b => b[0])), y0 = Math.min(...boxes.map(b => b[1]));
  const x1 = Math.max(...boxes.map(b => b[0] + b[2])), y1 = Math.max(...boxes.map(b => b[1] + b[3]));
  const size = Math.max(x1 - x0, y1 - y0) * 1.06;
  return [(x0 + x1 - size) / 2, (y0 + y1 - size) / 2, size];
}

function renderMap(map) {
  const [left, top, size] = frame(map);
  const ids = Object.keys(map.places);
  const shown = ids.filter(id => data.places[id] && (!isCountryView(view) || id.slice(0, 2) === view));
  const most = Math.max(...shown.map(id => data.places[id].qty));
  // Countries first: their regions are drawn on top of them
  const shapes = ids.sort((a, b) => a.length - b.length).map(id => {
    const country = id.slice(0, 2);
    const classes = ['origin-shape'];
    let attributes = '';
    if (isCountryView(view) && country !== view) classes.push('outside');
    if (id.length > 2) classes.push('region');
    if (shown.includes(id)) {
      const share = id.length === 2 && data.views.includes(id)
        ? 15   // the region is unknown: only a hint of colour below the regions
        : 25 + 75 * Math.sqrt(data.places[id].qty / most);
      classes.push('chart-hover');
      attributes = ` style="--share:${share.toFixed(0)}%" data-chart="origin" data-key="${id}"`;
    }
    if (view === 'europe' && data.views.includes(country)) attributes += ` data-view="${country}"`;
    return `<path class="${classes.join(' ')}" d="${map.places[id].d}"${attributes}/>`;
  });
  // The outline of the countries with wines comes last, on top of their neighbours'
  const borders = data.europe.filter(c => !isCountryView(view) || c === view)
    .map(c => `<path class="origin-border" d="${map.places[c].d}"/>`);

  svg.setAttribute('viewBox', `${left} ${top} ${size} ${size}`);
  svg.setAttribute('aria-label', viewName(view) + ': ' + shown.map(id => placeName(id) + ' ' + data.places[id].qty).join(', '));
  svg.innerHTML = `<path class="origin-shape outside" d="${map.land}"/>` + shapes.join('') + borders.join('')
    + labels(map, shown, size);
}

// Bottle counts, largest first; a count that would cover another one is left to the list
function labels(map, shown, size) {
  const px = size / (svg.clientWidth || 400);
  const font = 12 * px;
  const placed = [];
  return shown
    .filter(id => id.length > 2 || !shown.some(other => other !== id && other.startsWith(id)))
    .sort((a, b) => data.places[b].qty - data.places[a].qty)
    .map(id => {
      const { x, y } = map.places[id];
      const text = String(data.places[id].qty);
      const width = (text.length * 8 + 4) * px;
      if (placed.some(p => Math.abs(p.x - x) < (p.width + width) / 2 && Math.abs(p.y - y) < font)) return '';
      placed.push({ x, y, width });
      return `<text class="origin-label" x="${x}" y="${y}" font-size="${font}" stroke-width="${3 * px}">${text}</text>`;
    }).join('');
}

// ── Globe ────────────────────────────────────────────────────────────────────

const GLOBE_THEMES = {
  dark: {
    dark: 1,
    baseColor: [0.3, 0.1, 0.15],
    markerColor: [0.9, 0.35, 0.25],
    glowColor: [0.2, 0.05, 0.1],
    mapBrightness: 6,
    diffuse: 1.2
  },
  light: {
    dark: 0,
    baseColor: [1, 1, 1],
    markerColor: [0.75, 0.15, 0.12],
    glowColor: [0.85, 0.8, 0.75],
    mapBrightness: 8,
    diffuse: 2
  }
};

let globe = null;
let phi = 0;
let theta = 0.3;   // slight tilt to show the northern hemisphere better
let pointer = null;
let velocity = 0;
let resumeAutoRotate = 0;

function stopGlobe() {
  if (globe) globe.destroy();
  globe = null;
}

async function startGlobe() {
  const { default: createGlobe } = await import('./vendor/cobe.js');
  if (view !== 'world' || globe) return;

  const places = Object.values(data.places);
  const most = Math.max(...places.map(p => p.qty));
  const theme = GLOBE_THEMES[document.documentElement.classList.contains('light') ? 'light' : 'dark'];

  // Start at the place with the most bottles (COBE shows longitude 270° - phi in the middle)
  phi = (270 - places.find(p => p.qty === most).lon) * Math.PI / 180;
  theta = 0.3;

  globe = createGlobe(canvas, {
    ...theme,
    devicePixelRatio: Math.min(window.devicePixelRatio || 1, 2),
    width: canvas.offsetWidth * 2,
    height: canvas.offsetWidth * 2,
    phi: phi,
    theta: theta,
    mapSamples: 16000,
    markers: places.map(p => ({ location: [p.lat, p.lon], size: Math.max(0.04, (p.qty / most) * 0.14) })),
    opacity: 0.85,
    onRender: (state) => {
      if (!pointer && Date.now() > resumeAutoRotate) phi += 0.003;
      phi += velocity;
      velocity *= 0.96;
      if (Math.abs(velocity) < 0.00001) velocity = 0;
      state.phi = phi;
      state.theta = theta;
      state.width = canvas.offsetWidth * 2;
      state.height = canvas.offsetWidth * 2;
    }
  });
}

// Drag to rotate (X = longitude, Y = latitude)
canvas.addEventListener('pointerdown', (e) => {
  pointer = [e.clientX, e.clientY];
  velocity = 0;
});
window.addEventListener('pointerup', () => {
  if (!pointer) return;
  pointer = null;
  resumeAutoRotate = Date.now() + 1000;
});
window.addEventListener('pointermove', (e) => {
  if (!pointer) return;
  phi += (e.clientX - pointer[0]) * 0.005;
  theta = Math.max(-Math.PI / 2, Math.min(Math.PI / 2, theta + (e.clientY - pointer[1]) * 0.005));
  pointer = [e.clientX, e.clientY];
});

// ── Start ────────────────────────────────────────────────────────────────────

document.getElementById('originMap').addEventListener('click', (e) => {
  const target = e.target.closest('[data-view]');
  if (!target || target.dataset.view === view) return;
  const fromSwitch = viewButtons.contains(target);
  showView(target.dataset.view);
  // The clicked element is gone: keep the keyboard focus on the switch
  if (fromSwitch || target.tagName === 'BUTTON') viewButtons.querySelector('[aria-pressed="true"]').focus();
});

let resizeTimer = null;
window.addEventListener('resize', () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(async () => { if (view !== 'world') renderMap(await regionMap); }, 200);
});

// Called by theme.js: the globe colours are not CSS, and the setting applies at once
window._onThemeApplied = () => { if (view === 'world') { stopGlobe(); startGlobe(); } };
window._onOriginMapChange = () => showView(preferredView());
showView(preferredView());
