/* Digiverso Showcase — explorador de API con respaldo de ejemplos */
(function () {
  "use strict";

  var data = window.DIGIVERSO_DATA;
  var DS = window.DS || {};
  var esc = DS.esc || function (v) { return String(v == null ? "" : v); };
  var icon = DS.icon || function () { return ""; };
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  var listEl = $("#apiList");
  var countEl = $("#apiCount");
  var searchEl = $("#apiSearch");
  var baseEl = $("#apiBase");
  var tokenEl = $("#apiToken");
  var resetEl = $("#apiReset");
  var methodEl = $("#apiMethod");
  var pathEl = $("#apiPath");
  var groupEl = $("#apiGroup");
  var titleEl = $("#apiTitle");
  var descEl = $("#apiDesc");
  var paramsEl = $("#apiParams");
  var bodyWrap = $("#apiBodyWrap");
  var bodyEl = $("#apiBody");
  var formatEl = $("#apiFormat");
  var sendEl = $("#apiSend");
  var noteEl = $("#apiNote");
  var statusEl = $("#respStatus");
  var metaEl = $("#respMeta");
  var respEl = $("#respBody");
  var copyEl = $("#copyResponse");
  var demoNote = $("#demoNote");
  var docsLink = $("#docsLink");

  if (!listEl || !data) return;

  var selected = data.endpoints[0];
  var lastResponse = "";
  var baseTimer = null;

  function stored(key, fallback) {
    try {
      var value = localStorage.getItem(key);
      return value == null ? fallback : value;
    } catch (error) {
      return fallback;
    }
  }

  function store(key, value) {
    try { localStorage.setItem(key, value); } catch (error) { /* modo privado */ }
  }

  function currentBase() {
    var value = (baseEl && baseEl.value ? baseEl.value : "").trim().replace(/\/+$/, "");
    return value || "http://localhost:8000";
  }

  function setNote(text, kind) {
    if (!noteEl) return;
    noteEl.textContent = text;
    noteEl.className = "api-note" + (kind ? " is-" + kind : "");
  }

  function setStatus(code, label, kind) {
    if (!statusEl) return;
    statusEl.textContent = label || String(code);
    statusEl.className = "status-pill" + (kind ? " is-" + kind : "");
  }

  /* ---------- lista de endpoints ---------- */
  function matches(endpoint, term) {
    if (!term) return true;
    var haystack = (endpoint.title + " " + endpoint.path + " " + endpoint.method + " " + endpoint.desc).toLowerCase();
    return haystack.indexOf(term) !== -1;
  }

  function renderList(term) {
    var query = (term || "").trim().toLowerCase();
    var groups = {};
    var visible = 0;

    data.endpoints.forEach(function (endpoint) {
      if (!matches(endpoint, query)) return;
      visible += 1;
      if (!groups[endpoint.group]) groups[endpoint.group] = [];
      groups[endpoint.group].push(endpoint);
    });

    if (countEl) countEl.textContent = visible;

    if (!visible) {
      listEl.innerHTML = '<div class="api-group-label">Sin resultados</div>';
      return;
    }

    var html = Object.keys(groups).map(function (group) {
      var meta = data.groups[group] || { label: group };
      var items = groups[group].map(function (endpoint) {
        var method = endpoint.method.toLowerCase();
        return '<button type="button" class="api-item' + (endpoint === selected ? " is-active" : "") + '" data-endpoint="' + endpoint.id + '">' +
          '<span class="method method-' + method + '">' + endpoint.method + '</span>' +
          '<span class="item-text"><b>' + esc(endpoint.title) + '</b><small>' + esc(endpoint.path) + '</small></span>' +
          '</button>';
      }).join("");
      return '<div class="api-group-label">' + esc(meta.label) + '</div>' + items;
    }).join("");

    listEl.innerHTML = html;
  }

  /* ---------- detalle del endpoint ---------- */
  function paramField(param) {
    var value = param.example == null ? "" : param.example;
    return '<div class="param-field">' +
      '<label for="param-' + esc(param.name) + '">' + esc(param.name) +
      (param.in === "path" ? ' <i>*</i>' : "") +
      '<em>' + esc(param.in === "path" ? "ruta" : "query") + '</em></label>' +
      '<input type="text" id="param-' + esc(param.name) + '" data-param="' + esc(param.name) + '" data-in="' + esc(param.in) + '" value="' + esc(value) + '" spellcheck="false" autocomplete="off">' +
      '</div>';
  }

  function renderEndpoint() {
    if (!selected) return;
    var groupMeta = data.groups[selected.group] || { label: selected.group };
    var method = selected.method.toLowerCase();

    methodEl.textContent = selected.method;
    methodEl.className = "method method-" + method;
    pathEl.textContent = selected.path;
    groupEl.textContent = groupMeta.label;
    titleEl.textContent = selected.title;
    descEl.textContent = selected.desc;

    var fields = [];
    (selected.params || []).forEach(function (param) { fields.push(paramField(param)); });
    (selected.headers || []).forEach(function (header) {
      fields.push('<div class="param-field"><label for="header-' + esc(header.name) + '">' + esc(header.name) +
        '<em>header</em></label><input type="text" id="header-' + esc(header.name) + '" data-header="' + esc(header.name) +
        '" value="' + esc(header.example || "") + '" spellcheck="false" autocomplete="off"></div>');
    });
    paramsEl.innerHTML = fields.join("");
    paramsEl.hidden = !fields.length;

    var hasBody = Object.prototype.hasOwnProperty.call(selected, "body");
    bodyWrap.hidden = !hasBody;
    if (hasBody) {
      bodyEl.value = JSON.stringify(selected.body, null, 2);
    }

    if (selected.auth && tokenEl && !tokenEl.value) {
      setNote("Este endpoint requiere token Bearer. Pégalo arriba o usa el ejemplo.", "warn");
    } else {
      setNote("Se ejecutará contra " + currentBase() + ".");
    }

    var storedResponse = stored("digiverso.response." + selected.id, "");
    if (storedResponse) {
      try {
        lastResponse = JSON.stringify(JSON.parse(storedResponse), null, 2);
      } catch (error) {
        lastResponse = storedResponse;
      }
      paintResponse(lastResponse, "", false);
      setStatus(200, "última respuesta");
    } else {
      lastResponse = JSON.stringify(selected.sample, null, 2);
      paintResponse(lastResponse, "Respuesta de ejemplo del contrato: la API local no respondió.", true);
      setStatus(200, "200 · ejemplo");
    }

    if (metaEl) metaEl.textContent = "— ms · " + byteSize(lastResponse);
  }

  function byteSize(text) {
    var bytes = new Blob([text]).size;
    if (bytes < 1024) return bytes + " B";
    return (bytes / 1024).toFixed(1) + " KB";
  }

  function highlightJson(text) {
    var safe = esc(text);
    return safe.replace(/(&quot;(?:[^&]|&(?!quot;))*?&quot;)(\s*:)?|\b(true|false|null)\b|(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)/gi,
      function (match, str, colon, bool, num) {
        if (str) {
          return colon ? '<span class="j-key">' + str + '</span>' + colon : '<span class="j-str">' + str + '</span>';
        }
        if (bool) {
          return '<span class="' + (bool === "null" ? "j-null" : "j-bool") + '">' + bool + '</span>';
        }
        if (num) return '<span class="j-num">' + num + '</span>';
        return match;
      });
  }

  function paintResponse(text, note, isSample) {
    lastResponse = text;
    if (respEl) respEl.innerHTML = highlightJson(text);
    if (demoNote) {
      demoNote.hidden = !isSample;
      if (isSample) {
        var span = demoNote.querySelector("span");
        if (span) span.innerHTML = '<strong>Respuesta de ejemplo.</strong> ' + esc(note || "") +
          ' Arranca la API con <code>iniciar.bat</code> o <code>python server.py</code> y vuelve a enviar la petición.';
      }
    }
    if (metaEl) metaEl.textContent = "— ms · " + byteSize(text);
  }

  /* ---------- envío ---------- */
  function collectParams() {
    var pathValues = {};
    var query = [];
    $$("[data-param]", paramsEl).forEach(function (input) {
      var name = input.getAttribute("data-param");
      var value = input.value.trim();
      if (input.getAttribute("data-in") === "path") {
        pathValues[name] = value || input.placeholder || "id";
      } else {
        query.push([name, value]);
      }
    });
    return { path: pathValues, query: query };
  }

  function buildUrl(endpoint, collected) {
    var path = endpoint.path.replace(/\{([^}]+)\}/g, function (match, name) {
      return encodeURIComponent(collected.path[name] || "1");
    });
    var url = currentBase() + path;
    var usable = collected.query.filter(function (pair) { return pair[1] !== ""; });
    if (usable.length) {
      url += (url.indexOf("?") === -1 ? "?" : "&") + usable.map(function (pair) {
        return encodeURIComponent(pair[0]) + "=" + encodeURIComponent(pair[1]);
      }).join("&");
    }
    return url;
  }

  function fallback(reason) {
    setStatus(0, "demo", "loading");
    setNote(reason, "warn");
    var text = JSON.stringify(selected.sample, null, 2);
    paintResponse(text, "La API local no respondió.", true);
    if (metaEl) metaEl.textContent = "— ms · " + byteSize(text) + " · simulado";
    setStatus(200, "200 · ejemplo");
  }

  function send() {
    if (!selected) return;
    if (sendEl) sendEl.disabled = true;
    setStatus(0, "enviando", "loading");
    if (metaEl) metaEl.textContent = "esperando respuesta…";
    setNote("Consultando " + currentBase() + "…");

    var started = performance.now();
    var collected = collectParams();
    var url = buildUrl(selected, collected);
    var headers = { Accept: "application/json" };
    var token = tokenEl ? tokenEl.value.trim() : "";
    if (token) headers.Authorization = "Bearer " + token;
    $$("[data-header]", paramsEl).forEach(function (input) {
      if (input.value.trim()) headers[input.getAttribute("data-header")] = input.value.trim();
    });

    var options = { method: selected.method, headers: headers, mode: "cors" };
    if (!bodyWrap.hidden && bodyEl.value.trim()) {
      try {
        JSON.parse(bodyEl.value);
      } catch (error) {
        setStatus(0, "JSON inválido", "error");
        setNote("El cuerpo no es JSON válido: " + error.message, "warn");
        if (sendEl) sendEl.disabled = false;
        return;
      }
      headers["Content-Type"] = "application/json";
      options.body = bodyEl.value.trim();
    }

    if (selected.auth && !token) {
      setNote("Sin token: la API real responderá 401. Se muestra el ejemplo si falla.", "warn");
    }

    var controller = new AbortController();
    options.signal = controller.signal;
    var timer = setTimeout(function () { controller.abort(); }, 9000);

    fetch(url, options)
      .then(function (response) {
        var ms = Math.round(performance.now() - started);
        return response.text().then(function (text) {
          clearTimeout(timer);
          var proxyDown = !response.ok && response.status >= 502 &&
            /No se pudo conectar con la API local/i.test(text);
          if (proxyDown) {
            fallback("La API local no está disponible (" + currentBase() + "). Mostrando el contrato de ejemplo.");
            return;
          }
          var pretty = text;
          try { pretty = JSON.stringify(JSON.parse(text), null, 2); } catch (error) { /* texto plano */ }
          lastResponse = pretty;
          if (respEl) respEl.innerHTML = highlightJson(pretty);
          if (demoNote) demoNote.hidden = true;
          setStatus(response.status, response.status + " " + (response.statusText || "OK"), response.ok ? undefined : "error");
          if (metaEl) metaEl.textContent = ms + " ms · " + byteSize(pretty);
          setNote("Respuesta recibida de " + currentBase() + ".", "ok");
          store("digiverso.response." + selected.id, pretty);
        });
      })
      .catch(function () {
        clearTimeout(timer);
        fallback("Sin conexión con " + currentBase() + ". Mostrando el contrato de ejemplo.");
      })
      .then(function () {
        if (sendEl) sendEl.disabled = false;
      });
  }

  /* ---------- eventos ---------- */
  listEl.addEventListener("click", function (event) {
    var item = event.target.closest("[data-endpoint]");
    if (!item) return;
    var id = item.getAttribute("data-endpoint");
    selected = data.endpoints.filter(function (endpoint) { return endpoint.id === id; })[0] || selected;
    renderList(searchEl ? searchEl.value : "");
    renderEndpoint();
  });

  if (searchEl) {
    searchEl.addEventListener("input", function () {
      renderList(searchEl.value);
    });
  }

  if (sendEl) sendEl.addEventListener("click", send);

  if (formatEl) {
    formatEl.addEventListener("click", function () {
      try {
        bodyEl.value = JSON.stringify(JSON.parse(bodyEl.value), null, 2);
        setNote("Cuerpo formateado correctamente.");
      } catch (error) {
        setNote("JSON inválido: " + error.message, "warn");
      }
    });
  }

  if (copyEl) {
    copyEl.addEventListener("click", function () {
      var text = lastResponse || "";
      var done = function () { setNote("Respuesta copiada al portapapeles.", "ok"); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(function () { legacyCopy(text, done); });
      } else {
        legacyCopy(text, done);
      }
    });
  }

  function legacyCopy(text, done) {
    var area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try { document.execCommand("copy"); done(); } catch (error) { setNote("No se pudo copiar automáticamente.", "warn"); }
    area.remove();
  }

  if (baseEl) {
    var servedByShowcase = /^https?:$/.test(location.protocol) && location.port === "4173";
    var defaultBase = servedByShowcase ? location.origin : "http://localhost:8000";
    baseEl.value = stored("digiverso.base", defaultBase);
    baseEl.addEventListener("input", function () {
      clearTimeout(baseTimer);
      baseTimer = setTimeout(function () {
        store("digiverso.base", currentBase());
        document.dispatchEvent(new CustomEvent("digiverso:base", { detail: currentBase() }));
        setNote("URL base actualizada: " + currentBase() + ".");
      }, 450);
    });
  }

  if (tokenEl) {
    tokenEl.value = stored("digiverso.token", "");
    tokenEl.addEventListener("input", function () {
      store("digiverso.token", tokenEl.value.trim());
    });
  }

  if (resetEl) {
    resetEl.addEventListener("click", function () {
      store("digiverso.base", "");
      store("digiverso.token", "");
      if (baseEl) baseEl.value = "http://localhost:8000";
      if (tokenEl) tokenEl.value = "";
      document.dispatchEvent(new CustomEvent("digiverso:base", { detail: "http://localhost:8000" }));
      setNote("URL y token restablecidos.");
    });
  }

  if (docsLink) docsLink.href = currentBase() + "/docs";

  renderList("");
  renderEndpoint();
})();
