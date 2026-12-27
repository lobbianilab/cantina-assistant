// Camera button: quick photo actions, and the dialog that turns photos of the
// cellar into the cellar map. Expects T, INGRESS, window.CAMERA and theme.js.

// ── Menu ─────────────────────────────────────────────────────────────────────
function toggleCameraMenu(e) {
  if (e) e.stopPropagation();
  var menu = document.getElementById('cameraMenu');
  if (menu.hidden) {
    menu.hidden = false;
    document.getElementById('cameraFab').setAttribute('aria-expanded', 'true');
    var first = menu.querySelector('.camera-menu-item');
    if (first) first.focus();
  } else {
    closeCameraMenu();
  }
}

function closeCameraMenu() {
  var menu = document.getElementById('cameraMenu');
  if (!menu || menu.hidden) return false;
  menu.hidden = true;
  document.getElementById('cameraFab').setAttribute('aria-expanded', 'false');
  return true;
}

document.addEventListener('click', function(e) {
  var menu = document.getElementById('cameraMenu');
  if (menu && !menu.hidden && !menu.contains(e.target)) closeCameraMenu();
});
document.addEventListener('keydown', function(e) {
  if (e.key !== 'Escape') return;
  if (closeCameraMenu()) {
    e.stopPropagation();
    document.getElementById('cameraFab').focus();
  }
}, true);

// New wine straight from a label photo: the add dialog on its AI step.
function cameraNewWine() {
  if (typeof openWineModal !== 'function') return;
  openWineModal();
  if (typeof onSourceAi === 'function') onSourceAi();
}

// ── Cellar scan dialog ───────────────────────────────────────────────────────
var _scan = { photos: [], unitId: null, busy: false };

// unitId: update that unit from a new photo instead of adding units.
function openCellarScan(unitId) {
  if (!window.CAMERA.ai) {
    appToast(T.cellar_scan_no_ai, 'error');
    return;
  }
  _scan = { photos: [], unitId: unitId || null, busy: false };
  document.getElementById('scanModalTitle').textContent = unitId ? T.cellar_unit_rescan : T.camera_scan_cellar;
  document.getElementById('cellarScanHint').hidden = !!unitId;      // the hint is about several photos
  _renderScanPhotos();
  _setScanBusy(false);
  openModal('scanModal');
  // Straight to the camera or the gallery: this still runs inside the tap.
  document.getElementById('cellarScanFileInput').click();
}

function closeCellarScan() {
  if (_scan.busy) return;
  closeModal('scanModal');
  _scan.photos.forEach(function(p) { URL.revokeObjectURL(p.url); });
  _scan.photos = [];
}

function _scanLimit() {
  return _scan.unitId ? 1 : window.CAMERA.maxPhotos;
}

function addScanPhotos(input) {
  var files = Array.prototype.slice.call(input.files || []);
  input.value = '';
  var room = _scanLimit() - _scan.photos.length;
  if (_scan.unitId && files.length) {           // one unit, one photo: the new one replaces it
    _scan.photos.forEach(function(p) { URL.revokeObjectURL(p.url); });
    _scan.photos = [];
    room = 1;
  }
  if (files.length > room) appToast(T.cellar_scan_too_many.replace('{n}', _scanLimit()), 'error');
  files.slice(0, Math.max(room, 0)).forEach(function(file) {
    if (!/^image\//.test(file.type)) return;
    _scan.photos.push({ file: file, url: URL.createObjectURL(file) });
  });
  _renderScanPhotos();
}

function removeScanPhoto(index) {
  if (_scan.busy) return;
  var removed = _scan.photos.splice(index, 1)[0];
  if (removed) URL.revokeObjectURL(removed.url);
  _renderScanPhotos();
}

function _renderScanPhotos() {
  var html = _scan.photos.map(function(p, i) {
    return '<div class="scan-photo"><img src="' + p.url + '" alt="">'
         + '<button type="button" class="scan-photo-remove" aria-label="' + escapeHtml(T.btn_delete) + '"'
         + ' onclick="removeScanPhoto(' + i + ')">&times;</button></div>';
  }).join('');
  if (_scan.photos.length < _scanLimit()) {
    html += '<button type="button" class="scan-photo-add" aria-label="' + escapeHtml(T.cellar_scan_btn) + '"'
          + ' title="' + escapeHtml(T.cellar_scan_btn) + '"'
          + ' onclick="document.getElementById(\'cellarScanFileInput\').click()"><i class="lucide lucide-camera"></i></button>';
  }
  document.getElementById('scanPhotos').innerHTML = html;
  document.getElementById('scanStartBtn').disabled = _scan.busy || !_scan.photos.length;
}

function _setScanBusy(busy) {
  _scan.busy = busy;
  document.getElementById('scanStatus').hidden = !busy;
  document.getElementById('scanStartBtn').disabled = busy || !_scan.photos.length;
}

// Phone photos are far larger than the model needs: shrink before the upload.
function _shrinkPhoto(file) {
  var MAX = 1800;
  return new Promise(function(resolve) {
    if (!window.createImageBitmap) return resolve(file);
    createImageBitmap(file, { imageOrientation: 'from-image' }).then(function(bitmap) {
      var scale = Math.min(1, MAX / Math.max(bitmap.width, bitmap.height));
      if (scale === 1 && file.size < 1500000) return resolve(file);
      var canvas = document.createElement('canvas');
      canvas.width = Math.round(bitmap.width * scale);
      canvas.height = Math.round(bitmap.height * scale);
      canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      canvas.toBlob(function(blob) {
        resolve(blob ? new File([blob], 'cellar.jpg', { type: 'image/jpeg' }) : file);
      }, 'image/jpeg', 0.85);
    }).catch(function() { resolve(file); });
  });
}

function startCellarScan() {
  if (_scan.busy || !_scan.photos.length) return;
  _setScanBusy(true);
  Promise.all(_scan.photos.map(function(p) { return _shrinkPhoto(p.file); }))
    .then(function(files) {
      var body = new FormData();
      files.forEach(function(f) { body.append('photos', f, f.name || 'cellar.jpg'); });
      if (_scan.unitId) body.append('unit_id', _scan.unitId);
      return fetch(INGRESS + '/api/cellar/scan', { method: 'POST', body: body });
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      _setScanBusy(false);
      if (!data.ok) {
        appToast(data.error === 'no_api_key' ? T.cellar_scan_no_ai : T.cellar_scan_failed, 'error');
        return;
      }
      if (!data.found.units) {            // nothing recognised: the photos stay for another try
        appToast(T.cellar_scan_none, 'error');
        return;
      }
      closeCellarScan();
      if (window.CellarMap) {
        window.CellarMap.onScan(data);
      } else {
        try { sessionStorage.setItem('cellarScan', JSON.stringify({ created: data.created, found: data.found })); } catch (e) {}
        window.location.href = INGRESS + '/cellar';
      }
    })
    .catch(function() {
      _setScanBusy(false);
      appToast(T.cellar_scan_failed, 'error');
    });
}
