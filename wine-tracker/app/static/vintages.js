/**
 * vintages.js - Vintages of the same wine in the wine details, on every page.
 *
 * Each vintage stays a wine of its own; `wine.vintages` lists all vintages of
 * a wine, itself included, and is empty if there are no others.
 * index.html groups the cellar views and provides setVintageGroups().
 */

/* global T, AUTH_READONLY, _apiBase, appToast, escapeHtml */
/* global openModal, closeModal, openViewModal, openWineById */

// Button for one vintage ({id, year, quantity, bottle_format}); onSelect is a global function name
function vintageChipHtml(v, active, onSelect) {
  var format = parseFloat(v.bottle_format) || 0.75;
  return '<button type="button" class="vintage-chip' + (active ? ' active' : '') + (v.quantity > 0 ? '' : ' empty') + '"'
       + ' aria-pressed="' + active + '" onclick="event.stopPropagation(); ' + onSelect + '(' + Number(v.id) + ')">'
       + escapeHtml(String(v.year || T.vintage_none)) + (format === 0.75 ? '' : ' · ' + format + ' l')
       + ' <span>x ' + v.quantity + '</span></button>';
}

// "Vintages" section of the wine details
function vintagesHtml(w) {
  var vintages = w.vintages || [];
  if (!vintages.length && AUTH_READONLY) return '';
  var html = '<div class="view-vintages">';
  if (vintages.length) html += '<span class="view-label">' + escapeHtml(T.vintages) + '</span>';
  html += vintages.map(function(v) { return vintageChipHtml(v, v.id === w.id, 'openWineById'); }).join('');
  if (!AUTH_READONLY) {
    html += '<button type="button" class="vintage-chip vintage-link" onclick="openVintageLink()">'
          + '<i class="lucide lucide-link"></i> ' + escapeHtml(T.vintage_link) + '</button>';
    if (vintages.length) {
      html += '<button type="button" class="vintage-chip vintage-link" onclick="unlinkVintage()"'
            + ' title="' + escapeHtml(T.vintage_unlink) + '" aria-label="' + escapeHtml(T.vintage_unlink) + '">'
            + '<i class="lucide lucide-unlink"></i></button>';
    }
  }
  return html + '</div>';
}

function _vintageRequest(method, body) {
  return fetch(_apiBase() + '/api/wine/' + window._viewWineId + '/vintages', {
    method: method,
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: body && JSON.stringify(body)
  })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      if (!data.ok) throw new Error(data.error);
      return data;
    });
}

function _saveVintages(method, body) {
  _vintageRequest(method, body)
    .then(function(data) {
      closeModal('vintageLinkModal');
      openViewModal(data.wine.id, data.wine);
      if (window.setVintageGroups) window.setVintageGroups(data.groups);
    })
    .catch(function() { appToast(T.toast_save_failed, 'error'); });
}

function linkVintage(otherId) { _saveVintages('POST', { other_id: otherId }); }
function unlinkVintage() { _saveVintages('DELETE'); }

// ── Picker for the wine to link ──────────────────────────────────────────────
var _vintageCandidates = [];

function openVintageLink() {
  _vintageRequest('GET')
    .then(function(data) {
      _vintageCandidates = data.candidates;
      document.getElementById('vintageLinkSearch').value = '';
      renderVintageCandidates();
      openModal('vintageLinkModal');
    })
    .catch(function() { appToast(T.toast_save_failed, 'error'); });
}

function renderVintageCandidates() {
  var words = document.getElementById('vintageLinkSearch').value.toLowerCase().split(/\s+/);
  document.getElementById('vintageLinkList').innerHTML = _vintageCandidates.filter(function(c) {
    var text = [c.name, c.producer, c.year].join(' ').toLowerCase();
    return words.every(function(word) { return text.indexOf(word) !== -1; });
  }).map(function(c) {
    return '<button type="button" onclick="linkVintage(' + Number(c.id) + ')">'
         + '<strong>' + escapeHtml(c.name) + '</strong>'
         + '<span>' + escapeHtml([c.year || T.vintage_none, c.producer].filter(Boolean).join(' · ')) + '</span></button>';
  }).join('') || '<p>' + escapeHtml(T.empty_no_results) + '</p>';
}
