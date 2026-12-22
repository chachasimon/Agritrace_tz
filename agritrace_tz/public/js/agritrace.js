frappe.ready(() => {
  const menuButton = document.querySelector('[data-mobile-menu]');
  const navMenu = document.querySelector('[data-nav-menu]');

  if (menuButton && navMenu) {
    menuButton.addEventListener('click', () => {
      navMenu.classList.toggle('nav-open');
    });
  }

  const yearNode = document.querySelector('[data-current-year]');
  if (yearNode) {
    yearNode.textContent = new Date().getFullYear();
  }

  document.querySelectorAll('.nav-item').forEach((item) => {
    item.addEventListener('click', () => {
      document.querySelectorAll('.nav-item').forEach((nav) => nav.classList.remove('active'));
      item.classList.add('active');
    });
  });

  const dashboardLoading = document.querySelector('[data-dashboard-loading]');
  const dashboardError = document.querySelector('[data-dashboard-error]');
  const dashboardEmpty = document.querySelector('[data-dashboard-empty]');
  const recentActivityTable = document.querySelector('[data-recent-activity]');

  if (dashboardLoading && dashboardError && dashboardEmpty && recentActivityTable) {
    const setMetric = (key, value) => {
      const metric = document.querySelector(`[data-metric="${key}"]`);
      if (metric) {
        metric.textContent = value;
      }
    };

    frappe.call({
      method: 'agritrace_tz.agritrace_tz.api.get_farmer_dashboard_summary',
      callback: (response) => {
        dashboardLoading.classList.add('hidden');

        if (response.exc) {
          dashboardError.textContent = 'Unable to load your farm dashboard. Please log in again.';
          dashboardError.classList.remove('hidden');
          return;
        }

        const summary = response.message || {};
        const metrics = summary.metrics || {};
        const farms = summary.farms || [];
        const recent = summary.recent_activity || [];

        setMetric('farm_count', metrics.farm_count || 0);
        setMetric('crop_cycle_count', metrics.crop_cycle_count || 0);
        setMetric('activity_count', metrics.activity_count || 0);
        setMetric('harvest_count', metrics.harvest_count || 0);
        setMetric('expense_total', `TSh ${Number(metrics.expense_total || 0).toLocaleString()}`);
        setMetric('income_total', `TSh ${Number(metrics.income_total || 0).toLocaleString()}`);

        if (!farms.length && !recent.length) {
          dashboardEmpty.classList.remove('hidden');
          recentActivityTable.innerHTML = '<tr><td colspan="4">No recent farm records found.</td></tr>';
          return;
        }

        const rows = recent.length
          ? recent.map((row) => `
              <tr>
                <td>${row.name || 'Harvest record'}</td>
                <td>${row.farm || '—'}</td>
                <td>${row.harvest_date || '—'}</td>
                <td>${row.total_quantity || '0'}</td>
              </tr>
            `).join('')
          : '<tr><td colspan="4">No recent activity for this Farmer yet.</td></tr>';

        recentActivityTable.innerHTML = rows;
      },
      error: (err) => {
        dashboardLoading.classList.add('hidden');
        dashboardError.textContent = err && err.message ? err.message : 'Unable to load your dashboard right now.';
        dashboardError.classList.remove('hidden');
      },
    });
  }
});
