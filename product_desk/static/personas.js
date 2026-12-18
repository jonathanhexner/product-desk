/* Ask a persona (spec-002 R3, R4): pick a persona (or all of them) in the composer; the question is about the
   picked section, else the whole open document. Answers arrive as persona_* events on the project socket
   (desk.js re-dispatches them as `desk:event`) and show as cards side by side in the chat log. */
(function(){
  var sel = document.getElementById('proj'), composer = document.getElementById('composer');
  var log = document.getElementById('log'), promptBox = document.getElementById('prompt');
  var askmsg = document.getElementById('askmsg');
  if (!sel || !composer || !log) return;
  var loaded = '', runs = {};
  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  function money(v){ return '$' + Number(v || 0).toFixed(2); }
  var bar = el('div'); bar.id = 'personabar'; bar.hidden = true;
  var pick = el('select'); pick.id = 'personapick';
  pick.setAttribute('aria-label', 'Persona to ask about the picked section or the open document');
  var go = el('button', 'Ask persona'); go.type = 'button'; go.id = 'personago';
  go.title = 'Ask about the picked section, else the whole open document; text in the box above is the question (optional)';
  bar.appendChild(pick); bar.appendChild(go);
  composer.appendChild(bar);
  function say(text){ if (askmsg) askmsg.textContent = text; }
  async function load(){
    var pid = sel.value;
    if (!pid || pid === loaded) return;
    loaded = pid; pick.textContent = '';
    try {
      var r = await fetch('/api/personas?project=' + encodeURIComponent(pid));
      var body = await r.json().catch(function(){ return {}; });
      if (pid !== sel.value) return;
      if (!r.ok) throw new Error(body.detail || ('personas: ' + r.status));
      var list = body.personas || [];
      list.forEach(function(p){ var o = el('option', p.label); o.value = p.role; o.title = p.origin + ' file: ' + p.agent + '.md'; pick.appendChild(o); });
      if (list.length > 1){ var all = el('option', 'All ' + list.length + ' (cap ' + money(body.cap_usd) + ')'); all.value = '*'; pick.appendChild(all); }
      bar.hidden = !list.length;
    } catch (e){ bar.hidden = true; say('Personas: ' + e.message); }
  }
  go.addEventListener('click', async function(){
    var state = window.DeskAsk ? DeskAsk.state() : null;
    var target = state && state.target ? state.target : (state && state.doc && state.doc.shown ? {file: state.doc.shown} : null);
    if (!target){ say('Open a document first (or pick a section in Ask mode).'); return; }
    var all = pick.value === '*';
    var body = {project: sel.value, role: all ? '' : pick.value, target: target, question: promptBox.value.trim()};
    go.disabled = true;
    try {
      var r = await fetch('/api/personas/' + (all ? 'ask_all' : 'ask'), {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      var res = await r.json().catch(function(){ return {}; });
      if (!r.ok) throw new Error(typeof res.detail === 'string' ? res.detail : ('ask failed: ' + r.status));
      say(''); promptBox.value = '';
    } catch (e){ say(e.message); }
    go.disabled = false;
  });
  // --- answers -------------------------------------------------------------------------------------------
  function section(card, title, items, fmt){
    if (!items || !items.length) return;
    card.appendChild(el('h4', title));
    var ul = el('ul'); items.forEach(function(i){ ul.appendChild(fmt(i)); }); card.appendChild(ul);
  }
  function cardFor(run, role, label){
    if (!run.cards[role]){
      var c = el('div', '', 'pcard'); c.dataset.role = role;
      var top = el('div', '', 'ptop'); top.appendChild(el('b', label || role)); top.appendChild(el('span', 'waiting', 'pstate'));
      c.appendChild(top); run.grid.appendChild(c); run.cards[role] = c;
    }
    return run.cards[role];
  }
  function runFor(m){
    if (runs[m.run_id] && runs[m.run_id].box.isConnected) return runs[m.run_id];
    var box = el('div', '', 'prun'); box.dataset.run = m.run_id;
    var head = el('div', '', 'phead'); head.appendChild(el('b', 'Personas'));
    head.appendChild(el('span', m.about || '', 'about'));
    var stop = el('button', 'Stop'); stop.type = 'button'; stop.className = 'pstop';
    stop.addEventListener('click', function(){
      stop.disabled = true;
      fetch('/api/personas/stop', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({project: sel.value})});
    });
    head.appendChild(stop); box.appendChild(head);
    if (m.question) box.appendChild(el('div', m.question, 'pq'));
    var grid = el('div', '', 'pgrid'); box.appendChild(grid);
    log.appendChild(box);
    runs[m.run_id] = {box: box, grid: grid, cards: {}, stop: stop};
    return runs[m.run_id];
  }
  function answer(run, m){
    var c = cardFor(run, m.role, m.label);
    c.textContent = '';
    var top = el('div', '', 'ptop'); top.appendChild(el('b', m.label));
    var v = m.text ? m.verdict : (m.status === 'stopped' ? 'Stopped' : 'No answer');
    top.appendChild(el('span', v, 'verdict ' + String(v).toLowerCase().replace(/\s+/g, '-')));
    c.appendChild(top);
    if (m.why) c.appendChild(el('div', m.why, 'why'));
    section(c, 'Likes', m.likes, function(t){ return el('li', t); });
    section(c, 'Concerns', m.concerns, function(x){
      var li = el('li', x.text); if (x.fix) li.appendChild(el('div', 'Fix: ' + x.fix, 'fix')); return li;
    });
    section(c, 'Questions', m.questions, function(t){ return el('li', t); });
    if (m.note) c.appendChild(el('div', m.note, 'pnote'));
    if (m.cost_usd != null) c.appendChild(el('div', money(m.cost_usd) + ' (estimate)', 'pcost'));
    if (m.text){ var d = el('details'); d.appendChild(el('summary', 'Full answer')); d.appendChild(el('pre', m.text)); c.appendChild(d); }
  }
  document.addEventListener('desk:event', function(ev){
    var m = ev.detail || {};
    if (m.type === 'hello'){ runs = {}; return; }
    if (!m.type || m.type.indexOf('persona_') !== 0 || !m.run_id) return;
    var run = runFor(m);
    if (m.type === 'persona_run'){ (m.roles || []).forEach(function(r){ cardFor(run, r.role, r.label); }); }
    else if (m.type === 'persona_start'){ cardFor(run, m.role, m.label).querySelector('.pstate').textContent = 'reading...'; }
    else if (m.type === 'persona_tool'){
      var st = cardFor(run, m.role).querySelector('.pstate');
      if (st) st.textContent = (m.name + ' ' + (m.target || '')).trim();
    }
    else if (m.type === 'persona_answer'){ answer(run, m); }
    else if (m.type === 'persona_run_done'){
      (m.skipped || []).forEach(function(role){
        var st = cardFor(run, role).querySelector('.pstate');
        if (st) st.textContent = m.stopped ? 'not asked: stopped' : 'not asked: ' + money(m.cap_usd) + ' cap reached';
      });
      run.stop.remove();
      run.box.appendChild(el('div', (m.stopped ? 'Stopped. ' : '') + 'Spent ~' + money(m.spent_usd) + ' of the ' + money(m.cap_usd) + ' cap (estimate)', 'pfoot'));
    }
    log.scrollTop = log.scrollHeight;
  });
  sel.addEventListener('change', load);
  new MutationObserver(load).observe(sel, {childList: true});
  load();
})();
