// Cellar map page: storage units drawn as rows of round bottle positions.
// Data shape and rules: cellar_map.py. Expects CELLAR, T, INGRESS,
// AUTH_READONLY and theme.js; the scan dialog lives in camera-menu.js.

window.CellarMap = (function() {
  var units = CELLAR.units;
  var wines = CELLAR.wines;
  var focus = null;       // { wine: id } or { unknown: true }: the bottles to point out
  var query = '';         // normalized search text
  var moving = null;      // { u, r, c }: the bottle waiting for its target position
  var current = null;     // { unit, r, c }: the position open in the dialog
  var editing = null;     // unit open in the unit dialog, null while creating one
  var newIds = [];        // units of the last scan, outlined until the next change

  var TYPE_KEYS = {
    'Rotwein': 'rotwein', 'Weisswein': 'weisswein', 'Rosé': 'rose', 'Schaumwein': 'schaumwein',
    'Dessertwein': 'dessertwein', 'Likörwein': 'likoerwein', 'Anderes': 'anderes'
  };
  var LIGHT_TYPES = { weisswein: 1, rose: 1, schaumwein: 1 };
  var SMALL_WORDS = { di: 1, de: 1, del: 1, della: 1, delle: 1, dei: 1, la: 1, le: 1, il: 1, lo: 1,
                      du: 1, des: 1, von: 1, the: 1, of: 1, d: 1, l: 1, e: 1, et: 1, y: 1 };

  function el(id) { return document.getElementById(id); }
  function esc(s) { return escapeHtml(s == null ? '' : String(s)); }

  function norm(s) {
    return String(s == null ? '' : s).toLowerCase().normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  }

  function unitById(id) {
    for (var i = 0; i < units.length; i++) if (units[i].id === id) return units[i];
    return null;
  }

  function wineOf(slot) {
    return slot && slot.wine != null ? wines[slot.wine] || null : null;
  }

  function wineLabel(w) {
    return w.name + (w.year ? ' ' + w.year : '');
  }

  // Two letters that stand for a wine inside its circle.
  function initials(name) {
    var words = norm(name).split(' ').filter(function(w) { return w && !SMALL_WORDS[w]; });
    if (!words.length) return '';
    if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
    return (words[0][0] + words[1][0]).toUpperCase();
  }

  function slotColors(w) {
    var key = TYPE_KEYS[w.type] || 'anderes';
    return '--slot: var(--wine-' + key + '); --slot-ink: ' + (LIGHT_TYPES[key] ? '#333' : '#fff') + ';';
  }

  function positionText(r, c) {
    return T.cellar_position.replace('{row}', r + 1).replace('{col}', c + 1);
  }

  function placedCounts() {
    var counts = {};
    units.forEach(function(unit) {
      unit.rows.forEach(function(row) {
        row.forEach(function(slot) {
          if (slot && slot.wine != null) counts[slot.wine] = (counts[slot.wine] || 0) + 1;
        });
      });
    });
    return counts;
  }

  function isHit(slot) {
    if (!slot) return false;
    var w = wineOf(slot);
    if (focus) return focus.unknown ? !w : slot.wine === focus.wine;
    if (!query) return false;
    var hay = norm((w ? [w.name, w.producer, w.year, T['wine_type_' + w.type]].join(' ') : '') + ' ' + (slot.text || ''));
    return query.split(' ').every(function(term) { return hay.indexOf(term) >= 0; });
  }

  // ── Rendering ──────────────────────────────────────────────────────────────
  function slotHtml(unit, r, c) {
    var slot = unit.rows[r][c];
    var w = wineOf(slot);
    var cls = 'slot', style = '', text = '', label = positionText(r, c) + ': ';
    if (!slot) {
      cls += ' is-empty';
      label += T.cellar_slot_empty;
    } else if (!w) {
      cls += ' is-unknown';
      text = '?';
      label += T.cellar_slot_unknown;
    } else {
      cls += slot.guess ? ' is-guess' : ' is-linked';
      style = slotColors(w);
      text = initials(w.name);
      label += (slot.guess ? T.cellar_slot_guess + ' ' : '') + wineLabel(w);
    }
    if (isHit(slot)) cls += ' is-hit';
    if (moving && moving.u === unit.id && moving.r === r && moving.c === c) cls += ' is-source';
    return '<button type="button" class="' + cls + '" style="' + style + '" data-u="' + unit.id + '" data-r="' + r
         + '" data-c="' + c + '" aria-label="' + esc(label) + '" title="' + esc(label) + '">' + esc(text) + '</button>';
  }

  function legendHtml(unit) {
    var byWine = {}, order = [], unknown = 0;
    unit.rows.forEach(function(row) {
      row.forEach(function(slot) {
        if (!slot) return;
        if (!wineOf(slot)) { unknown++; return; }
        if (!byWine[slot.wine]) { byWine[slot.wine] = { count: 0, guess: false }; order.push(slot.wine); }
        byWine[slot.wine].count++;
        if (slot.guess) byWine[slot.wine].guess = true;
      });
    });
    order.sort(function(a, b) { return wines[a].name.localeCompare(wines[b].name); });
    var html = order.map(function(id) {
      var w = wines[id], entry = byWine[id];
      var active = focus && focus.wine === id;
      return '<li><button type="button" class="legend-item' + (active ? ' is-active' : '') + '" data-focus-wine="' + id + '"'
           + ' aria-pressed="' + (active ? 'true' : 'false') + '">'
           + '<span class="legend-dot" style="' + slotColors(w) + '">' + esc(initials(w.name)) + '</span>'
           + '<span class="legend-name">' + esc(w.name) + (w.year ? '<small>' + w.year + '</small>' : '')
           + (entry.guess ? '<small>' + esc(T.cellar_legend_guess) + '</small>' : '') + '</span>'
           + '<span class="legend-count">&times;' + entry.count + '</span></button></li>';
    }).join('');
    if (unknown) {
      var on = focus && focus.unknown;
      html += '<li><button type="button" class="legend-item' + (on ? ' is-active' : '') + '" data-focus-unknown="1"'
            + ' aria-pressed="' + (on ? 'true' : 'false') + '">'
            + '<span class="legend-dot is-unknown">?</span>'
            + '<span class="legend-name">' + esc(T.cellar_legend_unknown) + '</span>'
            + '<span class="legend-count">&times;' + unknown + '</span></button></li>';
    }
    return html ? '<ul class="rack-legend">' + html + '</ul>' : '';
  }

  function unitHtml(unit) {
    var cols = 1, slots = 0, bottles = 0;
    unit.rows.forEach(function(row) {
      cols = Math.max(cols, row.length);
      row.forEach(function(slot) { slots++; if (slot) bottles++; });
    });
    var summary = T['cellar_kind_' + unit.kind] + ' · '
      + T.cellar_count.replace('{bottles}', bottles).replace('{free}', slots - bottles);
    var html = '<section class="cellar-unit' + (newIds.indexOf(unit.id) >= 0 ? ' is-new' : '') + '" id="unit-' + unit.id + '">'
      + '<div class="cellar-unit-head"><div class="cellar-unit-title"><h2>' + esc(unit.name) + '</h2><p>' + esc(summary) + '</p></div>';
    if (unit.photo) {
      html += '<button type="button" class="cellar-unit-photo" data-photo="' + esc(unit.photo) + '" title="' + esc(T.cellar_unit_photo)
            + '" aria-label="' + esc(T.cellar_unit_photo) + '"><img src="' + photoUrl(unit.photo) + '" alt="" loading="lazy"></button>';
    }
    if (!AUTH_READONLY) {
      html += '<button type="button" class="icon-btn" data-unit-menu="' + unit.id + '" title="' + esc(T.cellar_unit_menu)
            + '" aria-label="' + esc(T.cellar_unit_menu) + '"><i class="lucide lucide-pencil"></i></button>';
    }
    html += '</div><div class="rack" style="--cols: ' + cols + '">';
    unit.rows.forEach(function(row, r) {
      html += '<div class="rack-row">' + row.map(function(_, c) { return slotHtml(unit, r, c); }).join('') + '</div>';
    });
    return html + '</div>' + legendHtml(unit) + '</section>';
  }

  function render() {
    var root = el('cellarUnits');
    if (focus && focus.wine != null && !wines[focus.wine]) focus = null;
    el('cellarEmpty').hidden = units.length > 0;
    el('cellarToolbar').hidden = units.length === 0;
    var fab = el('cellarScanFab');
    if (fab) fab.hidden = units.length === 0;
    root.innerHTML = units.map(unitHtml).join('');
    root.classList.toggle('is-filtering', !!(focus || query));
    root.classList.toggle('is-moving', !!moving);

    var bar = el('cellarFocus');
    bar.hidden = !(focus || moving);
    if (moving) {
      el('cellarFocusText').textContent = T.cellar_move_hint;
      el('cellarFocusCount').textContent = '';
      el('cellarFocusClear').textContent = T.btn_cancel;
    } else if (focus) {
      el('cellarFocusText').textContent = focus.unknown ? T.cellar_legend_unknown : wineLabel(wines[focus.wine]);
      el('cellarFocusCount').textContent = '× ' + root.querySelectorAll('.slot.is-hit').length;
      el('cellarFocusClear').textContent = T.btn_close;
    }
  }

  function showFirstHit() {
    var hit = el('cellarUnits').querySelector('.slot.is-hit');
    if (hit) hit.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }

  // ── Server ─────────────────────────────────────────────────────────────────
  function api(method, path, body) {
    var options = { method: method, headers: { 'X-Requested-With': 'XMLHttpRequest' } };
    if (body) {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }
    return fetch(INGRESS + path, options).then(function(r) { return r.json(); });
  }

  function reload() {
    return api('GET', '/api/cellar').then(function(data) {
      if (!data.ok) return;
      units = data.units;
      wines = data.wines;
      render();
    });
  }

  // Draw the change at once, then store it; a failed save restores the server state.
  function saveUnits(changed) {
    newIds = [];
    render();
    var chain = Promise.resolve();
    changed.forEach(function(unit) {
      chain = chain.then(function() {
        return api('PUT', '/api/cellar/units/' + unit.id, { rows: unit.rows });
      }).then(function(data) {
        if (!data.ok) throw new Error(data.error);
      });
    });
    return chain.catch(function() {
      appToast(T.cellar_save_failed, 'error');
      return reload();
    });
  }

  // ── Slot dialog ────────────────────────────────────────────────────────────
  function actionButton(action, label, cls) {
    return '<button type="button" class="' + (cls || 'btn-cancel') + '" data-act="' + action + '">' + esc(label) + '</button>';
  }

  function openSlot(unit, r, c) {
    var slot = unit.rows[r][c];
    var w = wineOf(slot);
    current = { unit: unit, r: r, c: c };
    el('slotModalTitle').textContent = unit.name;

    var html = '<p class="slot-where">' + esc(positionText(r, c)) + '</p>';
    if (w) {
      html += '<div class="slot-wine">'
            + (w.image ? '<img class="slot-wine-thumb" src="' + photoUrl(w.image) + '" alt="">' : '')
            + '<div><div class="slot-wine-meta">' + (slot.guess ? esc(T.cellar_slot_guess) : '') + '</div>'
            + '<div class="slot-wine-name">' + esc(w.name) + '</div>'
            + '<div class="slot-wine-meta">' + esc([w.producer, w.year, T['wine_type_' + w.type]].filter(Boolean).join(' · ')) + '</div>'
            + '</div></div>';
    } else {
      html += '<div class="slot-wine-name">' + esc(slot ? T.cellar_slot_unknown : T.cellar_slot_empty) + '</div>';
    }
    if (slot && slot.text) {
      html += '<p class="slot-read">' + esc(T.cellar_read_on_label) + ': <b>' + esc(slot.text) + '</b></p>';
    }

    if (AUTH_READONLY) {
      if (w) html += '<div class="slot-actions">' + actionButton('open', T.cellar_open_wine, 'btn-submit') + '</div>';
    } else {
      var actions = '';
      if (w && slot.guess) actions += actionButton('confirm', T.cellar_confirm, 'btn-submit');
      if (w) actions += actionButton('open', T.cellar_open_wine) + actionButton('change', T.cellar_change_wine);
      if (slot) actions += actionButton('move', T.cellar_move) + actionButton('remove', T.cellar_remove_bottle);
      else actions += actionButton('unknown', T.cellar_put_unknown);
      html += '<div id="winePick"' + (w ? ' hidden' : '') + '>'
            + '<input type="text" id="winePickSearch" placeholder="' + esc(T.cellar_choose_wine) + '" aria-label="' + esc(T.cellar_choose_wine) + '" autocomplete="off">'
            + '<div class="wine-pick-list" id="winePickList"></div></div>'
            + '<div class="slot-actions">' + actions + '</div>'
            + '<details class="slot-structure"><summary>' + esc(T.cellar_structure) + ' <i class="lucide lucide-chevron-down"></i></summary>'
            + '<div class="slot-actions">'
            + actionButton('row-above', T.cellar_row_above) + actionButton('row-below', T.cellar_row_below)
            + actionButton('slot-add', T.cellar_slot_add) + actionButton('slot-remove', T.cellar_slot_remove)
            + actionButton('row-remove', T.cellar_row_remove)
            + '</div></details>';
    }
    el('slotModalBody').innerHTML = html;
    if (!AUTH_READONLY) renderPicker('');
    openModal('slotModal');
  }

  function pickItemHtml(id, placed) {
    var w = wines[id];
    return '<button type="button" class="wine-pick-item" data-pick="' + id + '">'
         + '<span class="legend-dot" style="' + slotColors(w) + '">' + esc(initials(w.name)) + '</span>'
         + '<span class="legend-name">' + esc(w.name) + (w.year ? '<small>' + w.year + '</small>' : '')
         + (w.producer ? '<small>' + esc(w.producer) + '</small>' : '') + '</span>'
         + '<span class="legend-count">' + (placed[id] || 0) + '/' + w.quantity + '</span></button>';
  }

  // Wines for the open position: what the label text suggests, then wines that
  // still have bottles without a place, then the rest.
  function renderPicker(filter) {
    if (!current) return;
    var placed = placedCounts();
    var slot = current.unit.rows[current.r][current.c];
    var terms = norm(filter).split(' ').filter(Boolean);
    var read = slot && slot.text ? norm(slot.text).split(' ').filter(function(t) { return t.length >= 4; }) : [];
    var groups = { read: [], free: [], placed: [] };
    Object.keys(wines).forEach(function(key) {
      var id = Number(key), w = wines[key];
      if (w.quantity <= 0 && !placed[id]) return;
      var hay = norm([w.name, w.producer, w.year].join(' '));
      if (!terms.every(function(t) { return hay.indexOf(t) >= 0; })) return;
      var words = hay.split(' ');
      var suggested = !terms.length && read.some(function(t) {
        return words.some(function(word) { return word.length >= 4 && (word.indexOf(t) >= 0 || t.indexOf(word) >= 0); });
      });
      if (suggested) groups.read.push(id);
      else if ((placed[id] || 0) < w.quantity) groups.free.push(id);
      else groups.placed.push(id);
    });
    var labels = { read: T.cellar_read_on_label, free: T.cellar_not_placed, placed: T.cellar_placed };
    var html = '';
    ['read', 'free', 'placed'].forEach(function(name) {
      var ids = groups[name];
      if (!ids.length) return;
      ids.sort(function(a, b) { return wines[a].name.localeCompare(wines[b].name); });
      html += '<div class="wine-pick-group">' + esc(labels[name]) + '</div>'
            + ids.map(function(id) { return pickItemHtml(id, placed); }).join('');
    });
    el('winePickList').innerHTML = html || '<div class="wine-pick-empty">' + esc(T.cellar_no_match) + '</div>';
  }

  function slotAction(action) {
    var unit = current.unit, r = current.r, c = current.c;
    var row = unit.rows[r], slot = row[c];
    if (action === 'open') {
      closeModal('slotModal');
      openWineById(slot.wine);
      return;
    }
    if (action === 'change') {
      el('winePick').hidden = false;
      el('winePickSearch').focus();
      return;
    }
    if (action === 'move') {
      moving = { u: unit.id, r: r, c: c };
      closeModal('slotModal');
      render();
      return;
    }
    if (action === 'confirm') {
      delete slot.guess;
      slot.by = 'user';
    } else if (action === 'remove') {
      row[c] = null;
    } else if (action === 'unknown') {
      row[c] = { by: 'user' };
    } else if (action === 'row-above' || action === 'row-below') {
      var empty = row.map(function() { return null; });
      unit.rows.splice(action === 'row-above' ? r : r + 1, 0, empty);
    } else if (action === 'slot-add') {
      row.splice(c + 1, 0, null);
    } else if (action === 'slot-remove') {
      if (row.length > 1) row.splice(c, 1);
      else if (unit.rows.length > 1) unit.rows.splice(r, 1);
      else return;
    } else if (action === 'row-remove') {
      if (unit.rows.length < 2) return;
      unit.rows.splice(r, 1);
    }
    closeModal('slotModal');
    saveUnits([unit]);
  }

  function pickWine(id) {
    var row = current.unit.rows[current.r], old = row[current.c];
    var slot = { wine: id, by: 'user' };
    if (old && old.text) slot.text = old.text;
    row[current.c] = slot;
    closeModal('slotModal');
    saveUnits([current.unit]);
  }

  function finishMove(target, r, c) {
    var source = unitById(moving.u);
    var from = moving;
    moving = null;
    if (!source || (source === target && from.r === r && from.c === c)) { render(); return; }
    var bottle = source.rows[from.r][from.c];
    if (bottle && bottle.wine != null) bottle.by = 'user';
    source.rows[from.r][from.c] = target.rows[r][c];
    target.rows[r][c] = bottle;
    saveUnits(source === target ? [source] : [source, target]);
  }

  // ── Unit dialog ────────────────────────────────────────────────────────────
  function linkHtml(action, icon, label, cls) {
    return '<button type="button" class="legend-item' + (cls ? ' ' + cls : '') + '" data-unit-act="' + action + '">'
         + '<i class="lucide lucide-' + icon + '"></i><span class="legend-name">' + esc(label) + '</span></button>';
  }

  function openUnit(unit) {
    editing = unit || null;
    el('unitModalTitle').textContent = unit ? T.cellar_unit_menu : T.cellar_new_unit_title;
    el('unitSubmit').textContent = unit ? T.btn_save_settings : T.cellar_create;
    el('unitName').value = unit ? unit.name : '';
    el('unitKind').value = unit ? unit.kind : 'rack';
    Array.prototype.forEach.call(document.querySelectorAll('#unitForm .unit-size'), function(label) {
      label.hidden = !!unit;
    });
    var links = '';
    if (unit) {
      var index = units.indexOf(unit);
      links += linkHtml('rescan', 'camera', T.cellar_unit_rescan);
      if (index > 0) links += linkHtml('up', 'chevron-up', T.cellar_unit_up);
      if (index < units.length - 1) links += linkHtml('down', 'chevron-down', T.cellar_unit_down);
      links += linkHtml('delete', 'trash-2', T.cellar_unit_delete, 'is-danger');
    }
    el('unitLinks').innerHTML = links;
    openModal('unitModal');
    if (!unit) el('unitName').focus();
  }

  function submitUnit(e) {
    e.preventDefault();
    var body = { name: el('unitName').value, kind: el('unitKind').value };
    var request;
    if (editing) {
      request = api('PUT', '/api/cellar/units/' + editing.id, body);
    } else {
      body.rows = parseInt(el('unitRows').value, 10) || 3;
      body.cols = parseInt(el('unitCols').value, 10) || 6;
      request = api('POST', '/api/cellar/units', body);
    }
    request.then(function(data) {
      if (!data.ok) throw new Error(data.error);
      closeModal('unitModal');
      units = data.units;
      newIds = data.id ? [data.id] : [];
      render();
      if (data.id) el('unit-' + data.id).scrollIntoView({ block: 'center', behavior: 'smooth' });
    }).catch(function() { appToast(T.cellar_save_failed, 'error'); });
    return false;
  }

  function unitAction(action) {
    var unit = editing;
    closeModal('unitModal');
    if (action === 'rescan') {
      openCellarScan(unit.id);
    } else if (action === 'up' || action === 'down') {
      api('POST', '/api/cellar/units/' + unit.id + '/move', { by: action === 'up' ? -1 : 1 }).then(function(data) {
        if (data.ok) { units = data.units; render(); }
      });
    } else if (action === 'delete') {
      appConfirm(T.cellar_unit_delete_confirm, { okLabel: T.btn_delete }).then(function(yes) {
        if (!yes) return;
        api('DELETE', '/api/cellar/units/' + unit.id).then(function(data) {
          if (data.ok) { units = data.units; render(); }
          else appToast(T.cellar_save_failed, 'error');
        });
      });
    }
  }

  // ── Scan result ────────────────────────────────────────────────────────────
  function toast(message, undo) {
    var box = document.createElement('div');
    box.className = 'app-toast cellar-toast';
    var text = document.createElement('span');
    text.textContent = message;
    box.appendChild(text);
    if (undo) {
      var button = document.createElement('button');
      button.type = 'button';
      button.textContent = T.btn_undo;
      button.onclick = function() { box.remove(); undo(); };
      box.appendChild(button);
    }
    document.body.appendChild(box);
    setTimeout(function() {
      box.style.opacity = '0';
      setTimeout(function() { box.remove(); }, 400);
    }, undo ? 8000 : 3000);
  }

  // previous: the rows of the updated unit before the scan, for undo.
  function announceScan(created, found, updated, previous) {
    newIds = updated ? [updated] : created.slice();
    render();
    var first = newIds.length && el('unit-' + newIds[0]);
    if (first) first.scrollIntoView({ block: 'start', behavior: 'smooth' });
    var message = (updated ? T.cellar_scan_updated : T.cellar_scan_done)
      .replace('{units}', found.units).replace('{bottles}', found.bottles)
      .replace('{linked}', found.linked + found.guess);
    var undo = null;
    if (created.length) {
      undo = function() {
        var chain = Promise.resolve();
        created.forEach(function(id) {
          chain = chain.then(function() { return api('DELETE', '/api/cellar/units/' + id); });
        });
        chain.then(reload, reload);
      };
    } else if (updated && previous) {
      undo = function() {
        api('PUT', '/api/cellar/units/' + updated, { rows: previous }).then(reload, reload);
      };
    }
    toast(message, undo);
  }

  function onScan(data) {
    var before = data.updated ? unitById(data.updated) : null;
    var previous = before ? before.rows : null;
    units = data.units;
    wines = data.wines;
    announceScan(data.created || [], data.found, data.updated, previous);
  }

  // ── Events ─────────────────────────────────────────────────────────────────
  function setFocus(next) {
    focus = next;
    query = '';
    el('cellarSearch').value = '';
    moving = null;
    render();
    if (focus) showFirstHit();
  }

  el('cellarUnits').addEventListener('click', function(e) {
    var target = e.target.closest('button');
    if (!target) return;
    if (target.classList.contains('slot')) {
      var unit = unitById(Number(target.dataset.u));
      var r = Number(target.dataset.r), c = Number(target.dataset.c);
      if (!unit) return;
      if (moving) finishMove(unit, r, c);
      else if (!AUTH_READONLY || wineOf(unit.rows[r][c])) openSlot(unit, r, c);
    } else if (target.dataset.focusWine) {
      var id = Number(target.dataset.focusWine);
      setFocus(focus && focus.wine === id ? null : { wine: id });
    } else if (target.dataset.focusUnknown) {
      setFocus(focus && focus.unknown ? null : { unknown: true });
    } else if (target.dataset.photo) {
      openLightbox(photoUrl(target.dataset.photo));
    } else if (target.dataset.unitMenu) {
      openUnit(unitById(Number(target.dataset.unitMenu)));
    }
  });

  el('slotModalBody').addEventListener('click', function(e) {
    var target = e.target.closest('button');
    if (!target || !current) return;
    if (target.dataset.act) slotAction(target.dataset.act);
    else if (target.dataset.pick) pickWine(Number(target.dataset.pick));
  });
  el('slotModalBody').addEventListener('input', function(e) {
    if (e.target.id === 'winePickSearch') renderPicker(e.target.value);
  });
  el('unitLinks').addEventListener('click', function(e) {
    var target = e.target.closest('button');
    if (target && target.dataset.unitAct) unitAction(target.dataset.unitAct);
  });

  el('cellarSearch').addEventListener('input', function() {
    focus = null;
    query = norm(this.value);
    render();
    if (query) showFirstHit();
  });
  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape' && moving) { moving = null; render(); }
  });

  // ── Start ──────────────────────────────────────────────────────────────────
  (function start() {
    var params = new URLSearchParams(window.location.search);
    var wineId = Number(params.get('wine'));
    if (wineId && wines[wineId]) focus = { wine: wineId };
    if (params.has('wine')) history.replaceState(null, '', window.location.pathname);

    var scan = null;
    try {
      scan = JSON.parse(sessionStorage.getItem('cellarScan') || 'null');
      sessionStorage.removeItem('cellarScan');
    } catch (e) {}
    if (scan && scan.found) {
      announceScan((scan.created || []).filter(unitById), scan.found, null);
    } else {
      render();
      if (focus) showFirstHit();
    }
  })();

  return {
    onScan: onScan,
    submitUnit: submitUnit,
    openNewUnit: function() { openUnit(null); },
    clearSearch: function() { el('cellarSearch').value = ''; query = ''; render(); },
    clearFocus: function() { setFocus(null); }
  };
})();
