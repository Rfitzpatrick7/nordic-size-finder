(function () {
  "use strict";

  var LB_PER_KG = 2.20462;
  var rows = JSON.parse(document.getElementById("ski-data").textContent);
  var form = document.getElementById("calc");
  var out = document.getElementById("results");

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function sizeLabel(r) {
    return r.n !== null ? r.l + " cm" : "Size " + r.l;
  }

  function choiceLabel(r) {
    return sizeLabel(r) + (r.f ? " (" + r.f.toLowerCase() + " flex)" : "");
  }

  // Weight converted into the unit a chart row was published in.
  function inUnit(weight, userUnit, rowUnit) {
    if (userUnit === rowUnit) return weight;
    return userUnit === "lb" ? weight / LB_PER_KG : weight * LB_PER_KG;
  }

  function mid(r) {
    return r.hi === null ? r.lo : (r.lo + r.hi) / 2;
  }

  function pick(matches, w, level) {
    // Distinct lengths in chart order.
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
    var others = matches.filter(function (r) { return r !== chosen; });
    return { chosen: chosen, others: others };
  }

  function groupBySlug(list) {
    var order = [];
    var map = {};
    list.forEach(function (r) {
      if (!map[r.s]) {
        map[r.s] = [];
        order.push(r.s);
      }
      map[r.s].push(r);
    });
    return order.map(function (s) { return map[s]; });
  }

  function render(e) {
    if (e) e.preventDefault();
    var weight = parseFloat(form.weight.value);
    var unit = form.unit.value;
    var technique = form.technique.value;
    var level = form.level.value;
    var height = parseFloat(form.height.value);

    if (!(weight > 0)) {
      out.innerHTML = '<p class="card warn">Enter your weight to see sizes.</p>';
      form.weight.focus();
      return;
    }

    var lb = unit === "lb" ? weight : weight * LB_PER_KG;
    var kg = unit === "kg" ? weight : weight / LB_PER_KG;
    var models = groupBySlug(rows.filter(function (r) { return r.t === technique; }));
    var fits = [];
    var misses = [];

    models.forEach(function (modelRows) {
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

    var html = "";
    html += '<h2 class="results-title">' + fits.length + " " + esc(technique.toLowerCase()) +
      " ski" + (fits.length === 1 ? "" : "s") + " list a size for " +
      Math.round(lb) + " lb (" + Math.round(kg) + " kg)</h2>";

    if (fits.length) {
      html += '<div class="grid">';
      fits.forEach(function (f) {
        html += '<article class="card result">' +
          '<p class="tag">' + esc(f.model.c) + "</p>" +
          "<h3>" + esc(f.model.b + " " + f.model.m) + "</h3>" +
          '<p class="size">' + esc(sizeLabel(f.chosen)) + "</p>" +
          (f.chosen.f ? '<p class="flex">' + esc(f.chosen.f) + " flex</p>" : "") +
          (f.others.length
            ? '<p class="small">Also fits: ' + f.others.map(function (r) { return esc(choiceLabel(r)); }).join(", ") + "</p>"
            : "") +
          '<a href="skis/' + esc(f.model.s) + '/index.html">Full size chart</a>' +
          "</article>";
      });
      html += "</div>";
    }

    if (height > 0) {
      var rough = Math.round(height * 2.6 + (technique === "Classic" ? 15 : 5));
      html += '<p class="card note">Rule of thumb from your height: about ' + rough +
        " cm. When it differs from a brand's chart above, trust the chart.</p>";
    }

    if (misses.length) {
      html += '<p class="small">No size listed for your weight on: ' +
        misses.map(function (m) { return esc(m.b + " " + m.m); }).join(", ") + ".</p>";
    }

    html += '<p class="small">Based on each brand\'s published weight chart. Confirm with a ski shop before buying, especially for race skis.</p>';
    out.innerHTML = html;
    out.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  form.addEventListener("submit", render);
})();
