(function () {
  'use strict';
  var root = document.documentElement;
  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function del(k) { try { localStorage.removeItem(k); } catch (e) {} }

  // Consent: nothing is stored unless the visitor allows the optional setting.
  var cb = document.getElementById('cb');
  var consent = get('tempest-consent');
  if (consent === 'optional' && get('tempest-theme')) root.setAttribute('data-theme', get('tempest-theme'));
  if (!consent && cb) cb.hidden = false;
  function choose(v) {
    set('tempest-consent', v);
    if (v !== 'optional') del('tempest-theme');
    if (cb) cb.hidden = true;
  }
  var cn = document.getElementById('cn'), cy = document.getElementById('cy'), cs = document.getElementById('cs');
  if (cn) cn.addEventListener('click', function () { choose('essential'); });
  if (cy) cy.addEventListener('click', function () { choose('optional'); });
  if (cs) cs.addEventListener('click', function () { if (cb) { cb.hidden = false; var f = cn || cy; if (f) f.focus(); } });

  // Theme toggle
  var tb = document.getElementById('theme');
  if (tb) tb.addEventListener('click', function () {
    var cur = root.getAttribute('data-theme');
    if (!cur) cur = 'dark';
    var next = cur === 'light' ? 'dark' : 'light';
    root.setAttribute('data-theme', next);
    if (get('tempest-consent') === 'optional') set('tempest-theme', next);
  });

  // Copy buttons
  document.querySelectorAll('[data-copy]').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = b.getAttribute('data-copy'), old = b.textContent;
      function done(m) { b.textContent = m; setTimeout(function () { b.textContent = old; }, 1600); }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(function () { done('Copied'); }, function () { done('Select and copy'); });
      else done('Select and copy');
    });
  });

  // Search (index is a same-origin script, so it also works when opened from disk)
  var inp = document.getElementById('q'), res = document.getElementById('qres');
  var IDX = window.TEMPEST_IDX || [];
  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function run() {
    var q = inp.value.trim().toLowerCase();
    if (q.length < 2) { res.hidden = true; return; }
    var toks = q.split(/\s+/), out = [];
    IDX.forEach(function (d) {
      var s = 0, tl = d.t.toLowerCase();
      for (var i = 0; i < toks.length; i++) {
        var k = toks[i], hit = false;
        if (tl.indexOf(k) > -1) { s += 10; hit = true; }
        if (d.h.indexOf(k) > -1) { s += 4; hit = true; }
        if (d.b.indexOf(k) > -1) { s += 1; hit = true; }
        if (!hit) { s = 0; break; }
      }
      if (s) out.push([s, d]);
    });
    out.sort(function (a, b) { return b[0] - a[0]; });
    out = out.slice(0, 8);
    if (!out.length) { res.innerHTML = '<span>No results for “' + esc(q) + '”.</span>'; res.hidden = false; return; }
    res.innerHTML = out.map(function (o) {
      var d = o[1], i = d.b.indexOf(toks[0]), sn = i > -1 ? d.b.slice(Math.max(0, i - 40), i + 90) : d.s;
      return '<a href="' + root_prefix + d.u + '"><b>' + esc(d.t) + '</b><span>' + esc(sn) + '</span></a>';
    }).join('');
    res.hidden = false;
  }
  var root_prefix = (document.body.getAttribute('data-root') || '');
  if (inp && res) {
    inp.addEventListener('input', run);
    inp.addEventListener('keydown', function (e) { if (e.key === 'Escape') { res.hidden = true; inp.blur(); } });
    document.addEventListener('click', function (e) { if (!e.target.closest('.sbox')) res.hidden = true; });
    document.addEventListener('keydown', function (e) {
      if (e.key === '/' && !/INPUT|TEXTAREA/.test((document.activeElement || {}).tagName || '')) { e.preventDefault(); inp.focus(); }
    });
  }
})();
