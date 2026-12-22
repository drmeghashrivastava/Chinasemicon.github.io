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

  // One chart. Options: series [{name, values, colour}], max, step, unit (text after a value),
  // bars, compact (small multiple), dark (on burgundy), labels.
  function draw(box, o) {
    box.replaceChildren();
    var W = box.clientWidth, H = box.clientHeight;
    if (!W || !H) return;
    var years = data.years, last = o.compact ? years[years.length - 1] : data.last;
    var span = last - years[0];
    var m = o.compact ? { t: 10, r: 8, b: 20, l: 26 } : { t: 22, r: 12, b: 26, l: o.max >= 1000 ? 44 : 34 };
    var slot = (W - m.l - m.r) / (o.bars ? span + 1 : span);
    var x = function (year) { return m.l + (year - years[0]) * slot + (o.bars ? slot / 2 : 0); };
    var y = function (v) { return H - m.b - v / o.max * (H - m.t - m.b); };
    var grid = o.dark ? 'rgba(248,243,236,.2)' : colour('--rule');
    var surface = o.dark ? colour('--burgundy') : colour('--ivory');
    var s = svg(box, 'svg', { viewBox: '0 0 ' + W + ' ' + H, tabindex: 0, role: 'img',
      'aria-label': o.title + '. Use the left and right arrow keys to read each year. The same figures are in the table below.' });

    for (var v = 0; v <= o.max; v += o.step) {
      svg(s, 'line', { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: v ? grid : (o.dark ? 'rgba(248,243,236,.5)' : colour('--rule-strong')) });
      svg(s, 'text', { x: m.l - 7, y: y(v) + 4, 'text-anchor': 'end' }, format(v, 0));
    }
    // Year labels: every year if they fit, otherwise every second or fourth.
    var every = o.compact ? span : [1, 2, 4].find(function (n) { return slot * n >= 38; }) || 4;
    for (var year = years[0]; year <= last; year += every) {
      svg(s, 'text', { x: x(year), y: H - 6, 'text-anchor': o.compact ? (year === last ? 'end' : 'start') : 'middle' }, year);
    }
    // The start of phases II and III.
    if (!o.compact) data.phases.forEach(function (p, i) {
      var px = o.bars ? x(p.start) - slot / 2 : x(p.start);
      if (i) svg(s, 'line', { x1: px, x2: px, y1: 14, y2: H - m.b, stroke: o.dark ? 'rgba(248,243,236,.38)' : colour('--rule-strong') });
      svg(s, 'text', { x: px + (i ? 6 : 2), y: 11 }, 'Phase ' + p.numeral);
    });

    var marks = [];
    if (o.bars) {
      var width = Math.min(24, slot - 4), values = o.series[0].values;
      years.forEach(function (yr, i) {
        var top = y(values[i]), left = x(yr) - width / 2, base = y(0), r = Math.min(4, base - top);
        marks[i] = svg(s, 'path', { fill: o.series[0].colour,
          d: 'M' + left + ' ' + base + 'V' + (top + r) + 'q0 ' + -r + ' ' + r + ' ' + -r + 'h' + (width - 2 * r) + 'q' + r + ' 0 ' + r + ' ' + r + 'V' + base + 'z' });
        if (i === 0 || i === years.length - 1) svg(s, 'text', { x: x(yr), y: top - 7, 'text-anchor': 'middle', 'class': 'label' }, format(values[i], 1));
      });
    } else {
      o.series.forEach(function (series) {
        var path = '', open = false;
        series.values.forEach(function (value, i) {
          if (value === null) { open = false; return; }
          path += (open ? 'L' : 'M') + x(years[i]).toFixed(1) + ' ' + y(value).toFixed(1);
          open = true;
        });
        svg(s, 'path', { d: path, fill: 'none', stroke: series.colour, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' });
        var end = series.values.length - 1, ex = x(years[end]), ey = y(series.values[end]);
        svg(s, 'circle', { cx: ex, cy: ey, r: 4.5, fill: series.colour, stroke: surface, 'stroke-width': 2 });
        if (!o.compact) {
          var at = series.labelYear - years[0];
          svg(s, 'text', { x: x(series.labelYear), y: y(series.values[at]) + series.labelShift, 'text-anchor': series.labelAnchor || 'end', 'class': 'label', stroke: surface }, series.name);
        }
      });
    }
    if (last > years[years.length - 1]) {
      var gap = o.bars ? x(last) : x(last) + 3;
      svg(s, 'text', { transform: 'translate(' + gap + ' ' + (H - m.b - 8) + ') rotate(-90)' }, 'Data unavailable');
    }

    var hair = svg(s, 'line', { y1: m.t - 4, y2: H - m.b, stroke: o.dark ? colour('--gold-lt') : colour('--burgundy'), visibility: 'hidden' });
    var tip = element(box, 'div', 'tooltip');
    tip.hidden = true;
    var current = -1;
    function show(i) {
      current = Math.max(0, Math.min(years.length - 1, i));
      tip.replaceChildren();
      element(tip, 'b', '', years[current]);
      o.series.forEach(function (series) {
        var row = element(tip, 'span');
        if (o.series.length > 1) element(row, 'i').style.background = series.tipColour || series.colour;
        var value = series.values[current];
        element(row, 'strong', '', value === null ? 'Data unavailable' : format(value, 1) + (o.unit || ''));
        if (!o.compact) row.appendChild(document.createTextNode(series.name));
      });
      tip.hidden = false;
      var px = x(years[current]);
      if (!o.bars) { hair.setAttribute('x1', px); hair.setAttribute('x2', px); hair.setAttribute('visibility', 'visible'); }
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
      show(Math.round((px - m.l - (o.bars ? slot / 2 : 0)) / slot));
    });
    s.addEventListener('pointerleave', hide);
    s.addEventListener('blur', hide);
    s.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') return hide();
      var step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      show(current < 0 ? (step > 0 ? 0 : years.length - 1) : current + step);
    });
  }

  var ONE = colour('--series-1'), TWO = colour('--series-2');
  var charts = {
    index: { title: 'Index of chip output and of chipmaking machine imports', dark: true, max: 800, step: 200, series: [
      { name: 'Machine imports', values: data.equipment_index, colour: colour('--gold-lt'), tipColour: TWO, labelYear: 2021, labelShift: -14 },
      { name: 'Chip output', values: data.output_index, colour: colour('--ivory'), tipColour: ONE, labelYear: 2022, labelShift: 24, labelAnchor: 'start' }] },
    trade: { title: 'China’s imports and exports of integrated circuits', max: 500, step: 100, series: [
      { name: 'Imports', values: data.imports, colour: ONE, labelYear: 2020, labelShift: -14 },
      { name: 'Exports', values: data.exports, colour: TWO, labelYear: 2020, labelShift: -14 }] },
    output: { title: 'Integrated circuits produced in China', bars: true, max: 500, step: 100, unit: ' billion', series: [
      { name: 'produced', values: data.output, colour: ONE }] }
  };
  function drawAll() {
    document.querySelectorAll('.chart[data-chart]').forEach(function (box) { draw(box, charts[box.dataset.chart]); });
    drawShares();
  }

  // Shares by partner: one small chart each, all on the same scale.
  var product = 'equipment';
  var heading = {
    equipment: [document.querySelector('[data-title-for]').textContent, document.querySelector('[data-unit-for]').textContent],
    chips: ['Taiwan and South Korea remain the main recorded origins of imported chips',
      'Share of China’s imports of integrated circuits (HS 8542), per cent of value, 2014–' + data.years[data.years.length - 1]]
  };
  function drawShares() {
    var box = document.querySelector('[data-chart="shares"]');
    box.replaceChildren();
    document.querySelector('[data-title-for]').textContent = heading[product][0];
    document.querySelector('[data-unit-for]').textContent = heading[product][1];
    data.shares[product].forEach(function (partner) {
      var cell = element(box, 'div');
      element(cell, 'p', 'multiples__name', partner.name);
      element(cell, 'p', 'multiples__change', format(partner.values[0], 1) + '% to ' + format(partner.values[partner.values.length - 1], 1) + '%');
      draw(element(cell, 'div', 'multiples__plot'), { title: partner.name + ', share of imports in per cent', compact: true,
        max: 40, step: 20, unit: '%', series: [{ name: partner.name, values: partner.values, colour: ONE }] });
    });
  }
  function press(buttons, active) {
    buttons.forEach(function (b) { b.setAttribute('aria-pressed', String(b === active)); });
  }
  var products = document.querySelectorAll('[data-product]');
  products.forEach(function (b) {
    b.addEventListener('click', function () { product = b.dataset.product; press(products, b); drawShares(); });
  });

  // Milestones: filter by phase, and open the one chosen in the year grid.
  var filters = document.querySelectorAll('[data-filter]');
  function filter(phase) {
    filters.forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.filter === phase)); });
    document.querySelectorAll('.timeline__item').forEach(function (item) {
      item.hidden = phase !== 'all' && item.dataset.phase !== phase;
    });
  }
  filters.forEach(function (b) { b.addEventListener('click', function () { filter(b.dataset.filter); }); });
  function openTarget() {
    var item = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!item || !item.classList.contains('timeline__item')) return;
    if (item.hidden) filter('all');
    item.querySelector('details').open = true;
    item.scrollIntoView({ block: 'center' });
    item.querySelector('summary').focus({ preventScroll: true });
  }
  window.addEventListener('hashchange', openTarget);
  document.querySelectorAll('[data-event]').forEach(function (a) {
    a.addEventListener('click', function () { if (a.hash === location.hash) openTarget(); });
  });

  // Header, mobile menu and the current section.
  var header = document.querySelector('[data-header]');
  var toggle = document.querySelector('[data-nav-toggle]');
  var nav = document.querySelector('[data-nav]');
  function setOpen(open) {
    root.classList.toggle('is-nav-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.firstElementChild.textContent = open ? 'Close' : 'Menu';
  }
  toggle.addEventListener('click', function () { setOpen(!root.classList.contains('is-nav-open')); });
  nav.addEventListener('click', function (e) { if (e.target.closest('a')) setOpen(false); });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && root.classList.contains('is-nav-open')) { setOpen(false); toggle.focus(); }
  });
  var links = Array.from(nav.querySelectorAll('ul a'));
  function onScroll() {
    header.classList.toggle('is-scrolled', window.scrollY > 8);
    var active = null;
    links.forEach(function (a) { if (document.querySelector(a.hash).getBoundingClientRect().top < window.innerHeight * .4) active = a; });
    links.forEach(function (a) { if (a === active) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  var width = 0;
  new ResizeObserver(function () {
    if (width === window.innerWidth) return;
    width = window.innerWidth;
    drawAll();
  }).observe(document.body);
  document.fonts.ready.then(drawAll);
  openTarget();
})();
