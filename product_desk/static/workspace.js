/* The owner's workspace (spec-009). Every screen has an address (#/...), a Back button and a breadcrumb trail,
   and the browser's own back works:
     #/                         projects: what's left in each, what needs you
     #/p/<pid>                  one project's timeline: needs you, in flight, coming up, done by day
     #/p/<pid>/f/<fid>/<tab>    a feature: summary, PRD, its views, screens, persona opinions, notes
     #/p/<pid>/doc/<path>       a document (desk.js draws it)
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
  var route = {name: ''}, aboutFid = '', aboutTitle = '', notices = [], seq = 0;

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
    if (parts[2] === 'f' && parts[3]) { r.name = 'feature'; r.fid = parts[3]; r.tab = parts[4] || 'summary'; }
    else if (parts[2] === 'doc' && parts[3]) { r.name = 'doc'; r.path = parts.slice(3).join('/'); }
    else if (parts[2] === 'all') r.name = 'all';
    return r;
  }
  function hashOf(r){
    var e = encodeURIComponent;
    if (r.name === 'projects') return '#/';
    var h = '#/p/' + e(r.pid);
    if (r.name === 'feature') return h + '/f/' + e(r.fid) + (r.tab && r.tab !== 'summary' ? '/' + e(r.tab) : '');
    if (r.name === 'doc') return h + '/doc/' + r.path.split('/').map(e).join('/');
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
    if (r.name === 'feature' && r.tab !== 'summary') return {name: 'feature', pid: r.pid, fid: r.fid, tab: 'summary'};
    if (r.name === 'feature' || r.name === 'doc' || r.name === 'all') return {name: 'project', pid: r.pid};
    return {name: 'projects'};
  }
  function trail(r){
    var t = [['Projects', {name: 'projects'}]];
    if (!r.pid) return t;
    t.push([projectName(r.pid), {name: 'project', pid: r.pid}]);
    if (r.name === 'feature'){
      t.push([r.fid, {name: 'feature', pid: r.pid, fid: r.fid, tab: 'summary'}]);
      if (r.tab !== 'summary') t.push([tabLabel(r.tab), r]);
    } else if (r.name === 'doc') t.push([r.path.split('/').pop(), r]);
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
  }
  var names = {};
  function projectName(pid){ return names[pid] || pid.replace(/-[0-9a-f]{6}$/, ''); }
  function tabLabel(tab){
    if (tab === 'prd') return 'PRD';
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
  function noticeCard(n){
    var c = btn('', 'ws-notice k-' + n.kind, function(){
      if (n.kind === 'approval'){ if (window.DeskPhone && document.body.classList.contains('phone')) DeskPhone.show('chat'); return; }
      if (n.feature) go({name: 'feature', pid: n.project, fid: n.feature, tab: 'summary'});
      else go({name: 'project', pid: n.project});
    });
    var top = el('span', '', 'ws-notice-top');
    top.appendChild(el('span', KIND[n.kind] || 'For you', 'ws-kind'));
    top.appendChild(el('span', n.project_name + (n.feature ? ' · ' + n.feature : ''), 'ws-where'));
    c.appendChild(top);
    c.appendChild(el('b', n.title));
    if (n.why) c.appendChild(el('span', n.why, 'ws-why'));
    return c;
  }
  async function loadNotices(){
    try { notices = (await json('/api/notices')).notices || []; } catch (e){ notices = []; }
    needs.textContent = '';
    var h = el('h2', 'Needs you'); h.appendChild(el('span', String(notices.length), 'ws-count'));
    needs.appendChild(h);
    if (!notices.length) needs.appendChild(el('p', 'Nothing waits for you right now.', 'ws-empty'));
    notices.forEach(function(n){ needs.appendChild(noticeCard(n)); });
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
    await Promise.all(list.map(async function(p){
      names[p.id] = p.name;
      var c = btn('', 'ws-project', function(){ go({name: 'project', pid: p.id}); });
      c.appendChild(el('b', p.name));
      grid.appendChild(c);
      try {
        var t = await json('/api/timeline' + q(p.id));
        if (mine !== seq) return;
        var chips = el('span', '', 'ws-chips');
        if (t.needs_you) chips.appendChild(el('span', t.needs_you + ' need you', 'ws-chip you'));
        chips.appendChild(el('span', t.in_flight.length + ' in flight', 'ws-chip'));
        var left = t.in_flight.reduce(function(a, f){ return a + (f.steps_left || 0); }, 0);
        if (left) chips.appendChild(el('span', left + ' steps left', 'ws-chip'));
        c.appendChild(chips);
        var f = t.in_flight[0];
        if (f) c.appendChild(el('span', 'Now: ' + f.title + (f.headline ? ' · ' + f.headline : ''), 'ws-line'));
        var last = t.past[0];
        if (last && last.items[0]) c.appendChild(el('span', 'Last: ' + day(last.date) + ' · ' + last.items[0].text, 'ws-line ws-muted'));
      } catch (e){ c.appendChild(el('span', e.message, 'err')); }
    }));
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
    await ready;
    var mineN = notices.filter(function(n){ return n.project === pid; });
    if (mineN.length){
      var ny = section('Needs you', 'you', mineN.length);
      mineN.forEach(function(n){ ny.appendChild(noticeCard(n)); });
      s.appendChild(ny);
    }
    var fl = section('In flight', 'move', t.in_flight.length);
    if (!t.in_flight.length) fl.appendChild(el('p', 'No feature pages yet. Claude adds one per feature in ' + '.desk/status/.', 'ws-empty'));
    t.in_flight.forEach(function(f){
      var c = btn('', 'ws-feature', function(){ go({name: 'feature', pid: pid, fid: f.feature, tab: 'summary'}); });
      var top = el('span', '', 'ws-notice-top');
      top.appendChild(el('b', f.title));
      if (f.waiting) top.appendChild(el('span', f.waiting + ' for you', 'ws-chip you'));
      c.appendChild(top);
      c.appendChild(lifeBar(f.step, t.lifecycle.length));
      var where = f.step != null && t.lifecycle[f.step] ? 'Step ' + (f.step + 1) + ' of ' + t.lifecycle.length + ': ' + t.lifecycle[f.step] : '';
      if (where) c.appendChild(el('span', where + (f.steps_left != null ? ' · ' + f.steps_left + ' left' : ''), 'ws-muted ws-small'));
      if (f.headline) c.appendChild(el('span', f.headline, 'ws-line'));
      fl.appendChild(c);
    });
    s.appendChild(fl);
    if (t.upcoming.length){
      var up = section('Coming up', 'next', t.upcoming.length), ul = el('ul', '', 'ws-steps');
      t.upcoming.forEach(function(u){
        var li = el('li');
        li.appendChild(el('span', u.who === 'you' ? 'You' : u.who === 'claude' ? 'Claude' : 'Other', 'ws-who ' + u.who));
        var txt = el('span', u.what + (u.when ? ' (' + u.when + ')' : ''));
        li.appendChild(txt);
        var a = el('a', u.feature); a.href = hashOf({name: 'feature', pid: pid, fid: u.feature, tab: 'summary'}); a.className = 'ws-small';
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
          if (i.feature){ var a = el('a', i.feature); a.href = hashOf({name: 'feature', pid: pid, fid: i.feature, tab: 'summary'}); a.className = 'ws-small'; line.appendChild(a); }
          g.appendChild(line);
        }
      });
      if (shots.childNodes.length) g.appendChild(shots);
      past.appendChild(g);
    });
    s.appendChild(past);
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
    var opinionCount = Object.keys(op.opinions || {}).length;
    var tabs = [['summary', 'Summary']];
    if (papers.prd) tabs.push(['prd', 'PRD']);
    lastViews.forEach(function(v, i){ tabs.push(['v' + i, v.title || VIEW[v.kind] || 'View']); });
    if ((st.shots || []).length) tabs.push(['screens', 'Screens · ' + st.shots.length]);
    tabs.push(['opinions', 'Opinions' + (opinionCount ? ' · ' + opinionCount : '')]);
    tabs.push(['notes', 'Notes' + (notes.notes.length ? ' · ' + notes.notes.length : '')]);
    var row = el('div', '', 'ws-tabs'); row.setAttribute('role', 'tablist');
    tabs.forEach(function(t){
      var b = btn(t[1], 'ws-tab', function(){ go({name: 'feature', pid: r.pid, fid: r.fid, tab: t[0]}); });
      b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', String(t[0] === r.tab));
      row.appendChild(b);
    });
    s.appendChild(row);
    var body = el('div', '', 'ws-tabbody'); s.appendChild(body);
    var tab = tabs.some(function(t){ return t[0] === r.tab; }) ? r.tab : 'summary';
    if (tab === 'summary' && window.DeskFeature) DeskFeature.show(r.pid, r.fid, body);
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
    crumbs();
    try {
      if (r.pid && window.DeskDoc && DeskDoc.project() !== r.pid) await DeskDoc.switchProject(r.pid, false);
      if (mine !== seq) return;
      if (r.name === 'projects') await renderProjects(mine);
      else if (r.name === 'project') await renderProject(r.pid, mine);
      else if (r.name === 'feature') await renderFeature(r, mine);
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
    feature: function(pid, fid){ go({name: 'feature', pid: pid, fid: fid, tab: 'summary'}); },
    about: function(){ return aboutFid; },
    go: go, parse: parse
  };
  var ready = loadNotices();
  render(parse(location.hash));                          // owner r1: start on the projects (or the linked screen)
})();
