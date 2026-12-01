/* Digiverso Showcase — interacción general y demo local */
(function () {
  "use strict";

  var data = window.DIGIVERSO_DATA;
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  var money = new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency: "COP",
    maximumFractionDigits: 0
  });

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function icon(name, cls) {
    return '<svg class="' + (cls || "") + '" aria-hidden="true"><use href="#i-' + name + '"></use></svg>';
  }

  function toast(message, type) {
    var wrap = $("#toastWrap");
    if (!wrap) return;
    var el = document.createElement("div");
    el.className = "toast" + (type === "warn" ? " is-warn" : "");
    el.innerHTML = icon(type === "warn" ? "spark" : "check-circle") + "<span>" + esc(message) + "</span>";
    wrap.appendChild(el);
    window.setTimeout(function () {
      el.classList.add("is-out");
      window.setTimeout(function () { el.remove(); }, 320);
    }, 3400);
  }

  window.DS = { esc: esc, icon: icon, toast: toast, money: money };

  /* ------------------------------------------------------------------
     Navegación, progreso y animaciones
     ------------------------------------------------------------------ */
  var header = $(".site-header");
  var progress = $("#scrollProgress");
  var nav = $("#nav");
  var menuBtn = $("#menuBtn");

  function onScroll() {
    var y = window.scrollY || document.documentElement.scrollTop;
    header.classList.toggle("is-scrolled", y > 8);
    var max = document.documentElement.scrollHeight - window.innerHeight;
    if (progress) progress.style.width = (max > 0 ? Math.min(100, (y / max) * 100) : 0) + "%";
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  if (menuBtn) {
    menuBtn.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
      document.body.classList.toggle("menu-open", open);
    });
  }

  $$("#nav a").forEach(function (link) {
    link.addEventListener("click", function () {
      nav.classList.remove("is-open");
      if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
      document.body.classList.remove("menu-open");
    });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      nav.classList.remove("is-open");
      if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
      document.body.classList.remove("menu-open");
      var close = $("[data-action='close-modal']");
      if (close) close.click();
    }
  });

  var navLinks = $$("#nav a");
  var sections = navLinks.map(function (link) {
    return document.querySelector(link.getAttribute("href"));
  }).filter(Boolean);

  if ("IntersectionObserver" in window && sections.length) {
    var navObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        navLinks.forEach(function (link) {
          link.classList.toggle("is-active", link.getAttribute("href") === "#" + entry.target.id);
        });
      });
    }, { rootMargin: "-42% 0px -52% 0px", threshold: 0 });
    sections.forEach(function (section) { navObserver.observe(section); });
  }

  var reveals = $$(".reveal");
  if ("IntersectionObserver" in window) {
    var revealObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("in");
          revealObserver.unobserve(entry.target);
        }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    reveals.forEach(function (el) { revealObserver.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add("in"); });
  }

  function animateCount(el) {
    var target = Number(el.getAttribute("data-count")) || 0;
    var suffix = el.getAttribute("data-suffix") || "";
    var start = performance.now();
    var duration = 1100;

    function frame(now) {
      var t = Math.min(1, (now - start) / duration);
      var eased = 1 - Math.pow(1 - t, 3);
      el.textContent = Math.round(target * eased) + suffix;
      if (t < 1) requestAnimationFrame(frame);
    }

    requestAnimationFrame(frame);
  }

  var counters = $$("[data-count]");
  if ("IntersectionObserver" in window && counters.length) {
    var countObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          animateCount(entry.target);
          countObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.6 });
    counters.forEach(function (el) { countObserver.observe(el); });
  }

  /* ------------------------------------------------------------------
     Mapa funcional
     ------------------------------------------------------------------ */
  var modulesGrid = $("#modulesGrid");
  var moduleFilters = $("#moduleFilters");

  function moduleCard(mod) {
    return '<article class="module-card reveal" data-group="' + mod.group + '">' +
      '<div class="module-top"><span class="module-icon">' + icon(mod.icon) + '</span>' +
      '<span class="module-hu">' + esc(mod.hu) + '</span></div>' +
      '<h3>' + esc(mod.title) + '</h3>' +
      '<p>' + esc(mod.desc) + '</p>' +
      '<div class="module-chips">' + mod.chips.map(function (chip) {
        return '<span>' + esc(chip) + '</span>';
      }).join("") + '</div>' +
      '</article>';
  }

  if (modulesGrid) {
    modulesGrid.innerHTML = data.modules.map(moduleCard).join("");
    var newReveals = $$(".reveal", modulesGrid);
    if ("IntersectionObserver" in window) {
      var moduleObserver = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("in");
            moduleObserver.unobserve(entry.target);
          }
        });
      }, { threshold: 0.1 });
      newReveals.forEach(function (el) { moduleObserver.observe(el); });
    } else {
      newReveals.forEach(function (el) { el.classList.add("in"); });
    }
  }

  if (moduleFilters) {
    moduleFilters.addEventListener("click", function (event) {
      var btn = event.target.closest("[data-filter]");
      if (!btn) return;
      var filter = btn.getAttribute("data-filter");
      $$(".filter-pill", moduleFilters).forEach(function (pill) {
        pill.classList.toggle("is-active", pill === btn);
      });
      $$(".module-card", modulesGrid).forEach(function (card) {
        card.hidden = filter !== "all" && card.getAttribute("data-group") !== filter;
      });
    });
  }

  /* ------------------------------------------------------------------
     Demo interactiva
     ------------------------------------------------------------------ */
  var demoScreen = $("#demoScreen");
  var demoUrl = $("#demoUrl");
  var roleTabs = $$(".role-tab");

  var demo = {
    screen: "store",
    category: "all",
    query: "",
    activeProduct: null,
    licenses: {},
    following: {},
    likes: {},
    interests: { "Ilustración": true, "Cursos": true, "Diseño": true, "Fotografía": true, "Audio": true },
    adminTab: "queue",
    queue: data.adminQueue.slice(),
    reports: data.reports.slice(),
    producer: data.producerProducts.map(function (p) { return Object.assign({}, p); })
  };

  var screenUrls = {
    store: "app.digiverso.local/vitrina",
    producer: "app.digiverso.local/productor",
    admin: "app.digiverso.local/admin/moderacion",
    community: "app.digiverso.local/comunidad"
  };

  function filteredProducts() {
    var q = demo.query.trim().toLowerCase();
    return data.products.filter(function (product) {
      var catOk = demo.category === "all" || product.category === demo.category;
      var haystack = (product.name + " " + product.author + " " + product.categoryName + " " + product.desc).toLowerCase();
      return catOk && (!q || haystack.indexOf(q) !== -1);
    });
  }

  function productCard(product) {
    return '<button type="button" class="product-card" data-action="open-product" data-id="' + product.id + '" aria-label="Ver ' + esc(product.name) + '">' +
      '<span class="product-cover ' + product.gradient + '">' + (product.tag ? '<span class="tag">' + esc(product.tag) + '</span>' : "") + '<span>' + esc(product.glyph) + '</span></span>' +
      '<span class="product-body">' +
      '<span class="product-cat">' + esc(product.categoryName) + '</span>' +
      '<span class="product-name">' + esc(product.name) + '</span>' +
      '<span class="product-author">' + esc(product.author) + '</span>' +
      '<span class="product-foot"><span class="product-price">' + money.format(product.price) + '</span>' +
      '<span class="product-rating">★ ' + product.rating.toFixed(1) + '</span></span>' +
      '</span></button>';
  }

  function storeGridHtml(products) {
    if (!products.length) {
      return '<div class="store-empty"><strong>Sin resultados</strong>Prueba con otra categoría o término de búsqueda.</div>';
    }
    return products.map(productCard).join("");
  }

  function storeHtml() {
    var products = filteredProducts();
    var catChips = data.categories.map(function (cat) {
      return '<button type="button" class="chip-btn' + (demo.category === cat.id ? " is-active" : "") + '" data-action="filter-cat" data-cat="' + cat.id + '">' + esc(cat.label) + '</button>';
    }).join("");

    var likedCount = Object.keys(demo.licenses).length;

    var modal = "";
    if (demo.activeProduct) {
      var p = data.products.filter(function (item) { return item.id === demo.activeProduct; })[0];
      if (p) {
        var licensed = !!demo.licenses[p.id];
        modal = '<div class="product-modal-layer" data-action="close-modal">' +
          '<div class="product-modal" role="dialog" aria-modal="true" aria-label="' + esc(p.name) + '">' +
          '<div class="modal-cover ' + p.gradient + '"><span>' + esc(p.glyph) + '</span><span class="modal-format">' + esc(p.format) + '</span></div>' +
          '<div class="modal-content">' +
          '<button type="button" class="modal-close" data-action="close-modal" aria-label="Cerrar">' + icon("close") + '</button>' +
          '<span class="product-cat">' + esc(p.categoryName) + '</span>' +
          '<h3>' + esc(p.name) + '</h3>' +
          '<div class="modal-author">por ' + esc(p.author) + ' · ' + p.ageMin + '–' + p.ageMax + ' años</div>' +
          '<div class="modal-rating">★ ' + p.rating.toFixed(1) + ' <span>(' + p.reviews + ' reseñas verificadas)</span></div>' +
          '<p class="modal-desc">' + esc(p.desc) + '</p>' +
          '<div class="modal-includes"><span>Licencia de uso</span><span>Descarga inmediata</span><span>URL firmada 10 min</span><span>' + esc(p.format) + '</span></div>' +
          (licensed
            ? '<div class="license-ok">' + icon("check-circle") + '<span>Licencia emitida<small>Descarga disponible durante 10 minutos · 3 intentos</small></span></div>'
            : '<div class="modal-buy"><span class="modal-price">' + money.format(p.price) + '<small>COP · pago único</small></span>' +
              '<button type="button" class="btn-buy" data-action="buy" data-id="' + p.id + '">Comprar licencia</button></div>') +
          '</div></div></div>';
      }
    }

    return '<div class="store">' +
      '<aside class="store-side">' +
      '<div class="store-brand"><span class="mark">' + icon("logo") + '</span> Digiverso</div>' +
      '<nav class="store-nav" aria-label="Secciones de la tienda">' +
      '<button type="button" class="is-active" data-action="side-note">' + icon("spark") + ' Explorar</button>' +
      '<button type="button" data-action="side-note">' + icon("search") + ' Buscar</button>' +
      '<button type="button" data-action="side-note">' + icon("download") + ' Mis compras <span class="nav-count">' + likedCount + '</span></button>' +
      '<button type="button" data-action="side-note">' + icon("star") + ' Favoritos</button>' +
      '<button type="button" data-action="side-note">' + icon("users") + ' Comunidad</button>' +
      '</nav>' +
      '<div class="store-side-card"><strong>Vende tu arte digital</strong><p>Publica, recibe licencias y cobra liquidaciones automáticas.</p><button type="button" data-action="side-note">Quiero vender</button></div>' +
      '</aside>' +
      '<div class="store-main">' +
      '<div class="store-top">' +
      '<label class="store-search">' + icon("search") + '<input type="search" id="storeSearch" value="' + esc(demo.query) + '" placeholder="Busca ilustraciones, cursos, audio…" aria-label="Buscar productos en la demo"></label>' +
      '<span class="store-user"><span class="avatar">AT</span><span>Ana Torres</span></span>' +
      '</div>' +
      '<div class="store-hero"><div><small>Colección destacada</small><h3>Nuevos universos digitales, listos para descargar</h3><p>Ilustración, música, software y formación de creadores independientes.</p></div><span class="store-hero-art">✦</span></div>' +
      '<div class="store-chips">' + catChips + '</div>' +
      '<div class="store-head-row"><h4>Explorar catálogo</h4><span id="storeCount">' + products.length + ' productos publicados</span></div>' +
      '<div class="product-grid" id="storeGrid">' + storeGridHtml(products) + '</div>' +
      '</div>' +
      modal +
      '</div>';
  }

  function producerHtml() {
    var totalRevenue = 4280000;
    var commission = Math.round(totalRevenue * 0.15);
    var net = totalRevenue - commission;

    var maxSale = Math.max.apply(null, data.salesWeek.map(function (d) { return d.value; }));
    var bars = data.salesWeek.map(function (d) {
      var h = Math.round((d.value / maxSale) * 100);
      return '<div class="bar-col' + (d.value === maxSale ? " is-peak" : "") + '"><div class="bar" style="height:' + h + '%"></div><span>' + d.day + '</span></div>';
    }).join("");

    var rows = demo.producer.map(function (p, index) {
      var action = "";
      if (p.state === "borrador") {
        action = '<button type="button" class="mini-action" data-action="send-review" data-index="' + index + '">Enviar a revisión</button>';
      } else if (p.state === "archivado") {
        action = '<button type="button" class="mini-action" data-action="reactivate" data-index="' + index + '">Reactivar</button>';
      } else {
        action = '<button type="button" class="mini-action" data-action="row-note">Ver</button>';
      }
      return '<tr>' +
        '<td><span class="product-cell"><span class="thumb ' + p.gradient + '">' + esc(p.glyph) + '</span><span><b>' + esc(p.name) + '</b><small>' + money.format(p.price) + '</small></span></span></td>' +
        '<td><span class="status status-' + p.state + '">' + esc(p.state.replace("_", " ")) + '</span></td>' +
        '<td class="num">' + p.sales + '</td>' +
        '<td class="num">' + money.format(p.revenue) + '</td>' +
        '<td><div class="table-actions">' + action + '</div></td>' +
        '</tr>';
    }).join("");

    return '<div class="dash">' +
      '<div class="dash-top"><div class="dash-title"><h3>Hola, Ana 👋</h3><p>Este es el pulso de tu catálogo esta semana.</p></div>' +
      '<button type="button" class="btn-xs brand" data-action="new-product">+ Nuevo producto</button></div>' +
      '<div class="stat-grid">' +
      '<div class="stat-card"><div class="stat-label">Ingresos <span>' + icon("chart") + '</span></div><div class="stat-value">' + money.format(totalRevenue) + '</div><div class="stat-trend">↑ 18,4 % vs. mes anterior</div></div>' +
      '<div class="stat-card"><div class="stat-label">Ventas <span>' + icon("card") + '</span></div><div class="stat-value">128</div><div class="stat-trend">↑ 12 esta semana</div></div>' +
      '<div class="stat-card"><div class="stat-label">Productos <span>' + icon("box") + '</span></div><div class="stat-value">6</div><div class="stat-trend neutral">2 en revisión</div></div>' +
      '<div class="stat-card"><div class="stat-label">Calificación <span>' + icon("star") + '</span></div><div class="stat-value">4,8</div><div class="stat-trend neutral">142 reseñas</div></div>' +
      '</div>' +
      '<div class="dash-grid">' +
      '<div class="panel"><div class="panel-head"><h4>Ventas de la semana</h4><span>COP · últimos 7 días</span></div><div class="bar-chart">' + bars + '</div></div>' +
      '<div class="panel"><div class="panel-head"><h4>Objetivo del mes</h4><span>78 %</span></div>' +
      '<div class="goal-list">' +
      '<div class="goal-row"><div>Ingresos <span>$4,28M / $5,5M</span></div><div class="goal-bar"><i style="width:78%"></i></div></div>' +
      '<div class="goal-row"><div>Ventas <span>128 / 160</span></div><div class="goal-bar"><i class="green" style="width:80%"></i></div></div>' +
      '<div class="goal-row"><div>Reseñas <span>142 / 200</span></div><div class="goal-bar"><i style="width:71%"></i></div></div>' +
      '</div>' +
      '<div class="payout-box"><small>Próxima liquidación · 15 dic</small><strong>' + money.format(net) + '</strong><span>Neto tras comisión del 15 % (' + money.format(commission) + ')</span></div>' +
      '</div></div>' +
      '<div class="panel table-panel"><div class="panel-head"><h4>Mis productos</h4><span>' + demo.producer.length + ' publicaciones</span></div>' +
      '<table class="data-table"><thead><tr><th>Producto</th><th>Estado</th><th class="num">Ventas</th><th class="num">Ingresos</th><th></th></tr></thead><tbody>' + rows + '</tbody></table>' +
      '</div></div>';
  }

  function queueHtml() {
    if (!demo.queue.length) {
      return '<div class="admin-empty">' + icon("check-circle") + '<strong>Cola vacía</strong>No hay publicaciones pendientes de revisión.</div>';
    }
    return demo.queue.map(function (item) {
      return '<article class="queue-card" data-id="' + item.id + '">' +
        '<div class="queue-head"><span class="thumb ' + item.gradient + '">' + esc(item.glyph) + '</span>' +
        '<div><b>' + esc(item.name) + '</b><small>' + esc(item.author) + ' · ' + esc(item.category) + ' · ' + money.format(item.price) + '</small></div>' +
        '<span class="queue-time">' + esc(item.submitted) + '</span></div>' +
        '<div class="check-row">' + item.checks.map(function (check) {
          return '<span>' + icon("check") + esc(check) + '</span>';
        }).join("") + '</div>' +
        '<div class="queue-foot"><span class="queue-price">Checklist CAT-11 completo</span>' +
        '<div class="queue-btns"><button type="button" class="btn-xs danger" data-action="reject" data-id="' + item.id + '">Rechazar</button>' +
        '<button type="button" class="btn-xs brand" data-action="approve" data-id="' + item.id + '">Aprobar</button></div></div>' +
        '</article>';
    }).join("");
  }

  function reportsHtml() {
    if (!demo.reports.length) {
      return '<div class="admin-empty">' + icon("check-circle") + '<strong>Sin reportes abiertos</strong>La comunidad está tranquila por ahora.</div>';
    }
    return '<div class="report-list">' + demo.reports.map(function (r) {
      return '<div class="report-row" data-report="' + r.id + '">' +
        '<span class="report-icon">' + icon("flag") + '</span>' +
        '<div class="report-main"><b>' + esc(r.target) + '</b><small>' + esc(r.reason) + ' · ' + esc(r.when) + ' · reportante anónimo</small></div>' +
        '<span class="severity severity-' + r.severity.toLowerCase() + '">' + esc(r.severity) + '</span>' +
        '<div class="report-actions"><button type="button" class="mini-action" data-action="dismiss" data-id="' + r.id + '">Desestimar</button>' +
        '<button type="button" class="mini-action" data-action="sanction" data-id="' + r.id + '">Sancionar</button></div>' +
        '</div>';
    }).join("") + '</div>' +
    '<div class="sanction-note">' + icon("shield") + 'Las evidencias se almacenan con acceso restringido y la identidad del reportante nunca se expone.</div>';
  }

  function sanctionsHtml() {
    return '<div class="panel table-panel" style="margin-top:0"><div class="panel-head"><h4>Historial de sanciones</h4><span>Decisiones auditadas</span></div>' +
      '<table class="data-table"><thead><tr><th>Producto</th><th>Motivo</th><th>Duración</th><th class="num">Estado</th></tr></thead><tbody>' +
      '<tr><td><span class="product-cell"><span class="thumb g-rose">❋</span><span><b>Mockups editoriales</b><small>Norte Studio</small></span></span></td><td>Contenido no original · CAT-14</td><td>7 días · CAT-16</td><td class="num"><span class="status status-archivado">cumplida</span></td></tr>' +
      '<tr><td><span class="product-cell"><span class="thumb g-gold">◐</span><span><b>Guía de fotografía</b><small>Sara Peña</small></span></span></td><td>Metadatos engañosos · CAT-14</td><td>3 días · CAT-16</td><td class="num"><span class="status status-en_revision">vigente</span></td></tr>' +
      '</tbody></table></div>' +
      '<div class="sanction-note">' + icon("shield") + 'Cada sanción notifica a las partes y publica un evento de auditoría.</div>';
  }

  function adminHtml() {
    var queueCount = demo.queue.length;
    var reportCount = demo.reports.length;
    var body = demo.adminTab === "reports" ? reportsHtml() : demo.adminTab === "sanctions" ? sanctionsHtml() : '<div class="queue-grid">' + queueHtml() + '</div>';

    return '<div class="dash">' +
      '<div class="dash-top"><div class="dash-title"><h3>Moderación y control</h3><p>Revisa publicaciones, atiende reportes y audita sanciones.</p></div>' +
      '<div class="admin-tabs" role="tablist" aria-label="Secciones de administración">' +
      '<button type="button" class="admin-tab' + (demo.adminTab === "queue" ? " is-active" : "") + '" data-action="admin-tab" data-tab="queue">Cola <span class="count">' + queueCount + '</span></button>' +
      '<button type="button" class="admin-tab' + (demo.adminTab === "reports" ? " is-active" : "") + '" data-action="admin-tab" data-tab="reports">Reportes <span class="count">' + reportCount + '</span></button>' +
      '<button type="button" class="admin-tab' + (demo.adminTab === "sanctions" ? " is-active" : "") + '" data-action="admin-tab" data-tab="sanctions">Sanciones</button>' +
      '</div></div>' + body + '</div>';
  }

  function communityHtml() {
    var feedItems = data.feed.map(function (item, index) {
      var following = !!demo.following[item.author];
      var liked = !!demo.likes[index];
      return '<div class="feed-item">' +
        '<span class="feed-avatar ' + item.gradient + '">' + esc(item.author.charAt(0)) + '</span>' +
        '<div class="feed-body"><p><b>' + esc(item.author) + '</b> ' + esc(item.action) + ' <span>' + esc(item.product) + '</span></p>' +
        '<div class="feed-time">' + esc(item.when) + '</div>' +
        '<div class="feed-product"><span class="thumb ' + item.gradient + '">' + esc(item.glyph) + '</span><span><b>' + esc(item.product) + '</b><small>Producto digital · descarga inmediata</small></span></div>' +
        '<div class="feed-actions"><button type="button" class="follow-btn' + (following ? " is-following" : "") + '" data-action="follow" data-author="' + esc(item.author) + '">' + (following ? "Siguiendo" : "Seguir") + '</button>' +
        '<button type="button" class="like-btn' + (liked ? " is-liked" : "") + '" data-action="like" data-index="' + index + '">' + icon("star") + ' ' + (item.likes + (liked ? 1 : 0)) + '</button></div>' +
        '</div></div>';
    }).join("");

    var bars = [
      { star: 5, pct: 74 },
      { star: 4, pct: 19 },
      { star: 3, pct: 5 },
      { star: 2, pct: 2 },
      { star: 1, pct: 0 }
    ].map(function (row) {
      return '<div class="rating-bar"><span>' + row.star + '★</span><div class="track"><i style="width:' + row.pct + '%"></i></div><span>' + row.pct + '%</span></div>';
    }).join("");

    var reviewItems = data.reviews.map(function (review) {
      return '<div class="review-item"><div class="review-head"><span class="avatar">' + esc(review.author.charAt(0)) + '</span><b>' + esc(review.author) + '</b>' +
        (review.verified ? '<span class="verified">' + icon("check") + ' verificada</span>' : "") +
        '<small>' + esc(review.when) + '</small></div>' +
        '<div class="review-stars">' + "★".repeat(review.stars) + "☆".repeat(5 - review.stars) + '</div>' +
        '<p class="review-text">' + esc(review.text) + '</p></div>';
    }).join("");

    var interests = Object.keys(demo.interests).map(function (name) {
      return '<span class="' + (demo.interests[name] ? "" : "off") + '" data-action="interest" data-name="' + esc(name) + '">' + esc(name) + '</span>';
    }).join("");

    return '<div class="community-grid">' +
      '<div class="community-col">' +
      '<div class="dash-top"><div class="dash-title"><h3>Tu comunidad</h3><p>Novedades de los productores que sigues.</p></div>' +
      '<button type="button" class="btn-xs ghost" data-action="side-note">Ajustar intereses</button></div>' +
      '<div class="feed-card"><div class="panel-head"><h4>Feed de seguidos</h4><span>' + data.feed.length + ' novedades</span></div>' + feedItems + '</div>' +
      '<div class="interests-card"><h4>Intereses</h4><p>Las recomendaciones se ajustan a lo que eliges.</p><div class="interest-chips">' + interests + '</div></div>' +
      '</div>' +
      '<div class="community-col">' +
      '<div class="rating-card"><div class="rating-top"><span class="rating-big">4,8</span><div><div class="rating-stars">★★★★★</div><div class="rating-meta">42 reseñas · 96 % compras verificadas</div></div></div>' +
      '<div class="rating-bars">' + bars + '</div></div>' +
      '<div class="review-card"><div class="panel-head"><h4>Reseñas recientes</h4><span>Nebula</span></div>' + reviewItems + '</div>' +
      '</div></div>';
  }

  var screens = { store: storeHtml, producer: producerHtml, admin: adminHtml, community: communityHtml };

  function renderDemo() {
    if (!demoScreen) return;
    demoScreen.innerHTML = screens[demo.screen]();
    if (demoUrl) demoUrl.textContent = screenUrls[demo.screen];
  }

  roleTabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      demo.screen = tab.getAttribute("data-screen");
      demo.activeProduct = null;
      roleTabs.forEach(function (other) {
        var active = other === tab;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-selected", active ? "true" : "false");
      });
      renderDemo();
      demoScreen.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  });

  function updateStoreGrid() {
    var grid = $("#storeGrid");
    var count = $("#storeCount");
    if (!grid) return;
    var products = filteredProducts();
    grid.innerHTML = storeGridHtml(products);
    if (count) count.textContent = products.length + " productos publicados";
  }

  if (demoScreen) {
    demoScreen.addEventListener("input", function (event) {
      if (event.target.id === "storeSearch") {
        demo.query = event.target.value;
        updateStoreGrid();
      }
    });

    demoScreen.addEventListener("click", function (event) {
      var target = event.target.closest("[data-action]");
      if (!target) return;
      var action = target.getAttribute("data-action");

      if (action === "filter-cat") {
        demo.category = target.getAttribute("data-cat");
        renderDemo();
        return;
      }

      if (action === "open-product") {
        demo.activeProduct = target.getAttribute("data-id");
        renderDemo();
        return;
      }

      if (action === "close-modal") {
        if (event.target !== target && target.classList.contains("product-modal-layer")) return;
        if (target.classList.contains("product-modal-layer") && event.target !== target) return;
        demo.activeProduct = null;
        renderDemo();
        return;
      }

      if (action === "buy") {
        var id = target.getAttribute("data-id");
        demo.licenses[id] = true;
        renderDemo();
        toast("Licencia emitida · descarga firmada por 10 minutos.");
        return;
      }

      if (action === "send-review") {
        var index = Number(target.getAttribute("data-index"));
        if (demo.producer[index]) demo.producer[index].state = "en_revision";
        renderDemo();
        toast("Producto enviado a revisión. La cola FIFO lo recibirá.");
        return;
      }

      if (action === "reactivate") {
        var reactivateIndex = Number(target.getAttribute("data-index"));
        if (demo.producer[reactivateIndex]) demo.producer[reactivateIndex].state = "publicado";
        renderDemo();
        toast("Producto reactivado y publicado.");
        return;
      }

      if (action === "new-product") {
        toast("En la app real abrirías el formulario de producto en borrador.");
        return;
      }

      if (action === "admin-tab") {
        demo.adminTab = target.getAttribute("data-tab");
        renderDemo();
        return;
      }

      if (action === "approve" || action === "reject") {
        var queueId = target.getAttribute("data-id");
        var card = target.closest(".queue-card");
        if (card) card.classList.add("is-gone");
        window.setTimeout(function () {
          demo.queue = demo.queue.filter(function (item) { return item.id !== queueId; });
          renderDemo();
        }, 240);
        toast(
          action === "approve"
            ? "Producto aprobado · evento product.reviewed publicado."
            : "Rechazo registrado con motivo CAT-14 y notificación al productor.",
          action === "reject" ? "warn" : undefined
        );
        return;
      }

      if (action === "dismiss" || action === "sanction") {
        var reportId = target.getAttribute("data-id");
        demo.reports = demo.reports.filter(function (item) { return item.id !== reportId; });
        renderDemo();
        toast(
          action === "sanction"
            ? "Sanción CAT-15 aplicada y auditada."
            : "Reporte desestimado. La decisión quedó registrada.",
          action === "sanction" ? "warn" : undefined
        );
        return;
      }

      if (action === "follow") {
        var author = target.getAttribute("data-author");
        demo.following[author] = !demo.following[author];
        renderDemo();
        toast(demo.following[author] ? "Ahora sigues a " + author + "." : "Dejaste de seguir a " + author + ".");
        return;
      }

      if (action === "like") {
        var likeIndex = target.getAttribute("data-index");
        demo.likes[likeIndex] = !demo.likes[likeIndex];
        renderDemo();
        return;
      }

      if (action === "interest") {
        var name = target.getAttribute("data-name");
        demo.interests[name] = !demo.interests[name];
        target.classList.toggle("off", !demo.interests[name]);
        toast("Intereses actualizados. Las recomendaciones se recalcularán.");
        return;
      }

      if (action === "side-note" || action === "row-note") {
        toast("Esta acción está simulada; en la app real ejecuta su flujo completo.");
      }
    });

    renderDemo();
  }

  /* ------------------------------------------------------------------
     Estado de la API (para el explorador)
     ------------------------------------------------------------------ */
  var envPill = $("#envPill");
  var envLabel = $("#envLabel");

  function apiBase() {
    var stored = "";
    try { stored = localStorage.getItem("digiverso.base") || ""; } catch (error) { stored = ""; }
    if (stored) return stored.replace(/\/+$/, "");
    if (location.protocol === "http:" || location.protocol === "https:") {
      if (location.port === "4173") return location.origin;
      return "http://localhost:8000";
    }
    return "http://localhost:8000";
  }

  function setEnv(online) {
    if (!envPill) return;
    envPill.classList.toggle("is-online", !!online);
    if (envLabel) envLabel.textContent = online ? "API conectada" : "Modo demo";
    envPill.title = online
      ? "La API local respondió correctamente"
      : "API local no disponible; se muestran respuestas de ejemplo";
  }

  function probeApi() {
    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, 2200);
    fetch(apiBase() + "/openapi.json", { signal: controller.signal, headers: { Accept: "application/json" } })
      .then(function (response) {
        clearTimeout(timer);
        setEnv(response.ok);
      })
      .catch(function () {
        clearTimeout(timer);
        setEnv(false);
      });
  }

  if (envPill) {
    envPill.addEventListener("click", function () {
      envLabel.textContent = "Comprobando…";
      probeApi();
    });
    window.setTimeout(probeApi, 900);
  }

  var docsLink = $("#docsLink");
  if (docsLink) docsLink.href = apiBase() + "/docs";

  document.addEventListener("digiverso:base", function (event) {
    if (docsLink) docsLink.href = event.detail + "/docs";
    setEnv(false);
  });
})();
