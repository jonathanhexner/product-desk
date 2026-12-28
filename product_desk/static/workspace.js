/* The owner's workspace (spec-009). Every screen has an address (#/...), a Back button and a breadcrumb trail,
   and the browser's own back works:
     #/                         projects: what's left in each, what needs you
     #/p/<pid>                  one project's timeline: needs you, in flight, coming up, done by day
     #/p/<pid>/f/<fid>/<tab>    a feature: summary, PRD, its views, screens, persona opinions, notes
     #/p/<pid>/doc/<path>       a document (desk.js draws it)
     #/p/<pid>/s/<folder>       a spec as numbers and diagrams (spec-012)
     #/p/<pid>/lib/<shelf>      the library: how it works (arch), roadmap and plans (plans), reports (spec-012)
     #/p/<pid>/all              every list of the project (the spec-004 home screen)
   "Needs you" sits on top of the navigator (the Needs you tab on a phone). A feature's "Chat about this" sends
   the next chat messages with the feature's id, so the agent starts from its PRD, views and opinions. */
(function(){
  var pane = document.getElementById('doc'), nav = document.getElementById('nav');
  if (!pane || !nav) return;
  var KIND = {decision: 'Decide', look: 'Look', 'try': 'Try it', merge: 'Merge OK', stuck: 'Help', prd: 'Approve PRD',
              approval: 'Approve', other: 'For you'};
  var VIEW = {mock: 'Mock', system: 'System', subsystem: 'Subsystem', flow: 'Flow', sequence: 'Sequence',
              classes: 'Classes', tests: 'Tests', state: 'States', data: 'Data', contract: 'Contracts', other: 'View'};
  var SHELF = {arch: 'How it works', plans: 'Roadmap and plans', reports: 'Reports'};
  var STALE_DAYS = 30;                                   // spec-012: open but untouched this long = stalled
  var route = {name: ''}, aboutFid = '', aboutTitle = '', notices = [], seq = 0, apps = {};

  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  function btn(text, cls, fn){ var b = el('button', text, cls); b.type = 'button'; if (fn) b.addEventListener('click', fn); return b; }
  async function json(url, opts){
    var r = await fetch(url, opts);
    var body = await r.json().catch(function(){ return {}; });
    if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'request failed (' + r.status + ')');
    return body;
  }
  function q(pid){ return '?project=' + encodeURIComponent(pid); }
  function day(iso){
    if (!iso) return '';
    var d = new Date(iso.length <= 10 ? iso + 'T12:00:00' : iso);
    return isNaN(d) ? iso : d.toLocaleDateString(undefined, {weekday: 'short', day: 'numeric', month: 'short'});
  }
  // spec-012: every date says how long ago, so an old "in progress" reads as old.
  function daysAgo(iso){
    if (!iso) return null;
    var d = new Date(iso.length <= 10 ? iso + 'T12:00:00' : iso);
    return isNaN(d) ? null : Math.max(0, Math.round((Date.now() - d.getTime()) / 864e5));
  }
  function ago(iso){
    var n = daysAgo(iso);
    if (n == null) return '';
    if (n === 0) return 'today';
    if (n === 1) return 'yesterday';
    if (n < 14) return n + ' days ago';
    if (n < 61) return Math.round(n / 7) + ' weeks ago';
    return Math.round(n / 30) + ' months ago';
  }
  function when(iso){ return iso ? day(iso) + ' · ' + ago(iso) : ''; }
  function lifeBar(step, total){
    var bar = el('div', '', 'ft-life-bar');
    for (var i = 0; i < total; i++) bar.appendChild(el('span', '', step == null ? '' : i < step ? 'y' : i === step ? 'now' : ''));
    return bar;
  }
  function section(title, cls, count){
    var s = el('section', '', 'ws-sec ' + (cls || ''));
    var h = el('h3', title); if (count != null) h.appendChild(el('span', String(count), 'ws-count'));
    s.appendChild(h); return s;
  }

  // --- addresses ----------------------------------------------------------------------------------------
  function parse(hash){
    var parts = (hash || '').replace(/^#\/?/, '').split('/').map(decodeURIComponent);
    if (!parts[0]) return {name: 'projects'};
    if (parts[0] !== 'p' || !parts[1]) return {name: 'projects'};
    var r = {pid: parts[1], name: 'project'};
    if (parts[2] === 'f' && parts[3]) { r.name = 'feature'; r.fid = parts[3]; r.tab = parts[4] || 'brief'; }
    else if (parts[2] === 'doc' && parts[3]) { r.name = 'doc'; r.path = parts.slice(3).join('/'); }
    else if (parts[2] === 's' && parts[3]) { r.name = 'spec'; r.folder = parts.slice(3).join('/'); }
    else if (parts[2] === 'lib') { r.name = 'lib'; r.shelf = parts[3] || 'arch'; }
    else if (parts[2] === 'all') r.name = 'all';
    return r;
  }
  function hashOf(r){
    var e = encodeURIComponent;
    if (r.name === 'projects') return '#/';
    var h = '#/p/' + e(r.pid);
    if (r.name === 'feature') return h + '/f/' + e(r.fid) + (r.tab && r.tab !== 'brief' ? '/' + e(r.tab) : '');
    if (r.name === 'doc') return h + '/doc/' + r.path.split('/').map(e).join('/');
    if (r.name === 'spec') return h + '/s/' + r.folder.split('/').map(e).join('/');
    if (r.name === 'lib') return h + '/lib/' + e(r.shelf || 'arch');
    if (r.name === 'all') return h + '/all';
    return h;
  }
  function go(r){ var h = hashOf(r); if (location.hash === h) render(r); else location.hash = h; }

  // --- back and breadcrumbs ---------------------------------------------------------------------------------
  var bar = el('div', '', 'ws-crumbs'); bar.id = 'crumbbar'; bar.setAttribute('role', 'navigation'); bar.setAttribute('aria-label', 'Where you are');
  // The trail stays the first thing in the document pane, whoever redraws the pane under it.
  function placeBar(){ if (pane.firstChild !== bar) pane.insertBefore(bar, pane.firstChild); }
  new MutationObserver(placeBar).observe(pane, {childList: true});
  placeBar();
  var depth = 0;                                         // screens visited inside the desk, so Back stays inside
  function up(r){
    if (r.name === 'feature' && r.tab !== 'brief') return {name: 'feature', pid: r.pid, fid: r.fid, tab: 'brief'};
    if (r.name === 'feature' || r.name === 'doc' || r.name === 'all' || r.name === 'spec' || r.name === 'lib') return {name: 'project', pid: r.pid};
    return {name: 'projects'};
  }
  function trail(r){
    var t = [['Projects', {name: 'projects'}]];
    if (!r.pid) return t;
    t.push([projectName(r.pid), {name: 'project', pid: r.pid}]);
    if (r.name === 'feature'){
      t.push([r.fid, {name: 'feature', pid: r.pid, fid: r.fid, tab: 'brief'}]);
      if (r.tab !== 'brief') t.push([tabLabel(r.tab), r]);
    } else if (r.name === 'doc') t.push([r.path.split('/').pop(), r]);
    else if (r.name === 'spec') t.push([r.folder.split('/').pop(), r]);
    else if (r.name === 'lib') t.push([SHELF[r.shelf] || 'Library', r]);
    else if (r.name === 'all') t.push(['Everything', r]);
    return t;
  }
  function crumbs(){
    bar.textContent = '';
    if (route.name !== 'projects'){
      bar.appendChild(btn('‹ Back', 'ws-back', function(){ if (depth > 0) history.back(); else go(up(route)); }));
    }
    var t = trail(route), ol = el('ol');
    t.forEach(function(c, i){
      var li = el('li');
      if (i === t.length - 1) { li.appendChild(el('span', c[0])); li.setAttribute('aria-current', 'page'); }
      else { var a = el('a', c[0]); a.href = hashOf(c[1]); li.appendChild(a); }
      ol.appendChild(li);
    });
    bar.appendChild(ol);
    if (!document.body.classList.contains('phone')){          // owner 2026-12-27: let the page use the whole screen
      var f = btn(document.body.classList.contains('ws-focus') ? 'Show side panels' : '⤢ Full width', 'ws-focus-btn', function(){
        var on = !document.body.classList.contains('ws-focus');
        document.body.classList.toggle('ws-focus', on);
        try { localStorage.setItem('desk.focus', on ? '1' : ''); } catch (e){}
        crumbs();
      });
      bar.appendChild(f);
    }
  }
  try { if (localStorage.getItem('desk.focus')) document.body.classList.add('ws-focus'); } catch (e){}
  var names = {};
  function projectName(pid){ return names[pid] || pid.replace(/-[0-9a-f]{6}$/, ''); }
  function tabLabel(tab){
    if (tab === 'prd') return 'PRD';
    if (tab === 'summary') return 'Status';
    if (tab === 'views') return 'Views';
    if (tab === 'opinions') return 'Opinions';
    if (tab === 'notes') return 'Notes';
    if (tab === 'screens') return 'Screens';
    var m = /^v(\d+)$/.exec(tab || '');
    return m && lastViews[+m[1]] ? (lastViews[+m[1]].title || VIEW[lastViews[+m[1]].kind]) : tab;
  }

  // --- needs you (side bar / phone tab) ------------------------------------------------------------------
  var needs = el('section', '', 'ws-needs'); needs.id = 'needs';
  function placeNeeds(){ if (nav.firstChild !== needs) nav.insertBefore(needs, nav.firstChild); }
  new MutationObserver(function(){ if (!nav.contains(needs) || nav.firstChild !== needs) placeNeeds(); })
    .observe(nav, {childList: true});
  function noticeCard(n, first){
    var c = btn('', 'ws-notice k-' + n.kind, function(){
      if (n.kind === 'approval'){ if (window.DeskPhone && document.body.classList.contains('phone')) DeskPhone.show('chat'); return; }
      if (n.feature) go({name: 'feature', pid: n.project, fid: n.feature, tab: 'brief'});
      else go({name: 'project', pid: n.project});
    });
    var top = el('span', '', 'ws-notice-top');
    top.appendChild(el('span', KIND[n.kind] || 'For you', 'ws-kind'));
    if (first || n.priority <= 1) top.appendChild(el('span', 'Do first', 'ws-chip first'));   // spec-012 R3
    top.appendChild(el('span', n.project_name + (n.feature ? ' · ' + n.feature : ''), 'ws-where'));
    c.appendChild(top);
    c.appendChild(el('b', n.title));
    if (n.why) c.appendChild(el('span', n.why, 'ws-why'));
    if (n.since) c.appendChild(el('span', n.kind === 'approval' ? 'Waiting now' : 'Asked ' + when(n.since), 'ws-when'));
    return c;
  }
  async function loadNotices(){
    try { notices = (await json('/api/notices')).notices || []; } catch (e){ notices = []; }
    needs.textContent = '';
    var h = el('h2', 'Needs you'); h.appendChild(el('span', String(notices.length), 'ws-count'));
    needs.appendChild(h);
    if (!notices.length) needs.appendChild(el('p', 'Nothing waits for you right now.', 'ws-empty'));
    notices.forEach(function(n, i){ needs.appendChild(noticeCard(n, i === 0)); });
    placeNeeds();
    if (window.DeskPhone && DeskPhone.needs) DeskPhone.needs(notices.length);
  }

  // --- screens -----------------------------------------------------------------------------------------------
  function screen(){ var s = el('div', '', 'ws'); s.id = 'ws'; pane.textContent = ''; pane.appendChild(s); pane.scrollTop = 0; window.scrollTo(0, 0); return s; }

  async function renderProjects(mine){
    var s = screen();
    s.appendChild(el('h2', 'Your projects', 'ws-title'));
    s.appendChild(el('p', 'What is left in each, and what waits for you. Tap one for its timeline.', 'ws-sub'));
    var list = await json('/api/projects');
    var grid = el('div', '', 'ws-projects'); s.appendChild(grid);
    grid.appendChild(newProjectCard());
    await Promise.all(list.map(async function(p){
      names[p.id] = p.name; apps[p.id] = p.app || '';
      var c = btn('', 'ws-project', function(){ go({name: 'project', pid: p.id}); });
      c.appendChild(el('b', p.name));
      grid.appendChild(c);
      try {
        var t = await json('/api/timeline' + q(p.id));
        if (mine !== seq) return;
        var chips = el('span', '', 'ws-chips');
        if (t.needs_you) chips.appendChild(el('span', t.needs_you + ' need you', 'ws-chip you'));
        var sp = splitSpecs(t);
        chips.appendChild(el('span', (t.in_flight.length + sp.active.length) + ' in flight', 'ws-chip'));
        if (sp.stalled.length) chips.appendChild(el('span', sp.stalled.length + ' stalled', 'ws-chip stalled'));
        c.appendChild(chips);
        if (t.last_change) c.appendChild(el('span', 'Last change: ' + when(t.last_change), 'ws-line ' + (daysAgo(t.last_change) > STALE_DAYS ? 'ws-old' : 'ws-muted')));
        var f = t.in_flight[0];
        if (f) c.appendChild(el('span', 'Now: ' + f.title + (f.headline ? ' · ' + f.headline : ''), 'ws-line'));
        var last = t.past[0];
        if (last && last.items[0]) c.appendChild(el('span', 'Last: ' + day(last.date) + ' · ' + last.items[0].text, 'ws-line ws-muted'));
      } catch (e){ c.appendChild(el('span', e.message, 'err')); }
    }));
  }

  // spec-010: start a new app from here (phone too): a name and what it should do; Claude starts on it at once.
  function newProjectCard(){
    var c = el('div', '', 'ws-new');
    var open = btn('+ New app', 'ws-new-open', function(){ form.hidden = false; open.hidden = true; name.focus(); });
    var form = el('form', '', 'ws-new-form'); form.hidden = true;
    var name = el('input'); name.placeholder = 'Name, e.g. Shopping list'; name.maxLength = 60; name.required = true; name.setAttribute('aria-label', 'App name');
    var idea = el('textarea'); idea.rows = 4; idea.placeholder = 'What should it do? Claude starts building right away.'; idea.setAttribute('aria-label', 'What the app should do');
    var msgEl = el('span', '', 'err'), go1 = el('button', 'Create and start', 'primary'); go1.type = 'submit';
    var cancel = btn('Cancel', '', function(){ form.hidden = true; open.hidden = false; });
    var row = el('span', '', 'ws-new-row'); row.appendChild(go1); row.appendChild(cancel);
    [name, idea, row, msgEl].forEach(function(x){ form.appendChild(x); });
    form.addEventListener('submit', async function(e){
      e.preventDefault();
      if (form.busy) return;                            // a double tap makes one app, no error
      if (!name.value.trim()){ msgEl.textContent = 'Give the app a name.'; return; }
      form.busy = true; go1.disabled = true; msgEl.textContent = '';
      try {
        var p = await json('/api/projects/new', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({name: name.value.trim(), idea: idea.value.trim()})});
        names[p.id] = p.name;
        if (window.DeskDoc && DeskDoc.reloadProjects) await DeskDoc.reloadProjects();
        go({name: 'project', pid: p.id});
        if (idea.value.trim() && window.DeskChat){
          openChat();
          DeskChat.send(idea.value.trim(), p.id);              // the owner's own words; CLAUDE.md says how to build
        }
      } catch (x){ msgEl.textContent = x.message; go1.disabled = false; }
      form.busy = false;
    });
    c.appendChild(open); c.appendChild(form);
    return c;
  }
  function openChat(){
    if (window.DeskPhone && document.body.classList.contains('phone')) DeskPhone.show('chat');
    var box = document.getElementById('prompt'); if (box) box.focus();
  }
  async function appOf(pid){                            // asked each time: "Open app" appears once index.html exists
    try { (await json('/api/projects')).forEach(function(p){ apps[p.id] = p.app || ''; }); } catch (e){}
    return apps[pid] || '';
  }

  async function renderProject(pid, mine){
    var t = await json('/api/timeline' + q(pid));
    if (mine !== seq) return;
    names[pid] = t.name; crumbs();
    var s = screen();
    var head = el('div', '', 'ws-head');
    head.appendChild(el('h2', t.name, 'ws-title'));
    head.appendChild(btn('Everything ›', 'ws-link', function(){ go({name: 'all', pid: pid}); }));
    s.appendChild(head);
    if (t.last_change){
      var old = daysAgo(t.last_change) > STALE_DAYS;
      s.appendChild(el('p', (old ? '⚠ Nothing changed in this folder since ' : 'Last change: ') + when(t.last_change)
        + (old ? '. Is the work happening in another copy?' : ''), old ? 'ws-old' : 'ws-sub'));
    }
    var acts = el('div', '', 'ws-acts'), appUrl = await appOf(pid);
    if (appUrl){ var a = el('a', 'Open app ↗', 'ws-act primary'); a.href = appUrl; a.target = '_blank'; a.rel = 'noopener'; acts.appendChild(a); }
    acts.appendChild(btn('💬 Chat', 'ws-act', function(){ setAbout(''); openChat(); }));
    s.appendChild(acts);
    s.appendChild(libraryRow(pid));
    await ready;
    var mineN = notices.filter(function(n){ return n.project === pid; });
    if (mineN.length){
      var ny = section('Needs you', 'you', mineN.length);
      mineN.forEach(function(n, i){ ny.appendChild(noticeCard(n, i === 0)); });
      s.appendChild(ny);
    }
    var sp = splitSpecs(t);
    var fl = section('In flight', 'move', t.in_flight.length + sp.active.length);
    if (!t.in_flight.length && !sp.active.length) fl.appendChild(el('p', sp.stalled.length ? 'Nothing is moving: no open spec changed in the last ' + STALE_DAYS + ' days.' : 'Nothing in flight.', 'ws-empty'));
    t.in_flight.forEach(function(f){
      var c = btn('', 'ws-feature', function(){ go({name: 'feature', pid: pid, fid: f.feature, tab: 'brief'}); });
      var top = el('span', '', 'ws-notice-top');
      top.appendChild(el('b', f.title));
      if (f.waiting) top.appendChild(el('span', f.waiting + ' for you', 'ws-chip you'));
      c.appendChild(top);
      c.appendChild(lifeBar(f.step, t.lifecycle.length));
      var where = f.step != null && t.lifecycle[f.step] ? 'Step ' + (f.step + 1) + ' of ' + t.lifecycle.length + ': ' + t.lifecycle[f.step] : '';
      if (where) c.appendChild(el('span', where + (f.steps_left != null ? ' · ' + f.steps_left + ' left' : ''), 'ws-muted ws-small'));
      if (f.headline) c.appendChild(el('span', f.headline, 'ws-line'));
      if (f.updated) c.appendChild(el('span', 'Updated ' + when(f.updated), 'ws-when'));
      fl.appendChild(c);
    });
    sp.active.forEach(function(i){ fl.appendChild(specCard(pid, i)); });
    s.appendChild(fl);
    if (sp.planned.length){                                // drafts: written, not being built
      var pl = section('Planned', 'next', sp.planned.length), pf = el('details', '', 'ws-fold');
      pf.appendChild(el('summary', sp.planned.length + (sp.planned.length === 1 ? ' draft is' : ' drafts are') + ' written but not being built yet. Tap to see them.'));
      sp.planned.forEach(function(i){ pf.appendChild(specCard(pid, i)); });
      pl.appendChild(pf); s.appendChild(pl);
    }
    if (sp.stalled.length){                                // spec-012 R5: says "in progress", hasn't moved
      var stl = section('Stalled', 'stalled', sp.stalled.length);
      var fold = el('details', '', 'ws-fold');
      fold.appendChild(el('summary', sp.stalled.length + (sp.stalled.length === 1 ? ' spec says' : ' specs say') + ' open but had no change in over '
        + STALE_DAYS + ' days. Newest: ' + day(sp.stalled[0].changed) + '. Tap to see them.'));
      sp.stalled.forEach(function(i){ fold.appendChild(specCard(pid, i)); });
      stl.appendChild(fold); s.appendChild(stl);
    }
    if (t.upcoming.length){
      var up = section('Coming up', 'next', t.upcoming.length), ul = el('ul', '', 'ws-steps');
      t.upcoming.forEach(function(u){
        var li = el('li');
        li.appendChild(el('span', u.who === 'you' ? 'You' : u.who === 'claude' ? 'Claude' : 'Other', 'ws-who ' + u.who));
        var txt = el('span', u.what + (u.when ? ' (' + u.when + ')' : ''));
        li.appendChild(txt);
        var a = el('a', u.feature); a.href = hashOf({name: 'feature', pid: pid, fid: u.feature, tab: 'brief'}); a.className = 'ws-small';
        li.appendChild(a);
        ul.appendChild(li);
      });
      up.appendChild(ul); s.appendChild(up);
    }
    var past = section('Done, by day', 'done');
    if (!t.past.length) past.appendChild(el('p', 'Nothing in the last two weeks.', 'ws-empty'));
    t.past.forEach(function(d){
      var g = el('div', '', 'ws-day'); g.appendChild(el('h4', day(d.date)));
      var shots = el('div', '', 'ws-shots');
      d.items.forEach(function(i){
        if (i.kind === 'shot'){
          var f = el('figure'); var img = el('img'); img.loading = 'lazy'; img.alt = i.text;
          img.src = '/doc/' + encodeURIComponent(pid) + '/' + i.file.split('/').map(encodeURIComponent).join('/');
          f.appendChild(img); f.appendChild(el('figcaption', i.text));
          f.addEventListener('click', function(){ go({name: 'feature', pid: pid, fid: i.feature, tab: 'screens'}); });
          shots.appendChild(f);
        } else {
          var line = el('div', '', 'ws-item ' + i.kind);
          line.appendChild(el('span', i.kind === 'commit' ? '•' : '✓', 'ws-dot'));
          line.appendChild(el('span', i.text));
          if (i.feature){ var a = el('a', i.feature); a.href = hashOf({name: 'feature', pid: pid, fid: i.feature, tab: 'brief'}); a.className = 'ws-small'; line.appendChild(a); }
          g.appendChild(line);
        }
      });
      if (shots.childNodes.length) g.appendChild(shots);
      past.appendChild(g);
    });
    s.appendChild(past);
  }

  // --- library (spec-012): the system as it is, not only what waits for approval ---------------------------------
  function libraryRow(pid){
    var row = el('div', '', 'ws-lib'); row.setAttribute('role', 'navigation'); row.setAttribute('aria-label', 'Library');
    [['arch', '🏛 How it works'], ['plans', '🗺 Roadmap'], ['reports', '📄 Reports']].forEach(function(x){
      var b = btn(x[1], 'ws-lib-btn', function(){ go({name: 'lib', pid: pid, shelf: x[0]}); }); b.dataset.shelf = x[0]; row.appendChild(b);
    });
    json('/api/library' + q(pid)).then(function(L){                 // counts arrive after the page is drawn
      var n = {arch: L.architecture.reduce(function(a, g){ return a + g.docs.length; }, 0), plans: L.plans.length, reports: L.reports.length};
      row.querySelectorAll('button').forEach(function(b){ b.appendChild(el('span', String(n[b.dataset.shelf]), 'ws-count')); });
    }).catch(function(){});
    return row;
  }
  function docCard(pid, d){
    var a = el('a', '', 'ws-doc'); a.href = hashOf({name: 'doc', pid: pid, path: d.file});
    a.appendChild(el('b', d.title));
    a.appendChild(el('span', (d.date ? day(d.date) + ' · ' : '') + d.file, 'ws-muted ws-small'));
    if (d.fresh) a.appendChild(el('span', d.fresh === 'unchecked' ? '○ not checked against the code yet' : '⚠ may be out of date: ' + d.fresh.replace(/^stale: /, ''), 'ws-when ws-old'));
    return a;
  }
  async function renderLibrary(r, mine){
    var L = await json('/api/library' + q(r.pid));
    if (mine !== seq) return;
    var s = screen();
    s.appendChild(el('h2', SHELF[r.shelf] || 'Library', 'ws-title'));
    var tabs = libraryRow(r.pid); s.appendChild(tabs);
    tabs.querySelectorAll('button').forEach(function(b){ if (b.dataset.shelf === r.shelf) b.setAttribute('aria-current', 'page'); });
    if (r.shelf === 'arch'){
      if (L.key_view){
        var kc = bsec('The system at a glance', 'br-chart'), box = el('div', '', 'br-frame');
        var openFull = el('a', 'Open full page ›', 'ws-link'); openFull.href = hashOf({name: 'doc', pid: r.pid, path: L.key_view});
        kc.querySelector('h3').appendChild(openFull); kc.appendChild(box); s.appendChild(kc);
        DeskDoc.embed(r.pid, L.key_view, box, [], true).catch(function(e){ box.appendChild(el('p', e.message, 'err')); });
      }
      if (!L.architecture.length) s.appendChild(el('p', 'No architecture documents found in this project yet.', 'ws-empty'));
      L.architecture.forEach(function(g){
        var sec = section(g.title, '', g.docs.length), grid = el('div', '', 'ws-docs');
        g.docs.forEach(function(d){ grid.appendChild(docCard(r.pid, d)); });
        sec.appendChild(grid); s.appendChild(sec);
      });
    } else {
      var list = r.shelf === 'plans' ? L.plans : L.reports;
      var sec2 = section(SHELF[r.shelf], '', list.length), grid2 = el('div', '', 'ws-docs');
      if (!list.length) sec2.appendChild(el('p', r.shelf === 'plans' ? 'No roadmap found (ROADMAP.md).' : 'No reports yet. Claude saves one per piece of work in .desk/reports/.', 'ws-empty'));
      list.forEach(function(d){ grid2.appendChild(docCard(r.pid, d)); });
      sec2.appendChild(grid2); s.appendChild(sec2);
    }
  }

  // --- specs (spec-012) ---------------------------------------------------------------------------------------
  function num(x){ var m = /(\d+)/.exec(x || ''); return m ? parseInt(m[1], 10) : null; }
  /** Open specs not already shown as a feature page: moving (in progress or review), planned (drafts), stalled. */
  function splitSpecs(t){
    var have = t.in_flight.map(function(f){ return num(f.feature); }).filter(function(n){ return n != null; });
    var specs = (t.specs || []).filter(function(i){ return !(i.number && have.indexOf(parseInt(i.number, 10)) >= 0); });
    return {active: specs.filter(function(i){ return !i.stalled && i.lane !== 'plan'; }),
            planned: specs.filter(function(i){ return !i.stalled && i.lane === 'plan'; }),
            stalled: specs.filter(function(i){ return i.stalled; })};
  }
  function reqBar(i){
    var bar = el('div', '', 'sp-bar'); bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', i.req_done + ' of ' + i.req_total + ' requirements done');
    var todo = i.req_total - i.req_done - i.req_part;
    [['done', i.req_done], ['part', i.req_part], ['todo', todo]].forEach(function(p){
      if (p[1] > 0){ var x = el('i', '', p[0]); x.style.flexGrow = p[1]; bar.appendChild(x); }
    });
    return bar;
  }
  function specCard(pid, i){
    var c = btn('', 'ws-feature sp-card' + (i.stalled ? ' is-stalled' : ''), function(){ go({name: 'spec', pid: pid, folder: i.folder}); });
    var top = el('span', '', 'ws-notice-top');
    top.appendChild(el('b', i.title));
    top.appendChild(el('span', i.short || i.lane, 'ws-chip'));
    c.appendChild(top);
    if (i.req_total){
      c.appendChild(reqBar(i));
      c.appendChild(el('span', i.req_done + ' of ' + i.req_total + ' requirements done' + (i.req_part ? ', ' + i.req_part + ' partly' : ''), 'ws-muted ws-small'));
    }
    c.appendChild(el('span', 'Last change ' + when(i.changed), i.stalled ? 'ws-when ws-old' : 'ws-when'));
    return c;
  }
  async function renderSpec(r, mine){
    var p = await json('/api/spec' + q(r.pid) + '&folder=' + encodeURIComponent(r.folder));
    if (mine !== seq) return;
    var i = p.item, s = screen(), root = el('div', '', 'br'); root.id = 'spec';
    var head = el('section', '', 'br-ask' + (i.stalled ? ' needs' : ''));
    head.appendChild(el('span', (i.short || i.lane) + (i.stalled ? ' · stalled' : ''), 'br-eyebrow'));
    head.appendChild(el('h3', i.title));
    if (i.status && i.status !== i.short) head.appendChild(el('p', i.status));
    var full = el('a', 'Read the full spec ›', 'ws-link'); full.href = hashOf({name: 'doc', pid: r.pid, path: i.path});
    head.appendChild(full);
    root.appendChild(head);
    var nums = el('div', '', 'br-numbers');
    function tile(v, label, note){ var t = el('div', '', 'br-num'); t.appendChild(el('b', v)); t.appendChild(el('span', label)); if (note) t.appendChild(el('small', note)); nums.appendChild(t); }
    if (i.req_total) tile(i.req_done + ' / ' + i.req_total, 'requirements done', i.req_part ? i.req_part + ' partly done' : '');
    tile(ago(i.changed) || '–', 'last change', day(i.changed) + (i.stalled ? ' · stalled (over ' + STALE_DAYS + ' days)' : ''));
    tile(String(p.diagrams.length), p.diagrams.length === 1 ? 'diagram' : 'diagrams');
    root.appendChild(nums);
    var rs = null;
    if (i.req_total){
      rs = bsec('Requirements', 'sp-reqs'); rs.appendChild(reqBar(i));
      var ul = el('ul', '', 'sp-list');
      p.requirements.forEach(function(x){
        var li = el('li', '', 'st-' + x.state);
        li.appendChild(el('span', x.state === 'done' ? '●' : x.state === 'part' ? '◐' : '○', 'sp-dot'));
        li.appendChild(el('b', x.id));
        li.appendChild(el('span', x.text));
        ul.appendChild(li);
      });
      rs.appendChild(ul);
    }
    if (p.objective){ var ob = bsec('What it is for', 'br-problem'); ob.appendChild(el('p', p.objective, 'br-lead')); root.appendChild(ob); }
    s.appendChild(root);
    p.diagrams.forEach(function(d){
      var ds = bsec(d.title, 'br-chart'), box = el('div', '', 'br-frame'); ds.appendChild(box); root.appendChild(ds);
      DeskDoc.embedText('```mermaid\n' + d.code + '\n```', box, d.title);
    });
    if (!p.diagrams.length) root.appendChild(el('p', 'This spec has no diagrams yet.', 'ws-empty'));
    if (rs) root.appendChild(rs);                          // the full list after the pictures
  }

  var lastViews = [];
  async function renderFeature(r, mine){
    var page = await json('/api/status/' + encodeURIComponent(r.fid) + q(r.pid));
    var op = await json('/api/opinions/' + encodeURIComponent(r.fid) + q(r.pid)).catch(function(){ return {opinions: {}, personas: []}; });
    var notes = await json('/api/notes/' + encodeURIComponent(r.fid) + q(r.pid)).catch(function(){ return {notes: []}; });
    var papers = await json('/api/feature/' + encodeURIComponent(r.fid) + q(r.pid)).catch(function(){ return {prd: '', views: []}; });
    if (mine !== seq) return;
    var st = page.status; lastViews = papers.views || [];
    crumbs();
    var s = screen();
    var head = el('div', '', 'ws-fhead');
    head.appendChild(el('h2', st.title, 'ws-title'));
    head.appendChild(lifeBar(st.step, page.lifecycle.length));
    if (st.step != null && page.lifecycle[st.step]) head.appendChild(el('span', 'Step ' + (st.step + 1) + ' of ' + page.lifecycle.length + ': ' + page.lifecycle[st.step], 'ws-muted ws-small'));
    s.appendChild(head);
    var fApp = await appOf(r.pid);                        // spec-010: try it straight from the feature
    if (fApp){ var fa = el('a', 'Open app ↗', 'ws-act primary'); fa.href = fApp; fa.target = '_blank'; fa.rel = 'noopener'; var fr = el('div', '', 'ws-acts'); fr.appendChild(fa); s.appendChild(fr); }
    var opinionCount = Object.keys(op.opinions || {}).length;
    var tabs = [['brief', 'Brief'], ['summary', 'Status']];
    if (papers.prd) tabs.push(['prd', 'PRD']);
    if (lastViews.length) tabs.push(['views', 'Views · ' + lastViews.length]);
    if ((st.shots || []).length) tabs.push(['screens', 'Screens · ' + st.shots.length]);
    tabs.push(['opinions', 'Opinions' + (opinionCount ? ' · ' + opinionCount : '')]);
    tabs.push(['notes', 'Notes' + (notes.notes.length ? ' · ' + notes.notes.length : '')]);
    var row = el('div', '', 'ws-tabs'); row.setAttribute('role', 'tablist');
    tabs.forEach(function(t){
      var b = btn(t[1], 'ws-tab', function(){ go({name: 'feature', pid: r.pid, fid: r.fid, tab: t[0]}); });
      var on = t[0] === r.tab || (t[0] === 'views' && /^v\d+$/.test(r.tab || ''));
      b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', String(on));
      row.appendChild(b);
    });
    s.appendChild(row);
    var body = el('div', '', 'ws-tabbody'); s.appendChild(body);
    var tab = tabs.some(function(t){ return t[0] === r.tab; }) || (/^v\d+$/.test(r.tab || '') && lastViews[+r.tab.slice(1)]) ? r.tab : 'brief';
    if (tab === 'views' || /^v\d+$/.test(tab)) body.appendChild(viewChips(r, tab));
    if (tab === 'brief') renderBrief(body, r, page, papers, op);
    else if (tab === 'views') body.appendChild(el('p', 'Pick a view. The first ones were drawn for this feature; the project views show where it sits (changed boxes in orange).', 'ws-hl muted'));
    else if (tab === 'summary' && window.DeskFeature) DeskFeature.show(r.pid, r.fid, body);
    else if (tab === 'prd') docTab(body, r.pid, papers.prd, [], 'PRD');
    else if (/^v\d+$/.test(tab) && lastViews[+tab.slice(1)].href && !lastViews[+tab.slice(1)].file){
      var lv = lastViews[+tab.slice(1)], a = el('a', 'Open ' + (lv.title || 'the page') + ' ↗', 'ws-open');
      a.href = /^https?:\/\//.test(lv.href) ? lv.href : '#'; a.target = '_blank'; a.rel = 'noopener';
      body.appendChild(el('p', 'This view is a page of its own; it opens in a new tab.', 'ws-hl muted'));
      body.appendChild(a);
    }
    else if (/^v\d+$/.test(tab)){
      var v = lastViews[+tab.slice(1)];
      if (!v.new && v.highlight && v.highlight.length) body.appendChild(el('p', 'This feature changes the parts marked in orange: ' + v.highlight.join(', ') + '.', 'ws-hl'));
      else if (v.project_view) body.appendChild(el('p', 'The project view. Claude marks the parts this feature changes when it updates the feature page.', 'ws-hl muted'));
      else if (v.new) body.appendChild(el('p', 'Drawn for this feature.', 'ws-hl'));
      docTab(body, r.pid, v.file, v.highlight || [], v.title || VIEW[v.kind]);
    }
    else if (tab === 'screens') screensTab(body, r.pid, st.shots);
    else if (tab === 'opinions') opinionsTab(body, r, op, st);
    else if (tab === 'notes') notesTab(body, notes.notes);
    s.appendChild(actionBar(r, st, tab));
  }
  function viewChips(r, tab){
    var row = el('div', '', 'ws-viewchips');
    lastViews.forEach(function(v, i){
      var c = btn((v.title || VIEW[v.kind] || 'View') + (v.href && !v.file ? ' ↗' : ''), 'ws-vchip' + (v.project_view ? ' proj' : ''), function(){ go({name: 'feature', pid: r.pid, fid: r.fid, tab: 'v' + i}); });
      c.setAttribute('aria-pressed', String(tab === 'v' + i));
      c.appendChild(el('small', v.project_view ? 'project' : (VIEW[v.kind] || 'view')));
      row.appendChild(c);
    });
    return row;
  }

  // --- the decision brief: what a CEO or head of engineering reads first (spec-009 R11) -------------------------
  function bsec(title, cls){ var x = el('section', '', 'br-sec ' + (cls || '')); x.appendChild(el('h3', title)); return x; }
  function refLink(pid, ref){
    var a = el('a', ref.label, 'br-ref');
    if (ref.file){ a.href = hashOf({name: 'doc', pid: pid, path: ref.file}); }
    else { a.href = /^https?:\/\//.test(ref.href || '') ? ref.href : '#'; a.target = '_blank'; a.rel = 'noopener'; a.textContent += ' ↗'; }
    return a;
  }
  function renderBrief(body, r, page, papers, op){
    var st = page.status, b = papers.brief || {}, answers = page.answers || {};
    var waiting = st.decisions.filter(function(d){ return !answers[d.id]; });
    var yours = st.next.filter(function(n){ return n.who === 'you' && ['', 'now', 'today', 'asap'].indexOf((n.when || '').toLowerCase()) >= 0; });
    var root = el('div', '', 'br'); root.id = 'brief';

    // 1. the ask
    var ask = el('section', '', 'br-ask' + (waiting.length || yours.length ? ' needs' : ''));
    ask.appendChild(el('span', waiting.length ? (waiting.length === 1 ? 'One decision for you' : waiting.length + ' decisions for you')
                              : yours.length ? 'One thing for you' : 'For your information', 'br-eyebrow'));
    ask.appendChild(el('h3', b.ask || (waiting[0] ? waiting[0].question : yours[0] ? yours[0].what : st.headline)));
    if (waiting.length === 1 && !b.ask){
      var rec1 = waiting[0].options.filter(function(o){ return o.recommended; })[0];
      if (rec1) ask.appendChild(el('span', 'Recommended: ' + rec1.label, 'br-rec'));
    } else if (waiting.length){
      var ul = el('ul', '', 'br-asks');
      waiting.forEach(function(d){
        var li = el('li'), rec = d.options.filter(function(o){ return o.recommended; })[0];
        var jump = el('a', d.question); jump.href = '#';
        jump.addEventListener('click', function(e){ e.preventDefault(); var t = document.getElementById('dec-' + d.id); if (t) t.scrollIntoView({behavior: 'smooth'}); });
        li.appendChild(jump);
        if (rec) li.appendChild(el('span', 'Recommended: ' + rec.label, 'br-rec'));
        ul.appendChild(li);
      });
      ask.appendChild(ul);
    } else if (yours.length > 1 || (yours.length && b.ask)){
      var ul2 = el('ul', '', 'br-asks'); yours.forEach(function(n){ ul2.appendChild(el('li', n.what)); }); ask.appendChild(ul2);
    } else if (!yours.length && st.now) ask.appendChild(el('p', st.now));
    // The decision's own brief: a link in its "why", else a link named for it, else the page's first link.
    var guide = null;
    if (waiting.length){
      var url = /(https?:\/\/[^\s)]+)/.exec(waiting[0].why || '');
      if (url) guide = {label: 'Decision brief: ' + waiting[0].question, href: url[1]};
      else guide = (st.links || []).filter(function(l){ return /brief/i.test(l.label); })[0] || null;
    }
    if (!guide && yours.length) guide = (st.links || [])[0] || null;
    if (guide) ask.appendChild(refLink(r.pid, {label: '📖 ' + guide.label, href: guide.href}));
    root.appendChild(ask);

    // 2. the few numbers the decision rests on
    if ((b.numbers || []).length){
      var nums = el('div', '', 'br-numbers');
      b.numbers.forEach(function(n){ var t = el('div', '', 'br-num'); t.appendChild(el('b', n.value)); t.appendChild(el('span', n.label)); if (n.note) t.appendChild(el('small', n.note)); nums.appendChild(t); });
      root.appendChild(nums);
    }

    // 3. problem and background, with the architecture to click into
    if (b.problem || (b.background || []).length || (b.context || []).length){
      var pb = bsec('Problem and background', 'br-problem'), cols = el('div', '', 'br-cols'), left = el('div');
      if (b.problem) left.appendChild(el('p', b.problem, 'br-lead'));
      if ((b.background || []).length){ var bl = el('ul'); b.background.slice(0, 3).forEach(function(t){ bl.appendChild(el('li', t)); }); left.appendChild(bl); }
      cols.appendChild(left);
      if ((b.context || []).length){
        var right = el('div', '', 'br-context'); right.appendChild(el('span', 'Where it sits', 'br-eyebrow'));
        b.context.forEach(function(c){ right.appendChild(refLink(r.pid, c)); });
        cols.appendChild(right);
      }
      pb.appendChild(cols); root.appendChild(pb);
    }

    // 4. the key chart, large
    if (b.key_view){
      var kv = lastViews.filter(function(v){ return v.file === b.key_view; })[0] || {title: b.key_view, highlight: []};
      var kc = bsec('Key chart: ' + (kv.title || b.key_view), 'br-chart');
      var openFull = el('a', 'Open full page ›', 'ws-link'); openFull.href = hashOf({name: 'doc', pid: r.pid, path: b.key_view});
      kc.querySelector('h3').appendChild(openFull);
      var frameBox = el('div', '', 'br-frame'); kc.appendChild(frameBox); root.appendChild(kc);
      DeskDoc.embed(r.pid, b.key_view, frameBox, kv.highlight || [], true).catch(function(e){ frameBox.appendChild(el('p', e.message, 'err')); });
    }

    // 5. the decisions, each option with what follows from it
    if (st.decisions.length && window.DeskFeature && DeskFeature.decisionCard){
      if (waiting.length){
        var ds = bsec('Decide', 'br-decide');
        waiting.forEach(function(d){
          var c = DeskFeature.decisionCard(r.pid, r.fid, d, null, function(){ render(route); loadNotices(); });
          c.id = 'dec-' + d.id; ds.appendChild(c);
        });
        root.appendChild(ds);
      }
      var taken = st.decisions.filter(function(d){ return answers[d.id]; });
      if (taken.length){                                 // already decided: one line each, details on the Status tab
        var ts = bsec('Already decided', 'br-taken'), tl = el('ul');
        taken.forEach(function(d){
          var a = answers[d.id], o = d.options.filter(function(x){ return x.id === a.choice; })[0];
          var li = el('li'); li.appendChild(el('span', d.question + ' ')); li.appendChild(el('b', o ? o.label : a.choice));
          if (a.note) li.appendChild(el('span', ' · ' + a.note, 'ws-muted'));
          tl.appendChild(li);
        });
        ts.appendChild(tl); root.appendChild(ts);
      }
    }

    // 6. what the personas say
    var roles = op.personas.length ? op.personas : Object.keys(op.opinions || {}).map(function(k){ return {role: k, label: (op.opinions[k] || {}).label || k}; });
    if (roles.length){
      var tally = {};
      roles.forEach(function(p){ var o = op.opinions[p.role]; var v = o ? (o.verdict || 'Unclear') : 'Not yet'; tally[v] = (tally[v] || 0) + 1; });
      var ps = bsec('What the personas say', 'br-personas');
      ps.querySelector('h3').appendChild(el('span', Object.keys(tally).map(function(k){ return tally[k] + ' ' + k.toLowerCase(); }).join(' · '), 'br-tally'));
      var grid = el('div', '', 'br-pgrid');
      roles.forEach(function(p){
        var o = op.opinions[p.role], c = el('button', '', 'br-pcard'); c.type = 'button';
        var h = el('span', '', 'br-phead');
        h.appendChild(el('b', p.label));
        h.appendChild(el('span', o ? (o.verdict || 'Unclear') : 'not yet', 'ws-verdict v-' + (o ? String(o.verdict || 'unclear').toLowerCase() : 'unclear')));
        c.appendChild(h);
        c.appendChild(el('span', o ? (o.why || '') : 'Writes by itself at the next stage change.', 'br-pwhy'));
        if (o && (o.concerns || []).length){
          var more = el('ul', '', 'br-pmore'); more.hidden = true;
          o.concerns.forEach(function(x){ more.appendChild(el('li', typeof x === 'string' ? x : x.text + (x.fix ? ' Fix: ' + x.fix : ''))); });
          c.appendChild(more);
          c.appendChild(el('span', 'Tap for concerns and fixes', 'br-more'));
          c.addEventListener('click', function(){ more.hidden = !more.hidden; c.classList.toggle('open', !more.hidden); });
        }
        grid.appendChild(c);
      });
      ps.appendChild(grid); root.appendChild(ps);
    }

    // 7. impact, three hats
    var imp = b.impact || {};
    if (imp.product || imp.engineering || imp.business){
      var is = bsec('Impact', 'br-impact'), ig = el('div', '', 'br-hats');
      [['Product', imp.product], ['Engineering', imp.engineering], ['Business', imp.business]].forEach(function(h){
        if (!h[1]) return;
        var d = el('div', '', 'br-hat'); d.appendChild(el('span', h[0], 'br-eyebrow')); d.appendChild(el('p', h[1])); ig.appendChild(d);
      });
      is.appendChild(ig); root.appendChild(is);
    }

    // 8. risks: the brief's own, then each worried persona's first concern
    var risks = (b.risks || []).map(function(t){ return [t, '']; });
    roles.forEach(function(p){
      var o = op.opinions[p.role];
      if (o && /concern|block/i.test(o.verdict || '') && (o.concerns || [])[0]){ var x = o.concerns[0]; risks.push([typeof x === 'string' ? x : x.text, p.label]); }
    });
    if (risks.length){
      var rs = bsec('Risks', 'br-risks'), rl = el('ul');
      risks.slice(0, 5).forEach(function(x){ var li = el('li', x[0]); if (x[1]) li.appendChild(el('span', ' · ' + x[1], 'ws-muted')); rl.appendChild(li); });
      rs.appendChild(rl); root.appendChild(rs);
    }

    // 9. dive deeper
    var dd = bsec('Dive deeper', 'br-deeper'), chips = el('div', '', 'br-chips');
    [['summary', 'Full status'], ['prd', 'PRD'], ['views', 'All views'], ['screens', 'Screens'], ['opinions', 'Opinions in full'], ['notes', 'Notes']].forEach(function(t){
      if (t[0] === 'prd' && !papers.prd) return;
      if (t[0] === 'views' && !lastViews.length) return;
      if (t[0] === 'screens' && !(st.shots || []).length) return;
      chips.appendChild(btn(t[1], 'br-chip', function(){ go({name: 'feature', pid: r.pid, fid: r.fid, tab: t[0]}); }));
    });
    (st.links || []).forEach(function(l){ chips.appendChild(refLink(r.pid, l)); });
    dd.appendChild(chips); root.appendChild(dd);
    if ((b.filled_from_prd || []).length) root.appendChild(el('p', 'Problem, background and impact come from the PRD until Claude writes this feature’s brief.', 'ws-muted ws-small'));
    body.appendChild(root);
  }

  function docTab(body, pid, path, highlight, label){
    var open = el('a', 'Open full page ›', 'ws-link'); open.href = hashOf({name: 'doc', pid: pid, path: path});
    var top = el('div', '', 'ws-doctop'); top.appendChild(el('code', path)); top.appendChild(open);
    body.appendChild(top);
    DeskDoc.embed(pid, path, body, highlight).catch(function(e){ body.appendChild(el('p', label + ': ' + e.message, 'err')); });
  }
  function screensTab(body, pid, shots){
    var g = el('div', '', 'ws-shots big');
    shots.forEach(function(sh){
      var f = el('figure'), img = el('img'); img.alt = sh.caption; img.loading = 'lazy';
      img.src = '/doc/' + encodeURIComponent(pid) + '/' + sh.file.split('/').map(encodeURIComponent).join('/');
      f.appendChild(img); f.appendChild(el('figcaption', sh.caption + (sh.at ? ' · ' + day(sh.at) : '')));
      g.appendChild(f);
    });
    body.appendChild(g);
  }
  function opinionsTab(body, r, op, st){
    var personas = op.personas.length ? op.personas : Object.keys(op.opinions).map(function(k){ return {role: k, label: op.opinions[k].label || k}; });
    if (!personas.length) body.appendChild(el('p', 'This project has no personas (desk.yaml personas: {}).', 'ws-empty'));
    personas.forEach(function(p){
      var o = op.opinions[p.role], c = el('div', '', 'ws-op');
      var h = el('div', '', 'ws-op-head');
      h.appendChild(el('span', p.label.split(/[\s()]+/).filter(Boolean).map(function(w){ return w[0]; }).join('').slice(0, 3).toUpperCase(), 'ws-av'));
      h.appendChild(el('b', p.label));
      if (o) h.appendChild(el('span', o.verdict || 'Unclear', 'ws-verdict v-' + String(o.verdict || 'unclear').toLowerCase()));
      c.appendChild(h);
      if (!o){ c.appendChild(el('p', 'Not written yet. Personas write by themselves when the stage changes.', 'ws-empty')); body.appendChild(c); return; }
      if (o.why) c.appendChild(el('p', o.why));
      function list(title, items, fmt){
        if (!items || !items.length) return;
        c.appendChild(el('h4', title)); var ul = el('ul');
        items.forEach(function(i){ ul.appendChild(el('li', fmt ? fmt(i) : i)); }); c.appendChild(ul);
      }
      list('Likes', o.likes);
      list('Concerns', o.concerns, function(x){ return typeof x === 'string' ? x : x.text + (x.fix ? ' Fix: ' + x.fix : ''); });
      list('Questions for you', o.questions);
      var stale = o.step !== st.step;
      c.appendChild(el('span', (o.at ? 'Written ' + day(o.at) : '') + (stale ? ' · at an earlier stage' : ''), 'ws-muted ws-small'));
      body.appendChild(c);
    });
    var again = btn('Ask them again now', 'ws-link', async function(){
      again.disabled = true;
      try { await json('/api/opinions/' + encodeURIComponent(r.fid) + '/refresh', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({project: r.pid})});
            again.textContent = 'Asked; opinions arrive one by one'; }
      catch (e){ again.textContent = e.message; }
    });
    body.appendChild(again);
  }
  function notesTab(body, notes){
    if (!notes.length) body.appendChild(el('p', 'No notes yet. Write one below; Claude picks it up from the inbox.', 'ws-empty'));
    notes.slice().reverse().forEach(function(n){
      var c = el('div', '', 'ws-note');
      c.appendChild(el('span', day(n.at) + (n.about ? ' · on ' + n.about : ''), 'ws-muted ws-small'));
      c.appendChild(el('p', n.text));
      body.appendChild(c);
    });
  }
  function actionBar(r, st, tab){
    var a = el('div', '', 'ws-actions');
    var input = el('input'); input.type = 'text'; input.placeholder = 'Quick note on ' + (tab === 'summary' ? 'this feature' : tabLabel(tab)) + '…';
    input.setAttribute('aria-label', 'Quick note');
    var save = btn('Save note', 'ws-save', async function(){
      var text = input.value.trim(); if (!text) { input.focus(); return; }
      save.disabled = true;
      try {
        await json('/api/notes/' + encodeURIComponent(r.fid), {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({project: r.pid, text: text, about: tab === 'summary' ? '' : tabLabel(tab)})});
        input.value = ''; save.textContent = 'Saved'; setTimeout(function(){ save.textContent = 'Save note'; save.disabled = false; }, 1500);
      } catch (e){ save.textContent = e.message; save.disabled = false; }
    });
    input.addEventListener('keydown', function(e){ if (e.key === 'Enter') save.click(); });
    var chat = btn('💬 Chat about this feature', 'ws-chat', function(){ setAbout(r.fid, st.title); });
    var line = el('div', '', 'ws-noteline'); line.appendChild(input); line.appendChild(save);
    a.appendChild(line); a.appendChild(chat);
    return a;
  }

  // --- feature chat ------------------------------------------------------------------------------------------
  var chip = el('div', '', 'ws-about'); chip.id = 'aboutfeature'; chip.hidden = true;
  var prompt = document.getElementById('prompt');
  if (prompt) prompt.parentNode.insertBefore(chip, prompt);
  function setAbout(fid, title){
    aboutFid = fid || ''; aboutTitle = title || '';
    chip.textContent = '';
    chip.hidden = !aboutFid;
    if (aboutFid){
      chip.appendChild(el('span', 'Chatting about ' + aboutFid + (aboutTitle ? ' · ' + aboutTitle : '') + '. The agent reads its PRD, views, opinions and notes.'));
      chip.appendChild(btn('×', 'ws-x', function(){ setAbout(''); }));
      if (window.DeskPhone && document.body.classList.contains('phone')) DeskPhone.show('chat');
      if (prompt){ prompt.placeholder = 'Your feedback or question on ' + aboutFid + '…'; prompt.focus(); }
    } else if (prompt) prompt.placeholder = 'Ask Claude about this project (Ctrl+Enter sends)';
  }

  // --- router ------------------------------------------------------------------------------------------------
  async function render(r){
    route = r; var mine = ++seq;
    if (window.DeskHome && r.name !== 'all') DeskHome.hide();    // a late spec-004 home never paints over this screen
    crumbs();
    try {
      if (r.pid && window.DeskDoc && DeskDoc.project() !== r.pid) await DeskDoc.switchProject(r.pid, false);
      if (mine !== seq) return;
      if (r.name === 'projects') await renderProjects(mine);
      else if (r.name === 'project') await renderProject(r.pid, mine);
      else if (r.name === 'feature') await renderFeature(r, mine);
      else if (r.name === 'spec') await renderSpec(r, mine);
      else if (r.name === 'lib') await renderLibrary(r, mine);
      else if (r.name === 'doc') await DeskDoc.openIn(r.pid, r.path);
      else if (r.name === 'all' && window.DeskHome) DeskHome.show(r.pid);
    } catch (e){
      if (mine !== seq) return;
      pane.textContent = ''; pane.appendChild(el('p', e.message, 'err'));
    }
  }
  window.addEventListener('hashchange', function(){ depth++; render(parse(location.hash)); });
  // A document opened from the navigator or a home tile: give it an address and a trail.
  document.addEventListener('desk:doc', function(e){
    var d = e.detail || {};
    if (route.name === 'doc' && route.path === d.path) return;
    depth++;
    try { history.pushState(null, '', hashOf({name: 'doc', pid: d.pid, path: d.path})); } catch (x){}
    route = {name: 'doc', pid: d.pid, path: d.path}; crumbs();
  });
  document.addEventListener('desk:event', function(e){
    var m = e.detail || {};
    if (m.type === 'files' || m.type === 'opinion' || m.type === 'approval' || m.type === 'answered') {
      clearTimeout(loadNotices.t); loadNotices.t = setTimeout(loadNotices, 500);
    }
    if (m.type === 'opinion' && route.name === 'feature' && route.tab === 'opinions') render(route);
  });

  window.DeskWorkspace = {
    /** desk.js's showHome: the project's timeline (first call: the address in the link wins). */
    home: function(pid, first){
      if (first) return;                                 // the first screen is drawn below, whatever loads first
      go({name: 'project', pid: pid});
    },
    feature: function(pid, fid){ go({name: 'feature', pid: pid, fid: fid, tab: 'brief'}); },
    about: function(){ return aboutFid; },
    go: go, parse: parse
  };
  var ready = loadNotices();
  render(parse(location.hash));                          // owner r1: start on the projects (or the linked screen)
})();
