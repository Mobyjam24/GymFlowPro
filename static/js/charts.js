// ============================================================
//  GymFlow Pro — Gráficas del dashboard
//  Archivo: static/js/charts.js
//  Las variables GF_* son inyectadas por Jinja en dashboard.html
//  antes de cargar este archivo.
// ============================================================

(function () {
  var PURPLE  = '#7C3AED';
  var ORANGE  = '#F97316';
  var GREEN   = '#16A34A';
  var DANGER  = '#DC2626';
  var INFO    = '#2563EB';
  var MUTED   = 'rgba(15,23,42,.06)';
  var TEXT2   = '#475569';

  Chart.defaults.color       = TEXT2;
  Chart.defaults.borderColor = 'rgba(15,23,42,.08)';
  Chart.defaults.font.family = "'Plus Jakarta Sans', sans-serif";
  Chart.defaults.font.size   = 12;

  /* Datos desde variables globales inyectadas por Jinja */
  var ingresosLabels = typeof GF_INGRESOS_LABELS !== 'undefined' ? GF_INGRESOS_LABELS : [];
  var ingresosData   = typeof GF_INGRESOS_DATA   !== 'undefined' ? GF_INGRESOS_DATA   : [];
  var clasesLabels   = typeof GF_CLASES_LABELS   !== 'undefined' ? GF_CLASES_LABELS   : [];
  var clasesData     = typeof GF_CLASES_DATA      !== 'undefined' ? GF_CLASES_DATA     : [];
  var maqLabels      = typeof GF_MAQ_LABELS       !== 'undefined' ? GF_MAQ_LABELS      : [];
  var maqData        = typeof GF_MAQ_DATA          !== 'undefined' ? GF_MAQ_DATA        : [];

  /* Colores por estado de máquina */
  var maqColors = maqLabels.map(function (l) {
    if (l === 'activa')             return GREEN;
    if (l === 'mantenimiento')      return ORANGE;
    if (l === 'fuera_de_servicio')  return DANGER;
    return INFO;
  });

  var maqLabelsEs = maqLabels.map(function (l) {
    if (l === 'activa')             return 'Activa';
    if (l === 'mantenimiento')      return 'Mantenimiento';
    if (l === 'fuera_de_servicio')  return 'Fuera de servicio';
    return l;
  });

  /* ── 1. Ingresos por mes — Line ── */
  var ctxIngresos = document.getElementById('chartIngresos');
  if (ctxIngresos) {
    new Chart(ctxIngresos, {
      type: 'line',
      data: {
        labels: ingresosLabels.length ? ingresosLabels : ['Ene','Feb','Mar','Abr','May','Jun'],
        datasets: [{
          label: 'Ingresos MXN',
          data: ingresosData.length ? ingresosData : [0,0,0,0,0,0],
          borderColor: PURPLE,
          backgroundColor: 'rgba(124,58,237,.08)',
          borderWidth: 2,
          pointBackgroundColor: PURPLE,
          pointRadius: 4,
          pointHoverRadius: 6,
          fill: true,
          tension: .35
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { color: MUTED } },
          y: {
            grid: { color: MUTED },
            ticks: { callback: function (v) { return '$' + v.toLocaleString(); } }
          }
        }
      }
    });
  }

  /* ── 2. Clases más populares — Bar horizontal ── */
  var ctxClases = document.getElementById('chartClases');
  if (ctxClases) {
    new Chart(ctxClases, {
      type: 'bar',
      data: {
        labels: clasesLabels,
        datasets: [{
          label: 'Inscritos',
          data: clasesData,
          backgroundColor: 'rgba(124,58,237,.12)',
          borderColor: PURPLE,
          borderWidth: 1.5,
          borderRadius: 4
        }]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { color: MUTED }, ticks: { precision: 0 } },
          y: { grid: { display: false } }
        }
      }
    });
  }

  /* ── 3. Estado de máquinas — Doughnut ── */
  var ctxMaquinas = document.getElementById('chartMaquinas');
  if (ctxMaquinas) {
    new Chart(ctxMaquinas, {
      type: 'doughnut',
      data: {
        labels: maqLabelsEs,
        datasets: [{
          data: maqData,
          backgroundColor: maqColors.map(function (c) { return c + '22'; }),
          borderColor: maqColors,
          borderWidth: 2,
          hoverOffset: 6
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '68%',
        plugins: {
          legend: {
            position: 'bottom',
            labels: { padding: 14, usePointStyle: true, pointStyleWidth: 8 }
          }
        }
      }
    });
  }

})();
