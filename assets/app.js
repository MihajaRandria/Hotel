/* ============================================================
   APP.JS — Hotel App Gestion Hôtelière
   Vanilla JS for Bootstrap 5 components, table sort, live search
   No jQuery, no build tools
   ============================================================ */

(function () {
  'use strict';

  /* ── 1. Bootstrap 5 Toast wrapper ── */
  window.showToast = function (message, variant, header) {
    variant = variant || 'success';
    header = header || 'Notification';
    var container = document.getElementById('toast-container');
    if (!container) return;

    var icons = {
      success: 'bi-check-circle-fill',
      warning: 'bi-exclamation-triangle-fill',
      danger:  'bi-x-circle-fill',
      info:    'bi-info-circle-fill'
    };

    var toast = document.createElement('div');
    toast.className = 'app-toast toast-' + variant;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'assertive');
    toast.setAttribute('aria-atomic', 'true');
    toast.innerHTML =
      '<div class="toast-header">' +
        '<i class="bi ' + (icons[variant] || icons.info) + '"></i>' +
        '<strong class="me-auto">' + header + '</strong>' +
        '<button type="button" class="btn-close btn-close-sm" aria-label="Fermer"></button>' +
      '</div>' +
      '<div class="toast-body">' + message + '</div>' +
      '<div class="toast-progress"><div class="toast-progress-bar"></div></div>';

    container.appendChild(toast);

    // Close button
    var closeBtn = toast.querySelector('.btn-close');
    closeBtn.addEventListener('click', function () { removeToast(toast); });

    // Auto-dismiss after 4 seconds
    setTimeout(function () { removeToast(toast); }, 4200);
  };

  function removeToast(toast) {
    if (!toast || !toast.parentNode) return;
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(100%)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(function () {
      if (toast.parentNode) toast.parentNode.removeChild(toast);
    }, 300);
  }

  /* ── 2. Table column sort ── */
  document.addEventListener('click', function (e) {
    var th = e.target.closest('th[data-sort]');
    if (!th) return;

    var table = th.closest('table');
    if (!table) return;

    var tbody = table.querySelector('tbody');
    if (!tbody) return;

    var colIndex = Array.from(th.parentNode.children).indexOf(th);
    var rows = Array.from(tbody.querySelectorAll('tr'));
    var isAsc = th.classList.contains('sort-asc');

    // Reset all headers
    th.parentNode.querySelectorAll('th').forEach(function (h) {
      h.classList.remove('sort-asc', 'sort-desc');
    });

    if (isAsc) {
      th.classList.add('sort-desc');
    } else {
      th.classList.add('sort-asc');
    }

    rows.sort(function (a, b) {
      var aVal = a.children[colIndex] ? a.children[colIndex].textContent.trim() : '';
      var bVal = b.children[colIndex] ? b.children[colIndex].textContent.trim() : '';

      // Try numeric comparison
      var aNum = parseFloat(aVal.replace(/[^\d.,-]/g, '').replace(/\s/g, '').replace(',', '.'));
      var bNum = parseFloat(bVal.replace(/[^\d.,-]/g, '').replace(/\s/g, '').replace(',', '.'));

      if (!isNaN(aNum) && !isNaN(bNum)) {
        return isAsc ? bNum - aNum : aNum - bNum;
      }
      return isAsc ? bVal.localeCompare(aVal, 'fr') : aVal.localeCompare(bVal, 'fr');
    });

    rows.forEach(function (row) { tbody.appendChild(row); });
  });

  /* ── 3. Global live search ── */
  document.addEventListener('DOMContentLoaded', function () {
    var searchInput = document.getElementById('global-search-input');
    var resultsPanel = document.getElementById('global-search-results');
    if (!searchInput || !resultsPanel) return;

    var debounceTimer;

    searchInput.addEventListener('input', function () {
      clearTimeout(debounceTimer);
      var query = searchInput.value.trim().toLowerCase();
      if (query.length < 2) {
        resultsPanel.classList.remove('show');
        resultsPanel.innerHTML = '';
        return;
      }
      debounceTimer = setTimeout(function () {
        // Search in visible table rows
        var results = [];
        var tables = document.querySelectorAll('table tbody');

        tables.forEach(function (tbody) {
          var rows = tbody.querySelectorAll('tr');
          rows.forEach(function (row) {
            var text = row.textContent.toLowerCase();
            if (text.indexOf(query) !== -1) {
              var cells = row.querySelectorAll('td');
              if (cells.length >= 3) {
                results.push({
                  label: cells[0].textContent.trim() + ' — ' + cells[1].textContent.trim(),
                  detail: cells[2] ? cells[2].textContent.trim() : '',
                  category: 'Données'
                });
              }
            }
          });
        });

        // Limit results
        results = results.slice(0, 8);

        if (results.length === 0) {
          resultsPanel.innerHTML =
            '<div class="search-item text-muted">Aucun résultat pour "' + query + '"</div>';
        } else {
          var html = '<div class="search-category">Résultats</div>';
          results.forEach(function (r) {
            html += '<div class="search-item">' +
              '<i class="bi bi-search" aria-hidden="true"></i>' +
              '<div><strong>' + r.label + '</strong>' +
              (r.detail ? '<br><small class="text-muted">' + r.detail + '</small>' : '') +
              '</div></div>';
          });
          resultsPanel.innerHTML = html;
        }
        resultsPanel.classList.add('show');
      }, 250);
    });

    // Close search results on outside click
    document.addEventListener('click', function (e) {
      if (!searchInput.contains(e.target) && !resultsPanel.contains(e.target)) {
        resultsPanel.classList.remove('show');
      }
    });
  });

  /* ── 4. Initialize Bootstrap tooltips ── */
  function initTooltips() {
    var tooltipTriggerList = document.querySelectorAll('[data-bs-toggle="tooltip"]');
    tooltipTriggerList.forEach(function (el) {
      if (!el._bsTooltip) {
        el._bsTooltip = new bootstrap.Tooltip(el, {
          boundary: document.body,
          delay: { show: 300, hide: 100 }
        });
      }
    });
  }

  // Re-init tooltips after Dash renders
  var observer = new MutationObserver(function () {
    setTimeout(initTooltips, 200);
  });
  observer.observe(document.body, { childList: true, subtree: true });

  document.addEventListener('DOMContentLoaded', initTooltips);

  /* ── 5. Sidebar toggle (responsive) ── */
  document.addEventListener('click', function (e) {
    var toggleBtn = e.target.closest('#btn-toggle-sidebar');
    if (!toggleBtn) return;
    var sidebar = document.getElementById('sidebar');
    if (sidebar) sidebar.classList.toggle('show');
  });

  // Close sidebar on outside click (mobile)
  document.addEventListener('click', function (e) {
    var sidebar = document.getElementById('sidebar');
    if (!sidebar) return;
    if (window.innerWidth < 992 && sidebar.classList.contains('show')) {
      if (!sidebar.contains(e.target) && !e.target.closest('#btn-toggle-sidebar')) {
        sidebar.classList.remove('show');
      }
    }
  });

  /* ── 6. Remove floating scroll button ── */
  function removeScrollButtons() {
    document.querySelectorAll('.scroll-top-btn, .fab-button, [id*="scroll-top"], [class*="scroll-top"]').forEach(function (el) {
      el.style.display = 'none';
      el.remove();
    });
  }
  setInterval(removeScrollButtons, 2000);

  /* ── 7. Proactive alerts — reception badge ── */
  // This is handled by the Dash callback, but we add a tooltip on the badge
  document.addEventListener('DOMContentLoaded', function () {
    var badgeArr = document.getElementById('badge-arrivees');
    if (badgeArr && badgeArr.style.display !== 'none') {
      badgeArr.setAttribute('data-bs-toggle', 'tooltip');
      badgeArr.setAttribute('title', 'Arrivées prévues aujourd\'hui');
    }
  });

})();
