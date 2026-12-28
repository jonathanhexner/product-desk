/* product-desk home screen (spec-004): a visual overview in the document pane whenever no document is open.
   Project tiles, a status board built from the navigator's status columns, counts for lists without
   statuses, recent sessions to resume and the project's action buttons. Uses only existing APIs. */
(function(){
  var pane = document.getElementById('doc'), sel = document.getElementById('proj');
  if (!pane || !sel) return;
  var shownFor = '', loading = 0, timer = null;
  // Lanes in plan order; a status goes to the lane whose keyword appears first in it ("In Progress - P0 done").
  var LANES = [
    {id: 'plan', title: 'Planned', words: ['draft', 'proposed', 'planned', 'todo', 'to do', 'idea', 'awaiting', 'not started', 'backlog']},
    {id: 'doing', title: 'In progress', words: ['in progress', 'progress', 'partial', 'building', 'wip', 'started', 'active', 'ongoing']},
    {id: 'review', title: 'In review', words: ['review', 'testing', 'verify']},
    {id: 'stalled', title: 'Stalled (no change in 30+ days)', words: []},     // spec-012: open, but nothing moved
    {id: 'done', title: 'Done', words: ['implemented', 'shipped', 'done', 'complete', 'merged', 'live', 'released', 'accepted']},
    {id: 'parked', title: 'Parked', words: ['parked', 'superseded', 'dropped', 'waived', 'cancel', 'rejected', 'on hold', 'deferred']}
  ];
  var FOLDED = {done: 4, parked: 3, stalled: 4};                     // long lanes show their newest few, the rest on click
  // spec-012: the desk's own reading of specs (git dates), per project, so an old "In progress" lands in Stalled
  // and a spec listed in the roadmap and in specs/ counts once.
  var specs = {};
  function folderOf(path){ var m = /^((?:specs|prds)\/[^/]+)\//.exec(path || ''); return m ? m[1] : ''; }
  function specOf(pid, item){ var f = folderOf(item.path); return f && specs[pid] ? specs[pid][f] : null; }
  function laneOf(pid, item){
    var l = lane(item.status), sp = specOf(pid, item);
    return sp && sp.stalled && (l === 'plan' || l === 'doing' || l === 'review') ? 'stalled' : l;
  }
  async function loadSpecs(pid){
    try {
      var body = await json('/api/specs?project=' + encodeURIComponent(pid)), map = {};
      (body.items || []).forEach(function(i){ map[i.folder] = i; });
      specs[pid] = map;
    } catch (e){ specs[pid] = {}; }
  }
  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  function lane(status){
    var s = String(status || '').toLowerCase().replace(/[*_`]/g, ''), best = null, at = Infinity;
    LANES.forEach(function(l){
      l.words.forEach(function(w){ var i = s.indexOf(w); if (i >= 0 && i < at){ at = i; best = l.id; } });
    });
    return best || 'other';
  }
  async function json(url, opts){
    var r = await fetch(url, opts);
    var body = await r.json().catch(function(){ return {}; });
    if (!r.ok) throw new Error(body.detail || ('request failed: ' + r.status));
    return body;
  }
  // A section is a board when most of its items carry a status; otherwise it is a list with a count.
  function split(nav){
    var boards = [], lists = [];
    nav.sections.forEach(function(s){
      if (s.error || !s.items.length) return;
      var withStatus = s.items.filter(function(i){ return i.status; }).length;
      (withStatus * 2 >= s.items.length ? boards : lists).push(s);
    });
    return {boards: boards, lists: lists};
  }
  function tally(boards, pid){
    var t = {plan: 0, doing: 0, review: 0, stalled: 0, done: 0, parked: 0, other: 0, total: 0}, seen = {};
    boards.forEach(function(b){ b.items.forEach(function(i){
      if (!i.status) return;
      var f = folderOf(i.path);
      if (f){ if (seen[f]) return; seen[f] = 1; }          // the same spec in two lists counts once
      t[laneOf(pid, i)]++; t.total++;
    }); });
    return t;
  }
  function meter(t){
    var m = el('div', '', 'hm-meter'); m.setAttribute('role', 'img');
    m.setAttribute('aria-label', t.done + ' done, ' + t.review + ' in review, ' + t.doing + ' in progress, ' + t.stalled + ' stalled, ' + t.plan + ' planned');
    ['done', 'review', 'doing', 'plan', 'stalled', 'parked', 'other'].forEach(function(k){
      if (!t[k]) return;
      var i = el('i', '', 'ln-' + k); i.style.flexGrow = t[k]; m.appendChild(i);
    });
    return m;
  }

  function projectTiles(projects, navs, pid){
    var row = el('div', '', 'hm-projects'); row.setAttribute('role', 'list');
    projects.forEach(function(p, n){
      var t = el('button', '', 'hm-proj' + (p.id === pid ? ' on' : '')); t.type = 'button'; t.setAttribute('role', 'listitem');
      t.setAttribute('aria-current', p.id === pid ? 'true' : 'false');
      t.appendChild(el('b', p.name));
      var nav = navs[n], tl = nav ? tally(split(nav).boards, p.id) : null;
      t.appendChild(el('span', tl && tl.total ? tl.done + ' of ' + tl.total + ' done' + (tl.stalled ? ' · ' + tl.stalled + ' stalled' : '') : 'no status lists', 'hm-sub'));
      if (tl && tl.total) t.appendChild(meter(tl));
      if (p.pending) t.appendChild(el('span', p.pending + ' waiting for you', 'hm-wait'));
      if (p.id !== pid) t.addEventListener('click', function(){ sel.value = p.id; sel.dispatchEvent(new Event('change')); });
      row.appendChild(t);
    });
    return row;
  }

  function card(item, open, pid){
    var c = el('button', '', 'hm-card'); c.type = 'button';
    c.title = item.status + (item.path ? '\n' + item.path : '');
    c.appendChild(el('span', item.label, 'hm-title'));
    var st = String(item.status).replace(/[*_`]/g, '');
    c.appendChild(el('span', st.length > 70 ? st.slice(0, 68) + '…' : st, 'hm-st'));
    var sp = pid ? specOf(pid, item) : null;
    if (sp && sp.changed) c.appendChild(el('span', 'last change ' + new Date(sp.changed + 'T12:00:00').toLocaleDateString(undefined, {day: 'numeric', month: 'short', year: 'numeric'}), 'hm-st hm-date'));
    if (item.warning){ var w = el('span', /^stale/.test(item.warning) ? '⚠ stale' : /^unchecked/.test(item.warning) ? '○ unchecked' : '⚠ format', 'prdwarn'); w.title = item.warning; c.appendChild(w); }
    if (item.path) c.addEventListener('click', function(){ open(item.path); }); else c.disabled = true;
    return c;
  }
  function board(section, open, pid){
    var box = el('section', '', 'hm-board');
    var head = el('div', '', 'hm-head');
    head.appendChild(el('h3', section.title));
    var items = section.items.filter(function(i){ return i.status; });
    head.appendChild(el('span', items.length + ' items', 'hm-sub'));
    box.appendChild(head);
    var lanes = el('div', '', 'hm-lanes');
    LANES.concat([{id: 'other', title: 'Other'}]).forEach(function(l){
      var mine = items.filter(function(i){ return laneOf(pid, i) === l.id; });
      if (!mine.length && (l.id === 'other' || l.id === 'parked' || l.id === 'stalled')) return;
      var col = el('div', '', 'hm-lane ln-' + l.id);
      var h = el('div', '', 'hm-lanehead'); h.appendChild(el('span', l.title)); h.appendChild(el('b', String(mine.length)));
      col.appendChild(h);
      var keep = FOLDED[l.id], list = keep && mine.length > keep ? mine.slice(-keep) : mine;   // tables list oldest first
      if (!mine.length) col.appendChild(el('p', 'Nothing here', 'hm-empty'));
      list.forEach(function(i){ col.appendChild(card(i, open, pid)); });
      if (list.length < mine.length){
        var more = el('button', 'Show all ' + mine.length, 'hm-more'); more.type = 'button';
        more.addEventListener('click', function(){
          more.remove();
          mine.slice(0, mine.length - list.length).reverse().forEach(function(i){ col.insertBefore(card(i, open, pid), h.nextSibling); });
        });
        col.appendChild(more);
      }
      lanes.appendChild(col);
    });
    box.appendChild(lanes);
    return box;
  }
  function listTile(section, open){
    var t = el('section', '', 'hm-list');
    var head = el('div', '', 'hm-head');
    head.appendChild(el('b', String(section.items.length), 'hm-big'));
    head.appendChild(el('h3', section.title));
    t.appendChild(head);
    var ul = el('ul');
    section.items.slice(0, 3).forEach(function(i){
      var li = el('li'); var b = el('button', i.label); b.type = 'button';
      if (i.path) b.addEventListener('click', function(){ open(i.path); }); else b.disabled = true;
      li.appendChild(b); ul.appendChild(li);
    });
    t.appendChild(ul);
    return t;
  }
  function when(iso){
    var d = new Date(iso); if (isNaN(d)) return '';
    var mins = Math.round((Date.now() - d) / 60000);
    if (mins < 60) return mins <= 1 ? 'just now' : mins + ' min ago';
    if (mins < 60 * 24) return Math.round(mins / 60) + ' h ago';
    if (mins < 60 * 24 * 7) return Math.round(mins / 1440) + ' d ago';
    return d.toLocaleDateString(undefined, {month: 'short', day: 'numeric'});
  }
  function openChat(){
    var b = document.getElementById('chattoggle');
    if (b && b.getAttribute('aria-pressed') === 'false') b.click();
  }
  function sessionsTile(pid, body){
    var t = el('section', '', 'hm-side');
    t.appendChild(el('h3', 'Pick up where you left off'));
    var list = (body.sessions || []).slice(0, 4);
    if (!list.length) t.appendChild(el('p', 'No saved conversations yet. Type in the chat to start one.', 'hm-empty'));
    var ul = el('ul', '', 'hm-sessions');
    list.forEach(function(s){
      var li = el('li'), info = el('span');
      info.appendChild(el('span', s.title, 'hm-title')); info.appendChild(el('span', when(s.updated), 'hm-sub'));
      li.appendChild(info);
      if (s.id === body.current){ li.appendChild(el('span', 'open now', 'hm-now')); }
      else {
        var b = el('button', 'Resume', 'hm-resume'); b.type = 'button'; b.setAttribute('aria-label', 'Resume ' + s.title);
        b.disabled = body.state && body.state !== 'idle';
        b.addEventListener('click', async function(){
          b.disabled = true;
          try { await json('/api/projects/' + encodeURIComponent(pid) + '/sessions/' + encodeURIComponent(s.id) + '/resume', {method: 'POST'}); openChat(); }
          catch (e){ li.appendChild(el('span', e.message, 'err')); b.disabled = false; }
        });
        li.appendChild(b);
      }
      ul.appendChild(li);
    });
    t.appendChild(ul);
    return t;
  }
  function actionsTile(list){
    var t = el('section', '', 'hm-side');
    t.appendChild(el('h3', 'Quick actions'));
    if (!list.length){ t.appendChild(el('p', 'Add buttons with actions: in .desk/desk.yaml.', 'hm-empty')); return t; }
    var row = el('div', '', 'hm-acts');
    list.forEach(function(a){
      // The chat's own action button does the work (input, asks-first); this one only starts it.
      var b = el('button', '', 'hm-act'); b.type = 'button'; b.dataset.action = a.id;
      b.appendChild(el('span', '▶', 'hm-play')); b.appendChild(document.createTextNode(a.label + (a.needs_approval ? ' (asks first)' : '')));
      b.addEventListener('click', function(){
        openChat();
        var real = document.querySelector('#actions button.action[data-id="' + CSS.escape(a.id) + '"]');
        if (real) real.click();
      });
      row.appendChild(b);
    });
    t.appendChild(row);
    return t;
  }

  async function render(pid){
    var mine = ++loading;
    try {
      var projects = await json('/api/projects');
      var navs = await Promise.all(projects.map(function(p){
        return json('/api/nav?project=' + encodeURIComponent(p.id)).catch(function(){ return null; });
      }));
      await Promise.all(projects.map(function(p){ return loadSpecs(p.id); }));
      var extra = await Promise.all([
        json('/api/sessions?project=' + encodeURIComponent(pid)).catch(function(){ return {sessions: []}; }),
        json('/api/actions?project=' + encodeURIComponent(pid)).catch(function(){ return []; }),
        json('/api/status?project=' + encodeURIComponent(pid)).catch(function(){ return {features: []}; })   // spec-005
      ]);
      if (mine !== loading || shownFor !== pid) return;     // a document opened, or another project, meanwhile
      var me = projects.filter(function(p){ return p.id === pid; })[0];
      var nav = navs[projects.indexOf(me)];
      var open = function(path){ if (window.DeskDoc) DeskDoc.open(path); };
      var home = el('div', '', 'hm'); home.id = 'home';
      home.appendChild(projectTiles(projects, navs, pid));
      var top = el('div', '', 'hm-top');
      top.appendChild(el('h2', me ? me.name : 'Home', 'hm-name'));
      if (me && me.pending){
        var w = el('button', me.pending + ' waiting for your approval', 'hm-alert'); w.type = 'button';
        w.addEventListener('click', openChat); top.appendChild(w);
      }
      home.appendChild(top);
      var flight = window.DeskFeature && DeskFeature.section(pid, extra[2].features, extra[2].lifecycle);
      if (flight) home.appendChild(flight);
      if (!nav){ home.appendChild(el('p', 'The navigator for this project failed to load; see the left pane.', 'err')); }
      else {
        var parts = split(nav);
        var tiles = el('div', '', 'hm-tiles');                // counts, sessions and actions in one row of tiles
        parts.lists.forEach(function(s){ tiles.appendChild(listTile(s, open)); });
        tiles.appendChild(sessionsTile(pid, extra[0]));
        tiles.appendChild(actionsTile(extra[1]));
        home.appendChild(tiles);
        var main = el('div', '', 'hm-main');
        if (!parts.boards.length) main.appendChild(el('p', 'No list with a Status column yet. A roadmap table with a Status column, or specs/*/spec.md with a Status line, shows here as a board.', 'hm-empty'));
        parts.boards.forEach(function(s){ main.appendChild(board(s, open, pid)); });
        home.appendChild(main);
      }
      var old = document.getElementById('home');
      if (old){ old.replaceWith(home); } else { pane.textContent = ''; pane.appendChild(home); }
    } catch (e){
      if (mine !== loading) return;
      pane.textContent = ''; pane.appendChild(el('p', e.message, 'err'));
    }
  }
  window.DeskHome = {
    /** Show the home screen for this project in the document pane. */
    show: function(pid){
      shownFor = pid;
      if (!document.getElementById('home')){ pane.textContent = ''; pane.appendChild(el('p', 'Loading the project page…', 'hm-empty')); }
      render(pid);
    },
    /** A document opened: stop updating the home screen. */
    hide: function(){ shownFor = ''; loading++; },
    /** Files changed: refresh the home screen if it is showing (batched). */
    refresh: function(){
      if (!shownFor) return;
      clearTimeout(timer); timer = setTimeout(function(){ if (shownFor) render(shownFor); }, 400);
    },
    lane: lane
  };
  document.addEventListener('desk:event', function(ev){
    var t = (ev.detail || {}).type;
    if (t === 'approval' || t === 'approval_done' || t === 'turn_done' || t === 'session_switched') DeskHome.refresh();
  });
})();
