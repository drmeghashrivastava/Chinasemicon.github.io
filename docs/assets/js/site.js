// Charts, filters and the mobile menu. The page's text, figures and tables work without it.
(function () {
  'use strict';
  var root = document.documentElement;
  var data = JSON.parse(document.getElementById('chart-data').textContent);
  var NS = 'http://www.w3.org/2000/svg';
  var css = getComputedStyle(root);
  var colour = function (name) { return css.getPropertyValue(name).trim(); };

  function svg(parent, tag, attrs, text) {
    var node = document.createElementNS(NS, tag);
    Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    if (text !== undefined) node.textContent = text;
    parent.appendChild(node);
    return node;
  }
  function element(parent, tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    parent.appendChild(node);
    return node;
  }
  function format(value, places) {
    return value.toLocaleString('en-GB', { minimumFractionDigits: places, maximumFractionDigits: places });
  }

  // A figure with its unit. Shares printed as whole numbers keep no decimal.
  function reading(value, chart) {
    return chart.unit === '%' ? value.toLocaleString('en-GB', { maximumFractionDigits: 1 }) + '%' : format(value, chart.places) + chart.unit;
  }

  // One chart. Options: kind (line, bar or stack), series [{name, values, colour}], max, step,
  // places and unit (for the tooltip), first and last year, compact (small multiple), dark (on
  // burgundy), complete (first year in which a stack has every part). A chart by quarter has
  // periods (their names, used in place of years) and marks (measures: {at, name}).
  function draw(box, o) {
    box.replaceChildren();
    var W = box.clientWidth, H = box.clientHeight;
    if (!W || !H) return;
    var years = o.periods ? o.periods.map(function (_, i) { return i; })
      : data.years.filter(function (year) { return year >= (o.first || 0) && year <= o.last; });
    var named = function (year) { return o.periods ? o.periods[year].slice(5) + ' ' + o.periods[year].slice(0, 4) : year; };
    var bars = o.kind !== 'line', count = years.length, last = years[count - 1], span = count - 1;
    var low = o.min || 0, axis = o.step % 1 ? 1 : 0;
    var m = o.compact ? { t: 10, r: 8, b: 20, l: Math.max(26, 12 + 7 * Math.max(format(o.max, axis).length, format(low, axis).length)) } : { t: 22, r: 12, b: 26, l: o.max >= 1000 ? 44 : 34 };
    // Lines without a set place for their names are named at their ends, if there is room.
    var longest = Math.max.apply(null, o.series.map(function (one) { return one.name.length; }));
    var ends = !bars && !o.compact && o.series.length > 1 && !o.series[0].labelYear && longest <= 14 && W >= 480 ? [] : null;
    if (ends) m.r = 20 + longest * 8;
    var slot = (W - m.l - m.r) / (bars ? count : span);
    var x = function (year) { return m.l + (year - years[0]) * slot + (bars ? slot / 2 : 0); };
    var y = function (v) { return H - m.b - (v - low) / (o.max - low) * (H - m.t - m.b); };
    var grid = o.dark ? 'rgba(248,243,236,.2)' : colour('--rule');
    var surface = o.dark ? colour('--burgundy') : getComputedStyle(box.closest('section')).backgroundColor;
    if (surface === 'rgba(0, 0, 0, 0)') surface = colour('--ivory');
    var s = svg(box, 'svg', { viewBox: '0 0 ' + W + ' ' + H, tabindex: 0, role: 'img',
      'aria-label': o.title + '. Use the left and right arrow keys to read each ' + (o.periods ? 'quarter' : 'year') + '. The same figures are in the table below.' });

    for (var v = low; v <= o.max; v += o.step) {
      svg(s, 'line', { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: v ? grid : (o.dark ? 'rgba(248,243,236,.5)' : colour('--rule-strong')) });
      svg(s, 'text', { x: m.l - 7, y: y(v) + 4, 'text-anchor': 'end' }, format(v, axis));
    }
    // Year labels: every year if they fit, otherwise every second or fourth.
    var every = o.compact ? span : [1, 2, 4].map(function (n) { return n * (o.periods ? 4 : 1); })
      .find(function (n) { return slot * n >= 38; }) || (o.periods ? 16 : 4);
    for (var year = years[0]; year <= last; year += every) {
      svg(s, 'text', { x: x(year), y: H - 6, 'text-anchor': o.compact ? (year === last ? 'end' : 'start') : 'middle' }, o.periods ? o.periods[year].slice(0, 4) : year);
    }

    // Years without any figure are marked, each bar on its own and each gap in a line once.
    var empty = years.map(function (_, i) { return o.series.every(function (series) { return series.values[i] === null; }); });
    if (!o.compact) for (var from = 0; from < count; from++) {
      if (!empty[from]) continue;
      var to = from;
      while (!bars && empty[to + 1]) to++;
      var middle = (x(years[from]) + x(years[to])) / 2 + (bars ? 4 : to === span ? -4 : 4);
      svg(s, 'text', { transform: 'translate(' + middle + ' ' + (H - m.b - 8) + ') rotate(-90)' }, 'Data unavailable');
      from = to;
    }

    // Years in which a control measure was taken.
    if (!bars) (o.shocks || []).forEach(function (year) {
      svg(s, 'line', { x1: x(year), x2: x(year), y1: m.t - 8, y2: H - m.b, stroke: colour('--burgundy'), 'stroke-width': 1.25, 'stroke-dasharray': '4 4', opacity: .6 });
    });

    (o.marks || []).forEach(function (mark, i) {
      var left = x(mark.at) > W / 2 && i === 0;  // two names side by side point away from each other
      svg(s, 'line', { x1: x(mark.at), x2: x(mark.at), y1: m.t - 8, y2: H - m.b, stroke: colour('--burgundy'), 'stroke-width': 1.25, 'stroke-dasharray': '4 4', opacity: .6 });
      svg(s, 'text', { x: x(mark.at) + (left ? -5 : 5), y: m.t - 10, 'text-anchor': left ? 'end' : 'start' }, mark.name);
    });

    var marks = [];
    function bar(yr, bottom, value, fill, round) {
      var width = Math.min(24, slot - 4), left = x(yr) - width / 2, top = y(bottom + value), base = y(bottom);
      var r = round ? Math.min(4, base - top) : 0;
      return svg(s, 'path', { fill: fill,
        d: 'M' + left + ' ' + base + 'V' + (top + r) + 'q0 ' + -r + ' ' + r + ' ' + -r + 'h' + (width - 2 * r) + 'q' + r + ' 0 ' + r + ' ' + r + 'V' + base + 'z' });
    }
    function total(i) { return o.series.reduce(function (sum, series) { return sum + (series.values[i] || 0); }, 0); }
    if (bars) {
      var known = years.map(function (_, i) { return i; }).filter(function (i) { return !empty[i]; });
      var labelled = [o.complete ? o.complete - years[0] : known[0], known[known.length - 1]];
      years.forEach(function (yr, i) {
        if (empty[i]) return;
        var group = svg(s, 'g', {}), bottom = 0, parts = o.series.filter(function (series) { return series.values[i]; });
        parts.forEach(function (series, n) {
          group.appendChild(bar(yr, bottom, series.values[i], series.colour, n === parts.length - 1));
          bottom += series.values[i];
          // A thin line in the background colour separates the parts of a stack.
          if (n < parts.length - 1) svg(group, 'line', { x1: x(yr) - 13, x2: x(yr) + 13, y1: y(bottom), y2: y(bottom), stroke: surface, 'stroke-width': 1.5 });
        });
        marks[i] = group;
        if (labelled.indexOf(i) >= 0) svg(s, 'text', { x: x(yr), y: y(bottom) - 7, 'text-anchor': 'middle', 'class': 'label' }, format(total(i), 1));
      });
    } else {
      o.series.forEach(function (series) {
        var path = '', open = false, end = -1;
        series.values.slice(0, count).forEach(function (value, i) {
          if (value === null) { open = false; return; }
          if (years[i] === (o.breaks || {})[series.name]) open = false;
          path += (open ? 'L' : 'M') + x(years[i]).toFixed(1) + ' ' + y(value).toFixed(1);
          // A figure with no neighbour would otherwise be invisible.
          if (!open && (i === span || series.values[i + 1] === null)) svg(s, 'circle', { cx: x(years[i]), cy: y(value), r: 3, fill: series.colour });
          open = true;
          end = i;
        });
        svg(s, 'path', { d: path, fill: 'none', stroke: series.colour, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' });
        svg(s, 'circle', { cx: x(years[end]), cy: y(series.values[end]), r: 4.5, fill: series.colour, stroke: surface, 'stroke-width': 2 });
        // A series that stops early is named in the legend only: its label would cover the others.
        if (ends && end === count - 1) ends.push({ name: series.name, x: x(years[end]) + 11, y: y(series.values[end]) + 4 });
        if (series.labelYear && !o.compact) {
          var at = series.labelYear - years[0];
          svg(s, 'text', { x: x(series.labelYear), y: y(series.values[at]) + series.labelShift, 'text-anchor': series.labelAnchor || 'end', 'class': 'label', stroke: surface }, series.name);
        }
      });
    }

    // Names that would overlap are moved apart, from the top down and then back from the bottom.
    if (ends && ends.length) {
      ends.sort(function (a, b) { return a.y - b.y; });
      ends.forEach(function (one, i) { if (i) one.y = Math.max(one.y, ends[i - 1].y + 16); });
      ends[ends.length - 1].y = Math.min(ends[ends.length - 1].y, H - m.b + 2);
      for (var k = ends.length - 2; k >= 0; k--) ends[k].y = Math.min(ends[k].y, ends[k + 1].y - 16);
      ends.forEach(function (one) { svg(s, 'text', { x: one.x, y: one.y, 'class': 'label', stroke: surface }, one.name); });
    }

    var hair = svg(s, 'line', { y1: m.t - 4, y2: H - m.b, stroke: o.dark ? colour('--gold-lt') : colour('--burgundy'), visibility: 'hidden' });
    var tip = element(box, 'div', 'tooltip');
    tip.hidden = true;
    var current = -1;
    function show(i) {
      current = Math.max(0, Math.min(count - 1, i));
      tip.replaceChildren();
      element(tip, 'b', '', named(years[current]));
      o.series.forEach(function (series) {
        var row = element(tip, 'span');
        if (o.series.length > 1) element(row, 'i').style.background = series.tipColour || series.colour;
        var value = series.values[current];
        element(row, 'strong', '', value === null ? 'Data unavailable' : reading(value, o));
        if (!o.compact) row.appendChild(document.createTextNode(series.name));
      });
      if (o.kind === 'stack' && years[current] >= o.complete) {
        var sum = element(tip, 'span');
        element(sum, 'strong', '', reading(total(current), o));
        sum.appendChild(document.createTextNode('Total'));
      }
      tip.hidden = false;
      var px = x(years[current]);
      if (!bars) { hair.setAttribute('x1', px); hair.setAttribute('x2', px); hair.setAttribute('visibility', 'visible'); }
      marks.forEach(function (mark, j) { mark.setAttribute('opacity', j === current ? 1 : .55); });
      var left = px + 12 + tip.offsetWidth > box.clientWidth ? px - 12 - tip.offsetWidth : px + 12;
      tip.style.left = Math.max(-8, left) + 'px';
      tip.style.top = (o.compact ? -tip.offsetHeight + 12 : m.t) + 'px';
    }
    function hide() {
      current = -1; tip.hidden = true; hair.setAttribute('visibility', 'hidden');
      marks.forEach(function (mark) { mark.setAttribute('opacity', 1); });
    }
    s.addEventListener('pointermove', function (e) {
      var px = e.clientX - s.getBoundingClientRect().left;
      show(Math.round((px - m.l - (bars ? slot / 2 : 0)) / slot));
    });
    s.addEventListener('pointerleave', hide);
    s.addEventListener('blur', hide);
    s.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') return hide();
      var step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      show(current < 0 ? (step > 0 ? 0 : count - 1) : current + step);
    });
  }

  var SERIES = [1, 2, 3, 4, 5].map(function (n) { return colour('--series-' + n); });
  // Where each line's name is written, and the colours of the chart on burgundy.
  var labels = {
    index: [{ colour: colour('--gold-lt'), tipColour: SERIES[1], labelYear: 2021, labelShift: -14 },
      { colour: colour('--ivory'), tipColour: SERIES[0], labelYear: 2022, labelShift: 24, labelAnchor: 'start' }],
    trade: [{ labelYear: 2020, labelShift: -14 }, { labelYear: 2020, labelShift: -14 }],
    memory: [{ labelYear: 2017, labelShift: -10 }, { labelYear: 2020, labelShift: 24, labelAnchor: 'start' }],
    capacity: [{ labelYear: 2023, labelShift: -14 }, { labelYear: 2022, labelShift: 24, labelAnchor: 'start' }]
  };
  function lastYear(series) {
    return Math.max.apply(null, series.map(function (one) {
      return data.years[one.values.reduce(function (found, value, i) { return value === null ? found : i; }, 0)];
    }));
  }
  function options(name) {
    var chart = data.charts[name];
    return Object.assign({ dark: name === 'index', last: name === 'index' ? lastYear(chart.series) : data.years[data.years.length - 1],
      complete: chart.kind === 'stack' ? data.years[data.years.findIndex(function (_, i) {
        return chart.series.every(function (one) { return one.values[i] !== null; }); })] : 0 }, chart, {
      series: chart.series.map(function (one, i) {
        // A chart that starts later than the page has its values cut to match.
        if (chart.first) one = Object.assign({}, one, { values: one.values.slice(chart.first - data.years[0]) });
        return Object.assign({ colour: SERIES[i] }, one, (labels[name] || [])[i], (chart.labels || [])[i]);
      }) });
  }
  function drawAll() {
    document.querySelectorAll('.chart[data-chart]').forEach(function (box) { draw(box, options(box.dataset.chart)); });
    document.querySelectorAll('[data-multiples]').forEach(drawMultiples);
    document.querySelectorAll('[data-small]').forEach(drawSmall);
  }

  // A small chart with its own scale. One in a hidden block is drawn when the block is shown.
  function drawSmall(box) {
    var chart = data.charts[box.dataset.small], one = chart.series[0];
    if (one.values.every(function (v) { return v === null; })) { box.textContent = 'Data unavailable'; return; }
    draw(box, Object.assign({}, chart, { compact: true, last: data.years[data.years.length - 1],
      series: [Object.assign({ colour: SERIES[0] }, one)] }));
  }

  // One small chart for each country or company, all on the same scale.
  function drawMultiples(box) {
    var chart = data.charts[box.dataset.multiples], last = lastYear(chart.series);
    box.replaceChildren();
    chart.series.forEach(function (one) {
      var known = data.years.filter(function (_, i) { return one.values[i] !== null; });
      var at = function (year) { return reading(one.values[year - data.years[0]], chart); };
      var cell = element(box, 'div');
      element(cell, 'p', 'multiples__name', one.name);
      element(cell, 'p', 'multiples__change', known[0] + ': ' + at(known[0]));
      element(cell, 'p', 'multiples__change', known[known.length - 1] + ': ' + at(known[known.length - 1]));
      draw(element(cell, 'div', 'multiples__plot'), Object.assign({}, chart, { title: one.name + ', ' + chart.title.toLowerCase(),
        compact: true, last: last, step: chart.max / 2, series: [Object.assign({ colour: SERIES[0] }, one)] }));
    });
  }
  function press(buttons, active) {
    buttons.forEach(function (b) { b.setAttribute('aria-pressed', String(b === active)); });
  }
  // The first panel can show the origin of machines, of all chips or of memory chips.
  var products = document.querySelectorAll('[data-product]');
  var heading = document.querySelector('[data-title-for]'), unit = document.querySelector('[data-unit-for]');
  if (products.length) {
    products[0].dataset.title = heading.textContent;
    products[0].dataset.unit = unit.textContent;
  }
  products.forEach(function (b) {
    b.addEventListener('click', function () {
      var box = document.querySelector('[data-switch]');
      heading.textContent = b.dataset.title;
      unit.textContent = b.dataset.unit;
      box.dataset.multiples = b.dataset.product;
      press(products, b);
      document.querySelectorAll('[data-reading]').forEach(function (note) { note.hidden = note.dataset.reading !== b.dataset.product; });
      drawMultiples(box);
    });
  });

  // Lists with menus above them: a row is shown if it fits every menu.
  document.querySelectorAll('[data-explorer]').forEach(function (box) {
    var menus = box.querySelectorAll('select[data-key]'), rows = box.querySelectorAll('[data-row]');
    var note = box.querySelector('[data-count]'), names = note.dataset.count.split('|');
    function update() {
      var shown = 0, sum = 0, year = box.querySelector('select[data-key="year"]');
      // A payment made over several years has a sum for each of them.
      function amount(row) {
        var years = JSON.parse(row.dataset.amounts || '{}');
        return Object.keys(years).reduce(function (all, y) { return !year || !year.value || year.value === y ? all + years[y] : all; }, 0);
      }
      function matches(row, menu) {
        var value = row.dataset[menu.dataset.key];
        return !menu.value || (menu === year ? value.split(' ').indexOf(menu.value) >= 0 : value === menu.value);
      }
      rows.forEach(function (row) {
        row.hidden = Array.prototype.some.call(menus, function (menu) { return !matches(row, menu); });
        if (!row.hidden) { shown += 1; sum += amount(row); }
      });
      note.textContent = shown + ' ' + names[shown === 1 ? 0 : 1] + (note.dataset.sum ? ', ' + note.dataset.sum.replace('{}', format(sum, 2)) : '');
    }
    menus.forEach(function (menu) { menu.addEventListener('change', update); });
    box.addEventListener('showall', function () { menus.forEach(function (menu) { menu.value = ''; }); update(); });
    update();
  });
  document.querySelectorAll('[data-company-choice]').forEach(function (menu) {
    function choose() {
      menu.closest('[data-dossier]').querySelectorAll('.dossier').forEach(function (one) {
        one.hidden = one.dataset.company !== menu.value;
        if (!one.hidden) one.querySelectorAll('[data-small]').forEach(drawSmall);
      });
    }
    menu.addEventListener('change', choose);
    choose();
  });

  // Milestones: filter by year, and open the one chosen in the year grid.
  var filters = document.querySelectorAll('[data-filter]');
  function filter(period) {
    filters.forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.filter === period)); });
    document.querySelectorAll('.timeline__item').forEach(function (item) {
      item.hidden = period !== 'all' && item.dataset.period !== period;
    });
  }
  filters.forEach(function (b) { b.addEventListener('click', function () { filter(b.dataset.filter); }); });
  function openTarget() {
    var item = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!item || !item.classList.contains('timeline__item')) return;
    if (item.hidden) {
      var list = item.closest('[data-explorer]');
      if (list) list.dispatchEvent(new Event('showall')); else filter('all');
    }
    item.querySelector('details').open = true;
    item.scrollIntoView({ block: 'center' });
    item.querySelector('summary').focus({ preventScroll: true });
  }
  window.addEventListener('hashchange', openTarget);
  document.querySelectorAll('[data-event]').forEach(function (a) {
    a.addEventListener('click', function () { if (a.hash === location.hash) openTarget(); });
  });

  var width = 0;
  new ResizeObserver(function () {
    if (width === window.innerWidth) return;
    width = window.innerWidth;
    drawAll();
  }).observe(document.body);
  document.fonts.ready.then(drawAll);
  openTarget();
})();
