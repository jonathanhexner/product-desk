/* product-desk page: switcher, navigator, documents (R4-R6), chat and approvals (R8-R10). */
(function(){
  var sel = document.getElementById('proj'), nav = document.getElementById('nav'), msg = document.getElementById('msg');
  var docPane = document.getElementById('doc');
  var token = new URLSearchParams(location.search).get('t') || '';
  var current = {pid: '', path: '', shown: ''}, socket = null;
  var MD_LIBS = '<script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"><\/script>' +
    '<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"><\/script>';
  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  async function json(url, opts){
    var r = await fetch(url, opts);
    var body = await r.json().catch(function(){ return {}; });
    if (!r.ok) throw new Error(body.detail || ('request failed: ' + r.status));
    return body;
  }
  async function loadProjects(){
    var list = await json('/api/projects');
    sel.textContent = '';
    if (!list.length){ nav.textContent = ''; nav.appendChild(el('p', 'No project yet. Add a folder above.')); return; }
    list.forEach(function(p){
      var o = el('option', p.name + (p.pending ? ' - ' + p.pending + ' waiting' : ''));
      o.value = p.id; o.selected = p.selected; sel.appendChild(o);
    });
    loadNav(sel.value);
    connect(sel.value);
  }
  async function loadNav(pid){
    nav.textContent = '';
    try {
      var res = await json('/api/nav?project=' + encodeURIComponent(pid));
      res.sections.forEach(function(s){
        var box = el('section'); box.appendChild(el('h2', s.title));
        if (s.error){ box.appendChild(el('p', s.error, 'err')); }
        else if (!s.items.length){ box.appendChild(el('p', 'Nothing here.', 'err')); }
        else {
          var ul = el('ul');
          s.items.forEach(function(it){
            var li = el('li', '', it.path ? 'doc' : ''); li.title = it.path + (it.line ? ':' + it.line : '');
            if (it.path){
              li.tabIndex = 0; li.dataset.path = it.path;
              if (it.path === current.path) li.setAttribute('aria-current', 'true');
              li.addEventListener('click', function(){ openDoc(pid, it.path); });
              li.addEventListener('keydown', function(e){ if (e.key === 'Enter') openDoc(pid, it.path); });
            }
            li.appendChild(el('span', it.label));
            if (it.status) li.appendChild(el('span', it.status, 'st'));
            ul.appendChild(li);
          });
          box.appendChild(ul);
        }
        nav.appendChild(box);
      });
    } catch (e){ nav.appendChild(el('p', e.message, 'err')); }
  }
  // Document pane (R5): project files load in a sandboxed frame, so their scripts can't reach the desk.
  function frame(){
    var f = el('iframe'); f.id = 'frame'; f.title = 'Document';
    f.setAttribute('sandbox', 'allow-scripts allow-popups');
    return f;
  }
  function markdownPage(text){
    var data = JSON.stringify(text).replace(/</g, '\\u003c');
    return '<!doctype html><meta charset="utf-8"><style>body{font:15px/1.6 system-ui,sans-serif;max-width:920px;margin:24px auto;padding:0 16px;color:#1c1b19}' +
      'table{border-collapse:collapse;display:block;overflow-x:auto;max-width:100%}td,th{border:1px solid #ddd;padding:4px 8px}pre{background:#f5f4f0;padding:10px;overflow:auto}</style>' +
      MD_LIBS + '<div id="out"></div><script>var md=' + data + ';' +
      'document.getElementById("out").innerHTML = window.marked ? marked.parse(md) : "<pre>" + md.replace(/&/g,"&amp;").replace(/</g,"&lt;") + "</pre>";' +
      'document.querySelectorAll("code.language-mermaid").forEach(function(c){var d=document.createElement("div");d.className="mermaid";d.textContent=c.textContent;c.parentNode.replaceWith(d);});' +
      'if (window.mermaid){mermaid.initialize({startOnLoad:false});mermaid.run();}<\/script>';
  }
  function bar(path, note){
    var b = el('div'); b.id = 'docbar';
    b.appendChild(el('code', path));
    if (note) b.appendChild(el('span', note));
    return b;
  }
  async function openDoc(pid, path, flag){
    current = {pid: pid, path: path, shown: ''};
    nav.querySelectorAll('li.doc').forEach(function(li){
      if (li.dataset.path === path) li.setAttribute('aria-current', 'true'); else li.removeAttribute('aria-current');
    });
    var r = await fetch('/api/doc?project=' + encodeURIComponent(pid) + '&path=' + encodeURIComponent(path));
    var body = await r.json().catch(function(){ return {}; });
    if (current.path !== path) return;                 // another document was picked meanwhile
    docPane.textContent = '';
    if (flag) docPane.appendChild(el('div', flag, 'flag'));
    if (r.status === 409){ return askRender(pid, path, body); }
    if (!r.ok){ docPane.appendChild(bar(path)); docPane.appendChild(el('p', body.detail || ('failed: ' + r.status), 'err')); return; }
    current.shown = body.shown;
    docPane.appendChild(bar(path, body.rendered ? 'rendered just now' : (body.shown !== path ? 'showing ' + body.shown : '')));
    if (body.kind === 'html'){
      var f = frame(); f.src = '/doc/' + encodeURIComponent(pid) + '/' + body.shown.split('/').map(encodeURIComponent).join('/');
      docPane.appendChild(f);
    } else if (body.kind === 'markdown'){
      var m = frame(); m.srcdoc = markdownPage(body.text); docPane.appendChild(m);
    } else {
      docPane.appendChild(el('pre', body.text, 'text'));
    }
  }
  function askRender(pid, path, body){
    var box = el('div', '', 'ask');
    box.appendChild(el('b', "Run this project's render command?"));
    box.appendChild(el('p', 'desk.yaml asks the desk to run this to turn ' + path + ' into HTML. It runs without a shell, in the project folder. You are asked once per project, and again if the command changes.'));
    box.appendChild(el('code', body.command || ''));
    var yes = el('button', 'Allow for this project'); yes.type = 'button';
    yes.addEventListener('click', async function(){
      try { await json('/api/projects/' + encodeURIComponent(pid) + '/render-ok', {method:'POST'}); openDoc(pid, path); }
      catch (e){ box.appendChild(el('p', e.message, 'err')); }
    });
    box.appendChild(yes);
    docPane.appendChild(bar(path)); docPane.appendChild(box);
  }
  // File changes (R6) arrive on the project's socket; outside edits get a flag.
  function connect(pid){
    if (socket){ socket.onclose = null; socket.close(); }
    socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/' + encodeURIComponent(pid) + '?t=' + encodeURIComponent(token));
    socket.onmessage = function(ev){
      var m = JSON.parse(ev.data);
      if (m.type !== 'files'){ chatEvent(m); return; }
      loadNav(pid);
      var hit = m.changes.filter(function(c){ return c.path === current.path || c.path === current.shown; });
      if (hit.length && current.pid === pid){
        var outside = hit.filter(function(c){ return c.origin !== 'own'; })[0];
        var flag = outside ? (outside.path + (outside.origin === 'turn' ? ' changed during the turn' : ' changed outside this session') + ' at ' + new Date().toLocaleTimeString()) : '';
        openDoc(pid, current.path, flag);
      }
    };
    socket.onclose = function(e){
      if (e.code === 4403) msg.textContent = 'Live updates refused: open the desk from the link it printed.';
      else setTimeout(function(){ if (sel.value === pid) connect(pid); }, 2000);
    };
  }
  sel.addEventListener('change', async function(){
    try {
      await json('/api/projects/' + encodeURIComponent(sel.value) + '/select', {method:'POST'});
      current = {pid: '', path: '', shown: ''};
      docPane.textContent = ''; docPane.appendChild(el('p', 'Pick a document in the navigator.'));
      loadNav(sel.value); connect(sel.value);
    }
    catch (e){ msg.textContent = e.message; }
  });
  document.getElementById('add').addEventListener('click', async function(){
    var path = document.getElementById('newpath').value.trim();
    if (!path){ msg.textContent = 'Type a folder path first.'; return; }
    try {
      var p = await json('/api/projects', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({path: path})});
      await json('/api/projects/' + encodeURIComponent(p.id) + '/select', {method:'POST'});
      msg.textContent = ''; loadProjects();
    } catch (e){ msg.textContent = e.message; }
  });
  // Chat pane (R8-R11): streamed text, tool rows, approval cards, Stop, Retry.
  var log = document.getElementById('log'), cards = document.getElementById('cards');
  var promptBox = document.getElementById('prompt'), sendBtn = document.getElementById('send');
  var stopBtn = document.getElementById('stop'), stateChip = document.getElementById('state');
  var bubble = null, tools = {};
  function setState(s){
    stateChip.textContent = s === 'running' ? 'working' : (s === 'stopping' ? 'stopping' : 'ready');
    stateChip.className = 'chip ' + s;
    stopBtn.disabled = s !== 'running';
  }
  function scrollEnd(){ log.scrollTop = log.scrollHeight; }
  function line(text, cls){ var p = el('div', text, cls); log.appendChild(p); bubble = null; scrollEnd(); return p; }
  function clearChat(){ log.textContent = ''; cards.textContent = ''; bubble = null; tools = {}; setState('idle'); }
  function send(type, extra){
    if (!socket || socket.readyState !== 1){ line('Not connected yet; try again in a moment.', 'err'); return false; }
    var m = {type: type}; for (var k in extra) m[k] = extra[k];
    socket.send(JSON.stringify(m)); return true;
  }
  function card(m){
    if (document.getElementById('card-' + m.request_id)) return;
    var c = el('div', '', 'card'); c.id = 'card-' + m.request_id;
    var title = m.kind === 'question' ? 'Claude asks' : (m.kind === 'plan' ? "Claude's plan is ready" : 'Claude wants to use ' + m.tool_name);
    c.appendChild(el('b', title));
    if (m.target) c.appendChild(el('code', m.target));
    if (m.summary) c.appendChild(el('div', m.summary, 'muted'));
    if (m.reason) c.appendChild(el('div', 'Why it asks: ' + m.reason, 'muted'));
    if (m.plan) c.appendChild(el('pre', m.plan, 'plan'));
    var picks = [];
    (m.questions || []).forEach(function(q, qi){
      var box = el('fieldset'); box.appendChild(el('legend', q.question));
      (q.options || []).forEach(function(o){
        var lab = el('label'); var inp = el('input');
        inp.type = q.multiSelect ? 'checkbox' : 'radio'; inp.name = m.request_id + '-' + qi; inp.value = o.label;
        lab.appendChild(inp); lab.appendChild(document.createTextNode(o.label + (o.description ? ' - ' + o.description : '')));
        box.appendChild(lab);
      });
      picks.push({q: q.question, name: m.request_id + '-' + qi});
      c.appendChild(box);
    });
    var row = el('div', '', 'row');
    var yes = el('button', m.kind === 'question' ? 'Answer' : 'Approve', 'primary'); yes.type = 'button';
    var no = el('button', 'Deny'); no.type = 'button';
    yes.addEventListener('click', function(){
      var extra = {request_id: m.request_id};
      if (m.kind === 'question'){
        var answers = {}, missing = false;
        picks.forEach(function(p){
          var chosen = Array.prototype.map.call(c.querySelectorAll('input[name="' + p.name + '"]:checked'), function(i){ return i.value; });
          if (!chosen.length) missing = true;
          answers[p.q] = chosen.join(', ');
        });
        var oldNote = c.querySelector('.err'); if (oldNote) oldNote.remove();
        if (missing){ c.appendChild(el('div', 'Pick an option for each question.', 'err')); return; }
        extra.answers = answers;
      }
      send('approve', extra);
    });
    no.addEventListener('click', function(){ send('deny', {request_id: m.request_id}); });
    row.appendChild(yes); row.appendChild(no); c.appendChild(row);
    cards.appendChild(c);
    yes.focus();
  }
  function dropCard(id){ var c = document.getElementById('card-' + id); if (c) c.remove(); }
  function chatEvent(m){
    if (m.type === 'hello'){ clearChat(); setState(m.state || 'idle'); return; }
    if (m.type === 'turn_start'){ setState('running'); line(m.prompt, 'you'); return; }
    if (m.type === 'text'){
      if (!bubble){ bubble = el('div', '', 'claude'); log.appendChild(bubble); }
      bubble.textContent += m.text; scrollEnd(); return;
    }
    if (m.type === 'tool'){
      var row = tools[m.id];
      if (!row){
        row = el('div', '', 'tool'); tools[m.id] = row; log.appendChild(row); bubble = null;
        row.appendChild(el('span', '', 'dot'));
        row.appendChild(el('b', m.name || 'tool'));
        if (m.target) row.appendChild(el('code', m.target));
      }
      row.dataset.state = m.state;
      row.firstChild.textContent = m.state === 'running' ? 'running' : (m.state === 'failed' ? 'failed' : 'done');
      scrollEnd(); return;
    }
    if (m.type === 'approval'){ card(m); return; }
    if (m.type === 'approval_done' || m.type === 'answered'){ dropCard(m.request_id); return; }
    if (m.type === 'warning'){ line(m.message, 'flag'); return; }
    if (m.type === 'session'){ return; }
    if (m.type === 'turn_done'){
      cards.textContent = '';
      var bits = [m.stopped ? 'Stopped' : (m.is_error ? 'Failed' : 'Done')];
      if (m.error) bits.push(m.error);
      if (m.cost_usd != null) bits.push('$' + m.cost_usd.toFixed(2) + ' this turn (estimate)');
      if (m.context_pct != null) bits.push('context ~' + m.context_pct + '% (estimate)');
      line(bits.join(' - '), m.is_error ? 'err' : 'summary');
      setState('idle'); return;
    }
    if (m.type === 'error'){
      var e = line(m.message, 'err');
      if (m.retry){
        var r = el('button', 'Retry'); r.type = 'button';
        r.addEventListener('click', function(){ r.disabled = true; send('retry', {}); });
        e.appendChild(document.createTextNode(' ')); e.appendChild(r);
      }
      setState('idle');
    }
  }
  function submit(){
    var text = promptBox.value.trim();
    if (!text) return;
    if (send('prompt', {text: text})) promptBox.value = '';
  }
  sendBtn.addEventListener('click', submit);
  promptBox.addEventListener('keydown', function(e){ if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)){ e.preventDefault(); submit(); } });
  stopBtn.addEventListener('click', function(){ if (send('stop', {})) setState('stopping'); });
  loadProjects().catch(function(e){ msg.textContent = e.message; });
})();
