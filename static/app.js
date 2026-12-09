(function () {
  // Đếm số tăng dần cho thẻ KPI: <span data-count="112" data-dec="0">
  document.querySelectorAll('[data-count]').forEach(function (el) {
    var to = parseFloat(el.dataset.count), dec = parseInt(el.dataset.dec || '0', 10), t0 = null, d = 700;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { el.textContent = to.toFixed(dec); return; }
    function step(ts) {
      if (!t0) t0 = ts;
      var p = Math.min((ts - t0) / d, 1), e = 1 - Math.pow(1 - p, 3);
      el.textContent = (to * e).toFixed(dec);
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });
  // Thanh tiến độ: <div class="bar-fill" data-w="70">
  requestAnimationFrame(function () {
    document.querySelectorAll('.bar-fill').forEach(function (b) { b.style.width = b.dataset.w + '%'; });
  });
  // Toast
  window.toast = function (msg, kind) {
    var box = document.getElementById('toasts'); if (!box) return;
    var t = document.createElement('div');
    t.className = 'toast flex items-center gap-2 bg-navy text-on-navy rounded-md px-4 py-3 shadow-lg text-body-sm';
    t.innerHTML = '<span class="material-symbols-outlined text-teal">' + (kind === 'warn' ? 'warning' : 'check_circle') + '</span><span></span>';
    t.lastChild.textContent = msg; box.appendChild(t);
    setTimeout(function () { t.classList.add('out'); setTimeout(function () { t.remove(); }, 300); }, 3200);
  };
  (window.FLASHES || []).forEach(function (m) { toast(m); });
  // Hộp thoại xác nhận: <a data-confirm="Nội dung" href="...">
  document.querySelectorAll('[data-confirm]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      e.preventDefault();
      var dlg = document.getElementById('confirmDlg');
      document.getElementById('confirmMsg').textContent = a.dataset.confirm;
      document.getElementById('confirmOk').onclick = function () { location.href = a.href; };
      dlg.showModal();
    });
  });
  // Bộ lọc client: <input data-filter="#list"> lọc theo data-q của từng dòng
  window.applyFilters = function (root, state) {
    var n = 0;
    root.querySelectorAll('[data-row]').forEach(function (r) {
      var ok = Object.keys(state).every(function (k) {
        var v = state[k]; if (!v) return true;
        var d = (r.dataset[k] || '').toLowerCase();
        return k === 'q' ? d.indexOf(v.toLowerCase()) >= 0 : d === v.toLowerCase();
      });
      r.style.display = ok ? '' : 'none'; if (ok) n++;
    });
    return n;
  };
})();
