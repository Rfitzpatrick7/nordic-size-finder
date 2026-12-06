(function () {
  "use strict";

  var LB_PER_KG = 2.20462;
  var CM_PER_IN = 2.54;
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // ---------------------------------------------------------------- height

  function setupHeight(form) {
    var boxes = form.querySelectorAll(".height-inputs .unit-box");
    function sync() {
      var metric = form.hunit.value === "metric";
      boxes.forEach(function (b) {
        b.hidden = b.classList.contains("metric") ? !metric : metric;
      });
    }
    form.querySelectorAll('input[name="hunit"]').forEach(function (r) {
      r.addEventListener("change", sync);
    });
    sync();
  }

  // Height in cm, or NaN when not entered.
  function heightCm(form) {
    if (form.hunit.value === "metric") return parseFloat(form.cm.value);
    var ft = parseFloat(form.feet.value);
    var inch = parseFloat(form.inches.value) || 0;
    if (!(ft > 0)) return NaN;
    return (ft * 12 + inch) * CM_PER_IN;
  }

  function poleSizes(cm) {
    function size(f) {
      var exact = cm * f;
      return { exact: exact, rounded: Math.round(exact / 5) * 5 };
    }
    return { Classic: size(0.83), Skate: size(0.89) };
  }

  // ---------------------------------------------------------------- camber

  // The hero ski: as the arch control points drop, the camber flattens.
  function skiPath(archY) {
    return "M24 64 Q44 102 124 102 C360 " + archY + " 840 " + archY + " 1076 102 Q1150 102 1178 96";
  }

  function pressSki() {
    var path = document.getElementById("ski-path");
    if (!path) return;
    var from = 38, to = 96;
    if (reduceMotion) {
      path.setAttribute("d", skiPath(to));
      return;
    }
    var start = null;
    function step(t) {
      if (start === null) start = t;
      var k = Math.min(1, (t - start) / 700);
      var eased = 1 - Math.pow(1 - k, 3);
      path.setAttribute("d", skiPath(from + (to - from) * eased));
      if (k < 1) window.requestAnimationFrame(step);
    }
    window.requestAnimationFrame(step);
  }

  // ---------------------------------------------------------------- skis

  function inUnit(weight, userUnit, rowUnit) {
    if (userUnit === rowUnit) return weight;
    return userUnit === "lb" ? weight / LB_PER_KG : weight * LB_PER_KG;
  }

  function mid(r) {
    return r.hi === null ? r.lo : (r.lo + r.hi) / 2;
  }

  function sizeLabel(r) {
    return r.n !== null ? r.l + " cm" : "size " + r.l;
  }

  function sizeBlock(r) {
    return r.n !== null
      ? '<span class="num">' + esc(r.l) + '</span><span class="u">cm</span>'
      : '<span class="u">Size</span> <span class="num">' + esc(r.l) + "</span>";
  }

  function pick(matches, w, level) {
    var lengths = [];
    matches.forEach(function (r) {
      if (lengths.indexOf(r.l) === -1) lengths.push(r.l);
    });
    var length;
    if (level === "beginner") {
      length = lengths[0];
    } else if (level === "advanced") {
      length = lengths[lengths.length - 1];
    } else {
      var best = null;
      matches.forEach(function (r) {
        var d = Math.abs(mid(r) - w);
        if (best === null || d < best.d) best = { d: d, l: r.l };
      });
      length = best.l;
    }
    var atLength = matches.filter(function (r) { return r.l === length; });
    atLength.sort(function (a, b) { return Math.abs(mid(a) - w) - Math.abs(mid(b) - w); });
    var chosen = atLength[0];
    return { chosen: chosen, others: matches.filter(function (r) { return r !== chosen; }) };
  }

  function groupBySlug(list) {
    var order = [], map = {};
    list.forEach(function (r) {
      if (!map[r.s]) { map[r.s] = []; order.push(r.s); }
      map[r.s].push(r);
    });
    return order.map(function (s) { return map[s]; });
  }

  function skiCalculator(form, rows) {
    var out = document.getElementById("results");
    setupHeight(form);

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var weight = parseFloat(form.weight.value);
      var unit = form.unit.value;
      var technique = form.technique.value;
      var level = form.level.value;
      var hcm = heightCm(form);

      if (!(weight > 0)) {
        out.innerHTML = '<p class="notice">Enter your weight to see your ski sizes.</p>';
        form.weight.focus();
        return;
      }

      var lb = unit === "lb" ? weight : weight * LB_PER_KG;
      var kg = unit === "kg" ? weight : weight / LB_PER_KG;
      var fits = [], misses = [];

      groupBySlug(rows.filter(function (r) { return r.t === technique; })).forEach(function (modelRows) {
        var first = modelRows[0];
        var w = inUnit(weight, unit, first.u);
        var matches = modelRows.filter(function (r) {
          return w >= r.lo && (r.hi === null || w <= r.hi);
        });
        if (matches.length) {
          var p = pick(matches, w, level);
          fits.push({ model: first, chosen: p.chosen, others: p.others });
        } else {
          misses.push(first);
        }
      });

      var html = '<div class="results-head"><h2>' +
        (fits.length
          ? fits.length + " " + esc(technique.toLowerCase()) + " ski" + (fits.length === 1 ? "" : "s") + " fit " +
            Math.round(lb) + " lb (" + Math.round(kg) + " kg)"
          : "No " + esc(technique.toLowerCase()) + " ski in our charts lists " + Math.round(lb) + " lb (" + Math.round(kg) + " kg)") +
        "</h2>";

      if (hcm > 0) {
        var pole = poleSizes(hcm)[technique];
        var rough = Math.round((hcm / CM_PER_IN) * 2.6 + (technique === "Classic" ? 15 : 5));
        html += '<p class="pole-line"><strong>' + esc(technique) + " poles: " + pole.rounded + " cm</strong> " +
          '<span class="muted">(exact ' + pole.exact.toFixed(0) + " cm).</span> " +
          'Height rule of thumb for skis: about ' + rough + " cm. When it differs from a brand's chart below, trust the chart.</p>";
      }
      html += "</div>";

      if (fits.length) {
        html += '<div class="grid">';
        fits.forEach(function (f) {
          html += '<article class="result ' + esc(f.model.w) + '">' +
            '<p class="cat">' + esc(f.model.c) + "</p>" +
            "<h3>" + esc(f.model.b) + " " + esc(f.model.m) + "</h3>" +
            '<p class="size">' + sizeBlock(f.chosen) + "</p>" +
            (f.chosen.f ? '<p class="flex">' + esc(f.chosen.f) + " flex</p>" : "") +
            (f.others.length
              ? '<p class="also">Also fits: ' + f.others.map(function (r) {
                  return esc(sizeLabel(r) + (r.f ? " " + r.f.toLowerCase() : ""));
                }).join(", ") + "</p>"
              : "") +
            '<a class="chart-link" href="skis/' + esc(f.model.s) + '/index.html">See the ' + esc(f.model.m) + " chart</a>" +
            "</article>";
        });
        html += "</div>";
      }

      if (misses.length) {
        html += '<p class="small">No size listed for your weight on: ' +
          misses.map(function (m) { return esc(m.b + " " + m.m); }).join(", ") + ".</p>";
      }
      html += '<p class="small">From each brand\'s published weight chart. Confirm with a ski shop before you buy, especially race skis.</p>';

      out.innerHTML = html;
      pressSki();
      out.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
    });
  }

  // ---------------------------------------------------------------- poles

  function poleCalculator(form) {
    var out = document.getElementById("pole-results");
    setupHeight(form);

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var hcm = heightCm(form);
      if (!(hcm > 80 && hcm < 230)) {
        out.innerHTML = '<p class="notice">Enter your height to see your pole sizes.</p>';
        (form.hunit.value === "metric" ? form.cm : form.feet).focus();
        return;
      }
      var p = poleSizes(hcm);
      var inches = hcm / CM_PER_IN;
      var heightText = Math.floor(inches / 12) + " ft " + Math.round(inches % 12) + " in (" + Math.round(hcm) + " cm)";
      out.innerHTML =
        '<div class="results-head"><h2>Pole sizes for ' + esc(heightText) + "</h2></div>" +
        '<div class="grid two">' +
        '<article class="result wax-blue"><p class="cat">Classic</p><h3>Classic poles</h3>' +
        '<p class="size"><span class="num">' + p.Classic.rounded + '</span><span class="u">cm</span></p>' +
        '<p class="also">Exact: ' + p.Classic.exact.toFixed(1) + " cm. Reaches about your armpit.</p></article>" +
        '<article class="result wax-violet"><p class="cat">Skate</p><h3>Skate poles</h3>' +
        '<p class="size"><span class="num">' + p.Skate.rounded + '</span><span class="u">cm</span></p>' +
        '<p class="also">Exact: ' + p.Skate.exact.toFixed(1) + " cm. Reaches about your nose.</p></article>" +
        "</div>" +
        '<p class="small">Rounded to the nearest 5 cm, the step most poles are sold in.</p>';
      out.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
    });
  }

  // ---------------------------------------------------------------- start

  var skiForm = document.getElementById("calc");
  var data = document.getElementById("ski-data");
  if (skiForm && data) skiCalculator(skiForm, JSON.parse(data.textContent));

  var poleForm = document.getElementById("poles");
  if (poleForm) poleCalculator(poleForm);
})();
