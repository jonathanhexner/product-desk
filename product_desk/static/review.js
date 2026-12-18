/* Code review on the desk (spec-002 R9-R12). When the open document sits in a spec folder (one with a
   spec.md), a review panel shows under the document bar: Run code review (the project's /code-review as a
   chat turn), the REVIEW.md findings with Accept / Waive / Fix, and Mark Implemented, which the server
   refuses while a High finding is open. The chat turns show in the chat like any typed prompt. */
(function(){
  var docPane = document.getElementById('doc'), sel = document.getElementById('proj');
  if (!docPane || !sel) return;
  var cache = {}, openState = {}, current = null, waitingRun = null;
  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  function button(text, cls){ var b = el('button', text, cls); b.type = 'button'; return b; }
  function specOf(path){ var i = path.lastIndexOf('/'); return i > 0 ? path.slice(0, i) : ''; }
  async function call(url, body){
    var r = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
    var out = await r.json().catch(function(){ return {}; });
    if (!r.ok) throw Object.assign(new Error(typeof out.detail === 'string' ? out.detail : ('review failed: ' + r.status)), {status: r.status});
    return out;
  }
  function key(pid, spec){ return pid + '|' + spec; }
  // The document bar is rebuilt on every open and refresh; put the panel back under it each time.
  function onDocChange(){
    var codeEl = document.querySelector('#docbar code');
    if (!codeEl){ current = null; return; }
    if (document.getElementById('review')) return;
    var spec = specOf(codeEl.textContent), pid = sel.value;
    if (!spec || !pid){ current = null; return; }
    current = {pid: pid, spec: spec};
    if (cache[key(pid, spec)] === false) return;          // known not to be a spec folder
    if (cache[key(pid, spec)]) render(cache[key(pid, spec)]);
    load();
  }
  async function load(){
    if (!current) return;
    var want = current;
    try {
      var st = await call('/api/review?project=' + encodeURIComponent(want.pid) + '&spec=' + encodeURIComponent(want.spec));
      cache[key(want.pid, want.spec)] = st;
      if (current === want) render(st);
    } catch (e){
      if (e.status === 404 || e.status === 400){ cache[key(want.pid, want.spec)] = false; drop(); return; }   // not a spec folder
      if (current === want) note(e.message);
    }
  }
  function drop(){ var old = document.getElementById('review'); if (old) old.remove(); }
  function note(text){
    var box = document.getElementById('review'); if (!box) return;
    var old = box.querySelector('.revmsg'); if (old) old.remove();
    if (text) box.appendChild(el('div', text, 'revmsg err'));
  }
  function summaryText(st){
    if (!st.exists) return 'Code review: no REVIEW.md yet';
    var n = st.findings.length;
    return 'Code review: ' + n + ' finding' + (n === 1 ? '' : 's') + (st.blockers.length ? ', ' + st.blockers.length + ' open High' : ', no open High');
  }
  function render(st){
    var bar = document.getElementById('docbar');
    if (!bar || !current) return;
    var k = key(current.pid, st.spec);
    var box = el('details', '', 'review'); box.id = 'review';
    box.open = k in openState ? openState[k] : st.blockers.length > 0;
    box.addEventListener('toggle', function(){ openState[k] = box.open; });
    var sum = el('summary', summaryText(st));
    if (st.blockers.length) sum.appendChild(el('span', 'blocks Implemented', 'revblock'));
    box.appendChild(sum);
    var row = el('div', '', 'revbar');
    var run = button(st.exists ? 'Run code review again' : 'Run code review', 'primary'); run.id = 'revrun';
    run.disabled = !st.has_command;
    run.title = st.has_command ? 'Sends /code-review ' + st.spec + ' to the chat' : 'This project has no .claude/commands/code-review.md';
    run.addEventListener('click', function(){ runReview(st); });
    row.appendChild(run);
    if (st.exists){
      var openBtn = button('Open REVIEW.md'); openBtn.addEventListener('click', function(){ if (window.DeskDoc) DeskDoc.open(st.review_path); });
      row.appendChild(openBtn);
    }
    var impl = button('Mark Implemented'); impl.id = 'revimpl';
    var done = /^implemented/i.test(st.spec_status);
    impl.disabled = !st.can_implement || done;
    impl.title = done ? 'Already Implemented' : (st.can_implement ? 'Sets the Status line in spec.md' :
      (st.exists ? 'Blocked by open High findings: ' + st.blockers.join(', ') : 'Needs a REVIEW.md first'));
    impl.addEventListener('click', function(){ markImplemented(st); });
    row.appendChild(impl);
    row.appendChild(el('span', 'Status: ' + (st.spec_status || 'none'), 'revstatus'));
    box.appendChild(row);
    if (st.exists && !st.findings.length) box.appendChild(el('p', 'REVIEW.md lists no findings the desk can read.', 'muted'));
    if (st.findings.length) box.appendChild(table(st));
    var old = document.getElementById('review');
    if (old) old.replaceWith(box); else bar.after(box);
  }
  function table(st){
    var wrap = el('div', '', 'revtable'), t = el('table'), head = el('tr');
    ['#', 'Severity', 'Finding', 'Status', ''].forEach(function(h){ head.appendChild(el('th', h)); });
    t.appendChild(head);
    st.findings.forEach(function(f){
      var tr = el('tr'); tr.dataset.finding = f.id; tr.dataset.severity = f.severity;
      tr.appendChild(el('td', f.id));
      tr.appendChild(el('td', f.severity, 'sev ' + f.severity.toLowerCase()));
      var text = el('td', f.text);
      if (f.evidence) text.appendChild(el('div', f.evidence, 'muted'));
      tr.appendChild(text);
      tr.appendChild(el('td', f.status || 'Open', 'fstatus'));
      var acts = el('td', '', 'acts');
      [['Accept', 'accept'], ['Waive', 'waive'], ['Fix', 'fix']].forEach(function(a){
        var b = button(a[0]); b.dataset.decision = a[1];
        b.setAttribute('aria-label', a[0] + ' ' + f.id);
        b.addEventListener('click', function(){ a[1] === 'waive' ? waiveForm(st, f, tr) : decide(st, f, a[1], ''); });
        acts.appendChild(b);
      });
      tr.appendChild(acts);
      t.appendChild(tr);
    });
    wrap.appendChild(t);
    return wrap;
  }
  function waiveForm(st, f, tr){
    var old = document.querySelector('#review .waive'); if (old) old.remove();
    var form = el('tr', '', 'waive'), td = el('td'); td.colSpan = 5;
    var input = el('input'); input.type = 'text'; input.id = 'waivereason';
    input.placeholder = 'Why is ' + f.id + ' acceptable as it is?'; input.setAttribute('aria-label', 'Reason to waive ' + f.id);
    var ok = button('Confirm waiver', 'primary'), no = button('Cancel');
    ok.addEventListener('click', function(){
      if (!input.value.trim()){ td.querySelectorAll('.err').forEach(function(x){ x.remove(); }); td.appendChild(el('div', 'A waiver needs a reason.', 'err')); input.focus(); return; }
      decide(st, f, 'waive', input.value.trim());
    });
    no.addEventListener('click', function(){ form.remove(); });
    input.addEventListener('keydown', function(e){ if (e.key === 'Enter') ok.click(); else if (e.key === 'Escape') form.remove(); });
    var line = el('div', '', 'wv'); line.appendChild(input); line.appendChild(ok); line.appendChild(no);
    td.appendChild(line); form.appendChild(td);
    tr.after(form); input.focus();
  }
  async function decide(st, f, decision, reason){
    try {
      await call('/api/review/decide', {project: current.pid, spec: st.spec, finding: f.id, decision: decision, reason: reason});
      await load();
    } catch (e){ note(e.message); }
  }
  async function runReview(st){
    waitingRun = {pid: current.pid, spec: st.spec};      // set first: the turn can end before the reply arrives
    try {
      await call('/api/review/run', {project: current.pid, spec: st.spec});
      note('');
    } catch (e){ waitingRun = null; note(e.message); }
  }
  async function markImplemented(st){
    try { await call('/api/review/implemented', {project: current.pid, spec: st.spec}); await load(); }
    catch (e){ note(e.message); }
  }
  new MutationObserver(onDocChange).observe(docPane, {childList: true});
  // REVIEW.md may change under a turn (Run, Fix) or outside the desk: re-read; after a Run, open it (R9).
  document.addEventListener('desk:event', function(ev){
    var m = ev.detail || {};
    if (m.type === 'turn_done' && waitingRun){
      var w = waitingRun; waitingRun = null;
      call('/api/review?project=' + encodeURIComponent(w.pid) + '&spec=' + encodeURIComponent(w.spec)).then(function(st){
        cache[key(w.pid, w.spec)] = st;
        if (st.exists && window.DeskDoc && sel.value === w.pid) DeskDoc.open(st.review_path); else load();
      }).catch(function(){});
    } else if (m.type === 'turn_done' || (m.type === 'files' && current && m.changes.some(function(c){ return c.path.indexOf(current.spec + '/') === 0; }))){
      load();
    }
  });
})();
