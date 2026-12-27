/**
 * ai-scan.js - Takes the photos for the AI label scan and shows the lot hint.
 *
 * On a phone the scan asks for the front label, then for the back label, which
 * can be skipped, and sends both in one analysis. Where the browser allows it
 * (HTTPS or localhost) the photos are taken with a live camera in the page, so
 * the camera stays open between the two shots. Otherwise the device camera is
 * used, which a page can only open on a tap: one tap per photo.
 * On a desktop there is one file picker that takes one or two files.
 *
 * Expects _wine_edit_modal.html (populateFormFromAi) and wine-modal.js (setAiPhotos).
 */

/* global T, INGRESS, appToast, populateFormFromAi, setAiPhotos */

var SCAN_CAMERA_PREF = 'scanCamera';   // localStorage: 'system' keeps to the device camera
var SCAN_STILL_TIMEOUT = 2500;         // ms to wait for a full-resolution still

// step: 'front' | 'back' | 'busy' | null (closed); run: ignores results of an older scan
var scan = { photos: [], step: null, live: false, stream: null, run: 0 };

function scanIsPhone() {
  return (window.matchMedia && window.matchMedia('(pointer: coarse)').matches) || navigator.maxTouchPoints > 0;
}

function scanCanGoLive() {
  return scanIsPhone() && window.isSecureContext &&
    !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
}

function scanPrefersSystemCamera() {
  try { return localStorage.getItem(SCAN_CAMERA_PREF) === 'system'; } catch (e) { return false; }
}

function scanShow(id, visible) {
  document.getElementById(id).hidden = !visible;
}

// ── Steps ─────────────────────────────────────────────────────────────────────

function scanStart() {
  scanStop();
  scan.photos = [];
  scan.step = 'front';
  var input = document.getElementById('scanFileInput');
  input.value = '';
  if (scanIsPhone()) {
    input.multiple = false;
    input.setAttribute('capture', 'environment');
  } else {
    input.multiple = true;
    input.removeAttribute('capture');
  }
  scanShow('aiLoading', false);
  scanShow('aiError', false);
  scanRender();
  if (scanCanGoLive() && !scanPrefersSystemCamera()) scanGoLive();
}

function scanRender() {
  var back = scan.step === 'back';
  var taking = scan.step === 'front' || back;
  document.getElementById('scanTitle').textContent = back ? T.scan_back_title : T.ai_step_title;
  document.getElementById('scanHint').textContent = back ? T.scan_back_hint : T.ai_step_subtitle;
  document.getElementById('scanUploadLabel').textContent = back ? T.scan_back_btn : T.ai_upload_btn;

  var shots = document.getElementById('scanShots');
  shots.textContent = '';
  scan.photos.forEach(function(photo) {
    var img = document.createElement('img');
    img.src = photo.url;
    img.alt = '';
    shots.appendChild(img);
  });
  shots.hidden = !scan.photos.length;

  scanShow('scanCamera', taking && scan.live);
  scanShow('aiUploadArea', taking && !scan.live);
  scanShow('scanActions', back);

  var source = document.getElementById('scanSourceBtn');
  source.hidden = !(taking && scanCanGoLive());
  source.textContent = scan.live ? T.scan_system_camera : T.scan_app_camera;
}

function scanAddPhoto(blob) {
  if (!blob || scan.photos.length >= 2) return;
  scan.photos.push({ blob: blob, url: URL.createObjectURL(blob) });
  if (scan.step === 'front' && scanIsPhone()) {
    scan.step = 'back';
    scanRender();
    // Reopens the device camera where the browser lets a page do that
    // without a tap; elsewhere the big button is one tap away.
    if (!scan.live) {
      try { document.getElementById('scanFileInput').click(); } catch (e) { /* needs a tap */ }
    }
  } else {
    scanAnalyze();
  }
}

function scanFilesPicked(input) {
  var files = Array.from(input.files).slice(0, 2 - scan.photos.length);
  input.value = '';
  if (!files.length) return;
  if (scanIsPhone()) {
    scanAddPhoto(files[0]);
  } else {
    files.forEach(function(file) {
      scan.photos.push({ blob: file, url: URL.createObjectURL(file) });
    });
    scanAnalyze();
  }
}

function scanSkipBack() {
  if (scan.step === 'back') scanAnalyze();
}

// ── Live camera ───────────────────────────────────────────────────────────────

function scanGoLive() {
  var run = scan.run;
  navigator.mediaDevices.getUserMedia({
    audio: false,
    video: { facingMode: { ideal: 'environment' }, width: { ideal: 2560 }, height: { ideal: 1440 } }
  }).then(function(stream) {
    var taking = scan.step === 'front' || scan.step === 'back';
    if (run !== scan.run || !taking) {
      stream.getTracks().forEach(function(track) { track.stop(); });
      return;
    }
    scan.stream = stream;
    scan.live = true;
    var video = document.getElementById('scanVideo');
    video.srcObject = stream;
    video.play().catch(function() { /* autoplay refused: the first frame still shows */ });
    scanRender();
  }).catch(function() {
    // No permission, no camera, or blocked by the embedding page: device camera
    if (run === scan.run) { scan.live = false; scanRender(); }
  });
}

function scanStopCamera() {
  if (scan.stream) scan.stream.getTracks().forEach(function(track) { track.stop(); });
  scan.stream = null;
  scan.live = false;
  var video = document.getElementById('scanVideo');
  if (video) video.srcObject = null;
}

function scanGrabFrame() {
  var video = document.getElementById('scanVideo');
  var canvas = document.createElement('canvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  return new Promise(function(resolve) { canvas.toBlob(resolve, 'image/jpeg', 0.92); });
}

// A still from the sensor is sharper than a video frame, which matters for the
// small print of a lot code; not every browser or phone can take one.
function scanTakeStill() {
  var track = scan.stream.getVideoTracks()[0];
  if (!window.ImageCapture || !track) return scanGrabFrame();
  var still = new window.ImageCapture(track).takePhoto();
  var late = new Promise(function(resolve, reject) { setTimeout(reject, SCAN_STILL_TIMEOUT); });
  return Promise.race([still, late]).catch(scanGrabFrame);
}

function scanShoot() {
  var video = document.getElementById('scanVideo');
  var shutter = document.getElementById('scanShutter');
  if (!scan.stream || !video.videoWidth || shutter.disabled) return;
  var run = scan.run;
  shutter.disabled = true;
  scanTakeStill().then(function(blob) {
    shutter.disabled = false;
    if (run === scan.run) scanAddPhoto(blob);
  }).catch(function() { shutter.disabled = false; });
}

function scanToggleSource() {
  var toSystem = scan.live;
  try {
    if (toSystem) localStorage.setItem(SCAN_CAMERA_PREF, 'system');
    else localStorage.removeItem(SCAN_CAMERA_PREF);
  } catch (e) { /* private mode: the choice lasts for this scan */ }
  if (toSystem) {
    scanStopCamera();
    scanRender();
  } else {
    scanGoLive();
  }
}

// ── Analysis ──────────────────────────────────────────────────────────────────

function scanAnalyze() {
  if (!scan.photos.length) return;
  scanStopCamera();
  scan.step = 'busy';
  scanRender();
  scanShow('aiError', false);
  scanShow('aiLoading', true);

  var run = scan.run;
  var fd = new FormData();
  fd.append('image', scan.photos[0].blob, scan.photos[0].blob.name || 'front.jpg');
  if (scan.photos[1]) fd.append('image_back', scan.photos[1].blob, scan.photos[1].blob.name || 'back.jpg');

  fetch(INGRESS + '/api/analyze-wine', {
    method: 'POST',
    body: fd,
    headers: { 'X-Requested-With': 'XMLHttpRequest' }
  })
  .then(function(r) { return r.json(); })
  .then(function(data) {
    if (run !== scan.run) return;
    scanShow('aiLoading', false);
    if (data.images) setAiPhotos(data.images);
    if (data.ok) {
      populateFormFromAi(data.fields);
      if (data.web_filled && data.web_filled.length) appToast(T.ai_web_filled);
    } else {
      scanShow('aiError', true);
    }
  })
  .catch(function() {
    if (run !== scan.run) return;
    scanShow('aiLoading', false);
    scanShow('aiError', true);
  });
}

// Ends the scan: camera off, pending answers ignored.
function scanStop() {
  scan.run++;
  scan.step = null;
  scanStopCamera();
  scan.photos.forEach(function(photo) { URL.revokeObjectURL(photo.url); });
  scan.photos = [];
}

(function() {
  // The camera must not stay on behind a closed modal or a hidden page
  var modal = document.getElementById('wineModal');
  new MutationObserver(function() {
    if (!modal.classList.contains('open') && scan.step) scanStop();
  }).observe(modal, { attributes: true, attributeFilter: ['class'] });

  document.addEventListener('visibilitychange', function() {
    var taking = scan.step === 'front' || scan.step === 'back';
    if (document.hidden) {
      if (scan.live) { scanStopCamera(); scan.resume = true; scanRender(); }
    } else if (scan.resume) {
      scan.resume = false;
      if (taking && scanCanGoLive() && !scanPrefersSystemCamera()) scanGoLive();
    }
  });
})();

// ── Lot hint ──────────────────────────────────────────────────────────────────
// Shows under the lot field what the code says about the bottling date and,
// for a young wine without a vintage, the vintage that follows from it.

var lotHintTimer = null;

// "2026-10" -> "Oct 2026" in the page language; "2026" stays as it is
function formatBottled(text) {
  var parts = String(text).split('-');
  if (parts.length < 2) return parts[0];
  return new Date(Number(parts[0]), Number(parts[1]) - 1, 1)
    .toLocaleDateString(document.documentElement.lang || undefined, { month: 'short', year: 'numeric' });
}

function bottledText(info) {
  var when = formatBottled(info.bottled);
  return info.sure ? when : T.lot_bottled_unsure.replace('{date}', when);
}

function scheduleLotHint() {
  clearTimeout(lotHintTimer);
  lotHintTimer = setTimeout(updateLotHint, 350);
}

function updateLotHint() {
  var hint = document.getElementById('lotHint');
  var lot = document.getElementById('wine_lot_code').value.trim();
  var year = document.getElementById('wine_year').value.trim();
  var type = document.getElementById('wine_type').value;
  hint.hidden = true;
  if (!lot) return;
  var query = '?lot=' + encodeURIComponent(lot) + '&year=' + encodeURIComponent(year) +
    '&type=' + encodeURIComponent(type);
  fetch(INGRESS + '/api/lot-info' + query, { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      var current = document.getElementById('wine_lot_code').value.trim();
      if (!data.info || current !== lot) return;
      hint.textContent = T.label_bottled + ': ' + bottledText(data.info);
      if (data.info.vintage_hint && !document.getElementById('wine_year').value.trim()) {
        hint.appendChild(document.createTextNode(' \u00b7 ' +
          T.lot_vintage_hint.replace('{year}', data.info.vintage_hint) + ' '));
        var use = document.createElement('button');
        use.type = 'button';
        use.className = 'field-hint-btn';
        use.textContent = T.lot_vintage_use;
        use.onclick = function() {
          document.getElementById('wine_year').value = data.info.vintage_hint;
          updateLotHint();
        };
        hint.appendChild(use);
      }
      hint.hidden = false;
    })
    .catch(function() { /* the hint is optional */ });
}

function updateSparklingFields() {
  var sparkling = document.getElementById('wine_type').value === 'Schaumwein';
  var filled = !!document.getElementById('wine_disgorgement').value.trim();
  document.getElementById('disgorgementRow').hidden = !sparkling && !filled;
}
