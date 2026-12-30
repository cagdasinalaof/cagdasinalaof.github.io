/* Edition gallery: turns the server-rendered list into a coverflow.
   No dependencies, no requests, no storage, no globals. If anything is missing the list stays as it is. */
(function () {
  'use strict';

  var DRAG_START = 8; // px before a press counts as a drag
  var DRAG_STEP = 48; // px that change the edition; a quick flick needs less
  var STAGE_KEYS = { ArrowLeft: -1, ArrowRight: 1, Home: 'first', End: 'last' };

  function element(tag, className, attributes) {
    var node = document.createElement(tag);
    node.className = className;
    Object.keys(attributes || {}).forEach(function (name) { node.setAttribute(name, attributes[name]); });
    return node;
  }

  function stepButton(label, path) {
    var button = element('button', 'eg-step', { type: 'button', 'aria-label': label, title: label });
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    var line = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    line.setAttribute('d', path);
    svg.appendChild(line);
    button.appendChild(svg);
    return button;
  }

  function required(value, what) {
    if (!value) throw new Error('edition gallery: missing ' + what);
    return value;
  }

  function enhance(root) {
    var style = getComputedStyle(root);
    required(style.getPropertyValue('--eg-stylesheet').trim(), 'stylesheet');
    required(window.PointerEvent && 'inert' in root && CSS.supports('grid-template-rows', 'subgrid') &&
      CSS.supports('container-type', 'inline-size'), 'browser support');

    var body = required(root.querySelector('.eg-body'), 'body');
    var list = required(root.querySelector('.eg-list'), 'list');
    var items = Array.prototype.map.call(list.children, function (node) {
      return {
        node: node,
        id: required(node.dataset.edition, 'edition'),
        status: required(node.dataset.egStatus, 'status text'),
        cover: required(node.querySelector('.eg-cover'), 'cover'),
        link: required(node.querySelector('.eg-cover-link[href]'), 'cover link'),
        caption: required(node.querySelector('.eg-caption'), 'caption'),
        band: required(node.querySelector('.eg-band'), 'details'),
        pick: element('button', 'eg-pick', { type: 'button', 'aria-label': required(node.dataset.egPick, 'label') })
      };
    });
    required(items.length > 1, 'editions');

    var controls = element('div', 'eg-controls', { role: 'group', 'aria-label': required(root.dataset.egControls, 'label') });
    var previous = stepButton(required(root.dataset.egPrevious, 'label'), 'M15 5l-7 7 7 7');
    var next = stepButton(required(root.dataset.egNext, 'label'), 'M9 5l7 7-7 7');
    var progress = element('div', 'eg-progress', { 'aria-hidden': 'true' });
    var count = element('span', 'eg-count');
    var track = element('span', 'eg-track');
    var live = element('p', 'eg-sr eg-status', { role: 'status' });
    var current = 0;

    function show(index) {
      var total = items.length;
      current = (index + total) % total;
      items.forEach(function (item, position) {
        var distance = (position - current + total) % total;
        var selected = distance === 0;
        item.node.dataset.egPos = selected ? 'current' : distance === 1 ? 'next' : distance === total - 1 ? 'prev' : 'far';
        item.link.inert = !selected;
        item.caption.inert = !selected;
        item.band.inert = !selected;
        item.pick.hidden = selected;
      });
      root.dataset.egCurrent = items[current].id;
      count.textContent = (current + 1) + ' / ' + total;
      track.style.setProperty('--eg-index', current);
      live.textContent = items[current].status;
    }

    // Selecting a cover hides the control that had focus, so hand focus to the cover now in front.
    function select(index) {
      var hadFocus = items.some(function (item) { return item.cover.contains(document.activeElement); });
      show(index);
      if (hadFocus) items[current].link.focus({ preventScroll: true });
    }

    progress.append(track, count);
    track.style.setProperty('--eg-total', items.length);
    show(0);
    items.forEach(function (item, index) {
      item.cover.append(item.pick);
      item.pick.addEventListener('click', function () { select(index); });
    });
    controls.append(previous, progress, next, live);
    body.prepend(controls);
    previous.addEventListener('click', function () { select(current - 1); });
    next.addEventListener('click', function () { select(current + 1); });

    root.addEventListener('keydown', function (event) {
      var move = STAGE_KEYS[event.key];
      if (move === undefined || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      if (!event.target.closest('.eg-controls, .eg-visual')) return;
      event.preventDefault();
      select(move === 'first' ? 0 : move === 'last' ? items.length - 1 : current + move);
    });

    var drag = null;
    var dragged = false; // true from the start of a drag until just after its click would fire

    function endDrag(event, cancelled) {
      if (!drag || event.pointerId !== drag.id) return;
      var distance = event.clientX - drag.x;
      var speed = Math.abs(distance) / Math.max(1, event.timeStamp - drag.time);
      var enough = Math.abs(distance) >= DRAG_STEP || (Math.abs(distance) >= DRAG_STEP / 2 && speed > 0.5);
      var active = drag.active;
      drag = null;
      root.removeAttribute('data-eg-dragging');
      list.style.removeProperty('--eg-drag');
      if (!active) return;
      setTimeout(function () { dragged = false; }, 50);
      if (enough && !cancelled) select(current + (distance < 0 ? 1 : -1));
    }

    list.addEventListener('pointerdown', function (event) {
      dragged = false;
      if (drag || !event.isPrimary || event.button !== 0 || !event.target.closest('.eg-visual')) return;
      drag = { id: event.pointerId, x: event.clientX, y: event.clientY, time: event.timeStamp, active: false };
    });

    // On window, so a drag that leaves the stage still ends properly.
    window.addEventListener('pointermove', function (event) {
      if (!drag || event.pointerId !== drag.id) return;
      var x = event.clientX - drag.x;
      if (!drag.active) {
        var y = Math.abs(event.clientY - drag.y);
        if (y > DRAG_START && y > Math.abs(x)) { drag = null; return; }
        if (Math.abs(x) < DRAG_START) return;
        drag.active = dragged = true;
        root.setAttribute('data-eg-dragging', '');
      }
      if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
        list.style.setProperty('--eg-drag', Math.max(-60, Math.min(60, x * 0.4)) + 'px');
      }
    });
    window.addEventListener('pointerup', function (event) { endDrag(event, false); });
    window.addEventListener('pointercancel', function (event) { endDrag(event, true); });
    list.addEventListener('dragstart', function (event) {
      if (event.target.closest('.eg-visual')) event.preventDefault();
    });

    // A drag must never open a shop, and neither must the second half of a double click on a side cover.
    list.addEventListener('click', function (event) {
      if (dragged || (event.detail > 1 && event.target.closest('.eg-cover-link'))) {
        event.preventDefault();
        event.stopPropagation();
      }
    }, true);

    root.dataset.egState = 'ready';
  }

  function start() {
    document.querySelectorAll('.edition-gallery:not([data-eg-state])').forEach(function (root) {
      try {
        enhance(root);
      } catch (error) {
        root.querySelectorAll('.eg-controls, .eg-pick').forEach(function (node) { node.remove(); });
        root.querySelectorAll('[inert]').forEach(function (node) { node.inert = false; });
        root.dataset.egState = 'list';
        console.warn(error.message);
      }
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
