/* product-desk page: switcher, navigator, documents (R4-R6), chat and approvals (R8-R10), Ask from the page (spec-003). */
(function(){
  var sel = document.getElementById('proj'), nav = document.getElementById('nav'), msg = document.getElementById('msg');
  var docPane = document.getElementById('doc');
  var token = new URLSearchParams(location.search).get('t') || '';
  var current = {pid: '', path: '', shown: ''}, socket = null;
  var MD_LIBS = '<script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"><\/script>' +
    '<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"><\/script>';
  var askOn = false, askTarget = null, docFrame = null, askReady = false;
  // Ask picker + feedback buttons (spec-002), inlined into markdown pages; HTML gets them from the server.
  var bridge = Promise.all(['ask_bridge.js', 'feedback_bridge.js'].map(function(f){
    return fetch('/static/' + f).then(function(r){ return r.ok ? r.text() : ''; }).catch(function(){ return ''; });
  }));
  var ASK_MISSING = 'Ask mode is unavailable here: the picker script did not load (reload the page)';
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
    // The project in the link wins over the last one selected anywhere (the phone and the PC share the desk).
    var linked = (location.hash.match(/^#\/p\/([^/]+)/) || [])[1];
    if (linked && list.some(function(p){ return p.id === decodeURIComponent(linked); })) sel.value = decodeURIComponent(linked);
    loadNav(sel.value);
    connect(sel.value);
    if (!current.path) showHome(true);          // first load: the workspace draws its own first screen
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
            if (it.warning){ var w = el('span', /^stale/.test(it.warning) ? '⚠ stale' : /^unchecked/.test(it.warning) ? '○ unchecked' : '⚠ format', 'prdwarn'); w.title = it.warning; w.setAttribute('aria-label', it.warning); li.appendChild(w); }   // spec-002 R13
            ul.appendChild(li);
          });
          box.appendChild(ul);
        }
        nav.appendChild(box);
      });
    } catch (e){ nav.appendChild(el('p', e.message, 'err')); }
    if (window.DeskLayout) DeskLayout.decorateNav(pid, openDoc);     // W6: pinned items on top
  }
  // Document pane (R5): project files load in a sandboxed frame, so their scripts can't reach the desk.
  function frame(){
    var f = el('iframe'); f.id = 'frame'; f.title = 'Document';
    f.setAttribute('sandbox', 'allow-scripts allow-popups');
    f.addEventListener('load', sendMode);
    docFrame = f; askReady = false;
    return f;
  }
  function markdownPage(text, picker, highlight, startFit){
    var data = JSON.stringify(text).replace(/</g, '\\u003c');
    var marks = JSON.stringify(highlight || []).replace(/</g, '\\u003c');
    return '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{font:15px/1.6 system-ui,sans-serif;max-width:' + (startFit ? 'none;margin:8px' : '1180px;margin:24px auto') + ';padding:0 16px;color:#1c1b19}' +
      'table{border-collapse:collapse;display:block;overflow-x:auto;max-width:100%}td,th{border:1px solid #ddd;padding:4px 8px}pre{background:#f5f4f0;padding:10px;overflow:auto}' +
      '.mermaid{overflow:auto;-webkit-overflow-scrolling:touch;max-height:85vh;border:1px solid #eee;border-radius:8px;padding:6px;background:#fff}.zoombar{display:flex;gap:6px;align-items:center;margin:14px 0 4px;font-size:13px;color:#615c54}.zoombar button{font:inherit;font-size:13px;border:1px solid #ccc;border-radius:7px;background:#fff;padding:3px 10px;cursor:pointer}.mermaid .node.mark rect,.mermaid .node.mark polygon,.mermaid .node.mark circle,.mermaid .node.mark path{fill:#fbe9e1!important;stroke:#b4461f!important;stroke-width:2.5px!important}.zoom{display:block;margin:12px 0 4px;font:inherit;font-size:13px;border:1px solid #ccc;border-radius:8px;background:#fff;padding:4px 10px}</style>' +
      MD_LIBS + '<div id="out"></div><script>var md=' + data + ';' +
      'document.getElementById("out").innerHTML = window.marked ? marked.parse(md) : "<pre>" + md.replace(/&/g,"&amp;").replace(/</g,"&lt;") + "</pre>";' +
      'var seen={};document.querySelectorAll("#out h1,#out h2,#out h3,#out h4,#out h5,#out h6").forEach(function(h){if(h.id)return;' +
      'var b=h.textContent.replace(/\\s+/g," ").trim().toLowerCase().replace(/[^\\w\\- ]+/g,"").replace(/ /g,"-").slice(0,120)||"section",id=b,n=1;' +
      'while(seen[id]||document.getElementById(id)){id=b+"-"+n++;}seen[id]=1;h.id=id;});' +
      'document.querySelectorAll("code.language-mermaid").forEach(function(c){var d=document.createElement("div");d.className="mermaid";d.textContent=c.textContent;c.parentNode.replaceWith(d);});' +
      'if (window.mermaid){mermaid.initialize({startOnLoad:false});mermaid.run().then(function(){var marks=' + marks + ';' +
      // spec-009 R6: boxes this feature changes are marked in orange.
      'if(marks.length)document.querySelectorAll(".mermaid .node").forEach(function(n){var t=n.textContent.toLowerCase();if(marks.some(function(m){return t.indexOf(m.toLowerCase())>=0;}))n.classList.add("mark");});' +
      // spec-009: every diagram starts at a readable size (at least 80% of its natural size; scroll to pan) with Fit, -, 100%, +.
      'document.querySelectorAll(".mermaid svg").forEach(function(svg){var box=svg.parentNode,W=parseFloat(svg.style.maxWidth)||(svg.viewBox&&svg.viewBox.baseVal.width)||svg.getBoundingClientRect().width;' +
      'var bar=document.createElement("div");bar.className="zoombar";var label=document.createElement("span");' +
      'function fit(){return Math.min(1,(box.clientWidth-4)/W);}function set(z){z=Math.max(0.2,Math.min(3,z));svg.style.maxWidth="none";svg.style.width=Math.round(W*z)+"px";svg.style.height="auto";label.textContent=Math.round(z*100)+"%";svg.dataset.z=z;}' +
      '[["Fit",function(){set(fit());}],["−",function(){set(+svg.dataset.z/1.25);}],["100%",function(){set(1);}],["+",function(){set(+svg.dataset.z*1.25);}]].forEach(function(b){var e=document.createElement("button");e.type="button";e.textContent=b[0];e.onclick=b[1];bar.appendChild(e);});' +
      'bar.appendChild(label);box.before(bar);set(Math.max(fit(),0.8));});' +
      // spec-009: tell the page how tall this document is, so an embedded frame needs no inner scroll.
      'function tell(){parent.postMessage({deskFrameHeight:Math.ceil(document.body.getBoundingClientRect().height)+60},"*");}tell();setTimeout(tell,300);addEventListener("resize",tell);document.addEventListener("click",function(){setTimeout(tell,50);});});}<\/script>' +
      (picker ? '<script>' + picker.replace(/<\/(script)/gi, '<\\/$1') + '<\/script>' : '');
  }
  var ASK_NOTE = 'Ask mode on: click a heading, row or diagram box (Esc leaves)';
  function bar(path, note, pickable){
    var b = el('div'); b.id = 'docbar';
    if (pickable){
      var t = el('button', 'Ask', 'asktoggle'); t.type = 'button'; t.id = 'asktoggle';
      t.title = 'Ask mode: click any part of the document to ask about it or change it (Esc leaves)';
      t.setAttribute('aria-pressed', String(askOn));
      t.addEventListener('click', function(){ setAsk(!askOn); });
      b.appendChild(t);
    }
    b.appendChild(el('code', path));
    if (window.DeskLayout && current.pid) b.appendChild(DeskLayout.pinButton(current.pid, path));   // W6
    if (note) b.appendChild(el('span', note));
    if (pickable && askOn) b.appendChild(el('span', ASK_NOTE, 'asknote'));
    if (pickable === null) b.appendChild(el('span', ASK_MISSING, 'askwarn'));
    return b;
  }
  // Ask mode (spec-003): the frame's picker outlines and picks; the desk listens only to the frame it shows (R5).
  function sendMode(){
    if (docFrame && docFrame.contentWindow) docFrame.contentWindow.postMessage({deskAsk: 'mode', on: askOn}, '*');
  }
  function setAsk(on){
    askOn = !!on;
    var t = document.getElementById('asktoggle'), note = document.querySelector('#docbar .asknote');
    if (t) t.setAttribute('aria-pressed', String(askOn));
    if (askOn && t && !note) document.getElementById('docbar').appendChild(el('span', ASK_NOTE, 'asknote'));
    if (!askOn && note) note.remove();
    sendMode();
    if (askOn) setTimeout(checkAskReady, 2500);
  }
  // L3: a toggle that does nothing is worse than none; say so when the frame's picker never answered.
  function checkAskReady(){
    var b = document.getElementById('docbar');
    if (askOn && docFrame && !askReady && b && !b.querySelector('.askwarn')) b.appendChild(el('span', ASK_MISSING, 'askwarn'));
  }
  function setTarget(t){
    askTarget = t;
    var about = document.getElementById('about'), what = document.getElementById('aboutwhat');
    about.hidden = !t;
    document.getElementById('askbtn').hidden = !t;
    document.getElementById('editbtn').hidden = !t;
    sendBtn.classList.toggle('primary', !t);         // one main button at a time: Ask while a target is picked
    document.getElementById('askmsg').textContent = '';
    if (!t){ what.textContent = ''; promptBox.placeholder = defaultPlaceholder; return; }
    var bits = [t.file];
    if (t.heading) bits.push(t.heading);
    bits.push(t.kind + (t.label ? ' "' + t.label + '"' : ''));
    what.textContent = bits.join(' \u203a ');
    document.getElementById('aboutquote').textContent = t.text;     // exactly what the agent gets (up to 200 characters)
    promptBox.placeholder = 'Your question or the change you want (Ctrl+Enter asks)';
    promptBox.focus();
  }
  window.addEventListener('message', function(ev){
    if (!docFrame || ev.source !== docFrame.contentWindow || !ev.data) return;
    if (ev.data.deskAsk === 'ready'){
      askReady = true; sendMode();
      var w = document.querySelector('#docbar .askwarn'); if (w) w.remove();
    }
    else if (ev.data.deskAsk === 'esc') setAsk(false);
    else if (ev.data.deskAsk === 'pick' && askOn && ev.data.target){
      var t = ev.data.target, s = function(v, n){ return String(v || '').slice(0, n); };
      setTarget({file: current.shown, heading: s(t.heading, 120), anchor: s(t.anchor, 120), kind: s(t.kind, 40) || 'element',
                 text: s(t.text, 200), label: s(t.label, 120)});
    }
  });
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && askOn) setAsk(false); });
  window.DeskAsk = {state: function(){ return {target: askTarget, doc: current}; }};   // read by personas.js (spec-002)
  // Home screen (spec-004): shown in the document pane whenever no document is open.
  var homeBtn = document.getElementById('homebtn');
  function showHome(first){
    if (window.DeskFeature) DeskFeature.close();
    current = {pid: sel.value, path: '', shown: ''}; docFrame = null; askReady = false;
    nav.querySelectorAll('li.doc[aria-current]').forEach(function(li){ li.removeAttribute('aria-current'); });
    if (homeBtn) homeBtn.setAttribute('aria-pressed', 'true');
    if (window.DeskWorkspace && sel.value){ DeskWorkspace.home(sel.value, first === true); return; }    // spec-009 timeline
    if (first === true && document.querySelector('script[src$="workspace.js"]')) return;   // it draws the first screen when it loads
    if (window.DeskHome && sel.value){ DeskHome.show(sel.value); return; }
    docPane.textContent = ''; docPane.appendChild(el('p', 'Pick a document in the navigator.'));
  }
  if (homeBtn) homeBtn.addEventListener('click', function(){ if (askOn) setAsk(false); showHome(); });
  async function openDoc(pid, path, flag){
    current = {pid: pid, path: path, shown: ''};
    if (window.DeskHome) DeskHome.hide();
    if (homeBtn) homeBtn.setAttribute('aria-pressed', 'false');
    docFrame = null;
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
    var parts = body.kind === 'markdown' ? await bridge : ['', ''];
    var picker = parts.join('\n');
    if (current.path !== path) return;
    // No Ask toggle on a markdown page whose picker didn't load; null makes the bar say why (L3).
    var pickable = body.kind === 'text' ? false : (body.kind === 'markdown' && !parts[0] ? null : true);
    docPane.appendChild(bar(path, body.rendered ? 'rendered just now' : (body.shown !== path ? 'showing ' + body.shown : ''), pickable));
    if (body.kind === 'html'){
      var f = frame(); f.src = '/doc/' + encodeURIComponent(pid) + '/' + body.shown.split('/').map(encodeURIComponent).join('/');
      docPane.appendChild(f);
    } else if (body.kind === 'markdown'){
      var m = frame(); m.srcdoc = markdownPage(body.text, picker); docPane.appendChild(m);
    } else {
      docPane.appendChild(el('pre', body.text, 'text'));
    }
    document.dispatchEvent(new CustomEvent('desk:doc', {detail: {pid: pid, path: path, shown: body.shown, kind: body.kind}}));   // feedback.js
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
    if (window.DeskLayout) DeskLayout.setProject(pid);                 // W6: this project's roles
    if (socket){ socket.onclose = null; socket.close(); }
    socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/' + encodeURIComponent(pid) + '?t=' + encodeURIComponent(token));
    socket.pid = pid;
    socket.onmessage = function(ev){
      var m = JSON.parse(ev.data);
      document.dispatchEvent(new CustomEvent('desk:event', {detail: m}));   // for sessions.js and other add-ons
      if (m.type !== 'files'){ chatEvent(m); return; }
      loadNav(pid);
      if (!current.path && window.DeskHome) DeskHome.refresh();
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
  // W6: a new role reopens the document, so a brief shows that role's tab.
  document.addEventListener('desk:role', function(){ if (current.pid && current.path) openDoc(current.pid, current.path); });
  async function switchProject(pid, home){
    sel.value = pid;
    await json('/api/projects/' + encodeURIComponent(pid) + '/select', {method:'POST'});
    current = {pid: '', path: '', shown: ''}; docFrame = null; setTarget(null);
    loadNav(pid); connect(pid);
    if (home !== false) showHome();
  }
  sel.addEventListener('change', function(){ switchProject(sel.value).catch(function(e){ msg.textContent = e.message; }); });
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
  var credential = 'none', bubble = null, tools = {}, defaultPlaceholder = promptBox.placeholder;
  var lastState = 'idle';
  function setState(s){
    lastState = s;
    var waits = s === 'running' && cards && cards.querySelector('.card');      // an approval waits: say so
    stateChip.textContent = waits ? 'waiting for you' : (s === 'running' ? 'working' : (s === 'stopping' ? 'stopping' : 'ready'));
    stateChip.className = 'chip ' + s;
    stopBtn.disabled = s !== 'running';
  }
  function scrollEnd(){ log.scrollTop = log.scrollHeight; }
  function line(text, cls){ var p = el('div', text, cls); log.appendChild(p); bubble = null; scrollEnd(); return p; }
  // spec-011: Claude's replies as formatted text. Built from DOM nodes with textContent (never innerHTML),
  // so HTML in a reply shows as text and nothing in it runs.
  var MD_INLINE = /(`+)([^`]+?)\1|\*\*([^*\n]+?)\*\*|\*([^*\s](?:[^*\n]*?[^*\s])?)\*|\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\)|(https?:\/\/[^\s<>()]*[^\s<>().,;:!?'"])/g;
  function mdLink(parent, text, href){
    var a = el('a', text); a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer'; parent.appendChild(a);
  }
  function mdInline(parent, s){
    var at = 0, m, re = new RegExp(MD_INLINE.source, "g");     // its own copy: bold and italic recurse
    while ((m = re.exec(s))){
      if (m.index > at) parent.appendChild(document.createTextNode(s.slice(at, m.index)));
      if (m[2] != null) parent.appendChild(el('code', m[2]));
      else if (m[3] != null){ var b = el('strong'); mdInline(b, m[3]); parent.appendChild(b); }
      else if (m[4] != null){ var i = el('em'); mdInline(i, m[4]); parent.appendChild(i); }
      else if (m[5] != null) mdLink(parent, m[5], m[6]);
      else mdLink(parent, m[7], m[7]);
      at = re.lastIndex;
    }
    if (at < s.length) parent.appendChild(document.createTextNode(s.slice(at)));
  }
  function mdLines(parent, lines){                  // lines of one paragraph keep their breaks
    lines.forEach(function(t, k){ if (k) parent.appendChild(el('br')); mdInline(parent, t); });
  }
  function mdCells(row){ return row.trim().replace(/^\||\|$/g, '').split('|').map(function(c){ return c.trim(); }); }
  function mdRender(box, text){
    box.textContent = '';
    var lines = text.replace(/\r\n?/g, '\n').split('\n'), n = 0, para = [];
    function flush(){ if (para.length){ var p = el('p'); mdLines(p, para); box.appendChild(p); para = []; } }
    while (n < lines.length){
      var ln = lines[n], m;
      if ((m = /^\s*(```|~~~)/.exec(ln))){         // a code block; still open while the reply streams in
        flush(); var code = [], fence = m[1]; n++;
        while (n < lines.length && lines[n].trim().indexOf(fence) !== 0){ code.push(lines[n]); n++; }
        n++; var pre = el('pre'); pre.appendChild(el('code', code.join('\n'))); box.appendChild(pre); continue;
      }
      if (!ln.trim()){ flush(); n++; continue; }
      if ((m = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/.exec(ln))){
        flush(); var h = el('p', '', 'md-h md-h' + m[1].length); mdInline(h, m[2]); box.appendChild(h); n++; continue;
      }
      if (/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(ln)){ flush(); box.appendChild(el('hr')); n++; continue; }
      if (/^\s*\|.*\|\s*$/.test(ln) && n + 1 < lines.length && /^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$/.test(lines[n + 1])){
        flush(); var wrap = el('div', '', 'md-table'), tbl = el('table'), tr = el('tr');
        mdCells(ln).forEach(function(c){ var th = el('th'); mdInline(th, c); tr.appendChild(th); });
        tbl.appendChild(tr); n += 2;
        while (n < lines.length && /^\s*\|/.test(lines[n])){
          tr = el('tr'); mdCells(lines[n]).forEach(function(c){ var td = el('td'); mdInline(td, c); tr.appendChild(td); });
          tbl.appendChild(tr); n++;
        }
        wrap.appendChild(tbl); box.appendChild(wrap); continue;
      }
      if (/^\s*>/.test(ln)){
        flush(); var quote = [];
        while (n < lines.length && /^\s*>/.test(lines[n])){ quote.push(lines[n].replace(/^\s*>\s?/, '')); n++; }
        var bq = el('blockquote'); mdRender(bq, quote.join('\n')); box.appendChild(bq); continue;
      }
      var LIST = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/;
      if ((m = LIST.exec(ln))){
        flush(); var ordered = /\d/.test(m[2]), list = el(ordered ? 'ol' : 'ul'), li = null, base = m[1].length;
        if (ordered && parseInt(m[2], 10) !== 1) list.start = parseInt(m[2], 10);
        while (n < lines.length){
          var lm = LIST.exec(lines[n]);
          if (lm && lm[1].length <= base + 1 && /\d/.test(lm[2]) === ordered){
            li = el('li'); mdInline(li, lm[3]); list.appendChild(li); n++;
          } else if (lm && lm[1].length > base + 1 && li){            // one level of nesting
            var sub = li.lastChild && /^(UL|OL)$/.test(li.lastChild.nodeName) ? li.lastChild : null;
            if (!sub){ sub = el(/\d/.test(lm[2]) ? 'ol' : 'ul'); li.appendChild(sub); }
            var sli = el('li'); mdInline(sli, lm[3]); sub.appendChild(sli); n++;
          } else if (!lm && lines[n].trim() && /^\s+/.test(lines[n]) && li){   // an item's next line
            li.appendChild(el('br')); mdInline(li, lines[n].trim()); n++;
          } else break;
        }
        box.appendChild(list); continue;
      }
      para.push(ln); n++;
    }
    flush();
  }
  function reply(text){ var b = el('div', '', 'claude'); b.md = text; mdRender(b, text); log.appendChild(b); bubble = null; scrollEnd(); return b; }
  function clearChat(){ log.textContent = ''; cards.textContent = ''; bubble = null; tools = {}; setState('idle'); }
  function send(type, extra){
    if (!socket || socket.readyState !== 1){ line('Not connected yet; try again in a moment.', 'err'); return false; }
    var m = {type: type}; for (var k in extra) m[k] = extra[k];
    socket.send(JSON.stringify(m)); return true;
  }
  function card(m){
    if (document.getElementById('card-' + m.request_id)) return;
    var c = el('div', '', 'card'); c.id = 'card-' + m.request_id;
    var shell = m.tool_name === 'Bash' || m.tool_name === 'PowerShell';
    var title = m.kind === 'question' ? 'Claude asks' : (m.kind === 'plan' ? "Claude's plan is ready" : (shell ? 'Claude wants to run a command' : 'Claude wants to use ' + m.tool_name));
    c.appendChild(el('b', title));
    if (shell && m.summary){                        // spec-010: the plain sentence first, the command one tap away
      c.appendChild(el('div', m.summary, 'card-what'));
      if (m.target){ var more = el('details'); more.appendChild(el('summary', 'Show command')); more.appendChild(el('code', m.target)); c.appendChild(more); }
    } else {
      if (m.target) c.appendChild(el('code', m.target));
      if (m.summary) c.appendChild(el('div', m.summary, 'muted'));
    }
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
    cards.appendChild(c); setState(lastState);
    yes.focus();
  }
  function dropCard(id){ var c = document.getElementById('card-' + id); if (c) c.remove(); setState(lastState); }
  function chatEvent(m){
    if (m.type === 'hello'){ clearChat(); setState(m.state || 'idle'); return; }
    if (m.type === 'turn_start'){ setState('running'); line(m.prompt, 'you'); return; }
    if (m.type === 'text'){
      if (!bubble){ bubble = el('div', '', 'claude'); bubble.md = ''; log.appendChild(bubble); }
      bubble.md += m.text; mdRender(bubble, bubble.md); scrollEnd(); return;   // whole reply again: a mark may span chunks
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
    if (m.type === 'session'){ credential = m.credential || 'none'; return; }   // spec-012: who pays for turns
    if (m.type === 'session_switched'){                 // R12: a saved session continues, or a new one starts
      clearChat();
      (m.history || []).forEach(function(h){ if (h.role === 'user') line(h.text, 'you'); else reply(h.text); });
      if (m.note) line(m.note, 'summary');
      return;
    }
    if (m.type === 'turn_done'){
      cards.textContent = '';
      var bits = [m.stopped ? 'Stopped' : (m.is_error ? 'Failed' : 'Done')];
      if (m.error) bits.push(m.error);
      if (m.cost_usd != null) bits.push(credential === 'none'
        ? 'on your subscription, no charge (~$' + m.cost_usd.toFixed(2) + ' at API prices)'
        : '$' + m.cost_usd.toFixed(2) + ' this turn, billed to ' + credential);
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
    var about = window.DeskWorkspace ? DeskWorkspace.about() : '';      // spec-009 R8: a feature chat
    if (lastState === 'running'){                   // spec-010: never drop the owner's words
      line('Claude is still working. Your message stays in the box: send it when Claude is ready, or press Stop first.', 'muted');
      return;
    }
    if (send('prompt', about ? {text: text, about: about} : {text: text})) promptBox.value = '';
  }
  // Ask / Edit about the picked target (R6, R7): the server builds the prompt; a pick alone never sends (R5).
  function askAbout(mode){
    var words = promptBox.value.trim();
    if (!askTarget) return;
    if (!words){ promptBox.focus(); document.getElementById('askmsg').textContent = mode === 'edit' ? 'Type the change you want first.' : 'Type your question first.'; return; }
    if (send('ask', {mode: mode, words: words, target: askTarget})){ promptBox.value = ''; setTarget(null); }
  }
  sendBtn.addEventListener('click', submit);
  document.getElementById('askbtn').addEventListener('click', function(){ askAbout('ask'); });
  document.getElementById('editbtn').addEventListener('click', function(){ askAbout('edit'); });
  document.getElementById('aboutclear').addEventListener('click', function(){ setTarget(null); });
  promptBox.addEventListener('keydown', function(e){
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)){ e.preventDefault(); if (askTarget) askAbout('ask'); else submit(); }
  });
  stopBtn.addEventListener('click', function(){ if (send('stop', {})) setState('stopping'); });
  /** A document inside another page (spec-009 feature tabs): no Ask bar, no navigator highlight. */
  async function embed(pid, path, into, highlight, diagramOnly){
    var body = await json('/api/doc?project=' + encodeURIComponent(pid) + '&path=' + encodeURIComponent(path));
    if (diagramOnly && body.kind === 'markdown'){                 // the brief's key chart: the first diagram alone
      var m = /```mermaid[\s\S]*?```/.exec(body.text);
      if (m) body.text = m[0];
    }
    var f = el('iframe', '', 'embedded'); f.title = path; f.setAttribute('sandbox', 'allow-scripts allow-popups');
    if (body.kind === 'html') f.src = '/doc/' + encodeURIComponent(pid) + '/' + body.shown.split('/').map(encodeURIComponent).join('/');
    else if (body.kind === 'markdown') f.srcdoc = markdownPage(body.text, '', highlight, !!diagramOnly);
    else { into.appendChild(el('pre', body.text, 'text')); return; }
    into.appendChild(f);
  }
  // spec-012: draw a markdown snippet (one spec diagram) in a frame, the same way as a key chart.
  function embedText(text, into, title){
    var f = el('iframe', '', 'embedded'); f.title = title || 'diagram'; f.setAttribute('sandbox', 'allow-scripts allow-popups');
    f.srcdoc = markdownPage(text, '', [], true); into.appendChild(f); return f;
  }
  window.addEventListener('message', function(e){                // embedded frames say how tall they are
    var h = e.data && e.data.deskFrameHeight;
    if (!h) return;
    document.querySelectorAll('iframe.embedded').forEach(function(f){
      if (f.contentWindow === e.source) f.style.height = Math.min(Math.max(h + 8, 160), window.innerHeight * 1.6) + 'px';
    });
  });
  // spec-010: send a first message once the project's socket is open (a new app's idea).
  // Wait for THIS project's socket: right after a switch the old project's socket may still be open.
  window.DeskChat = {send: function(text, pid){
    var tries = 0;
    (function attempt(){
      if (socket && socket.readyState === 1 && (!pid || socket.pid === pid)){ send('prompt', {text: text}); return; }
      if (++tries < 60) setTimeout(attempt, 250); else line('Not connected; send the idea again from the chat box.', 'err');
    })();
  }};
  window.DeskDoc = {open: function(path){ if (sel.value) openDoc(sel.value, path); }, home: showHome,   // review.js (spec-002)
    openIn: openDoc, embed: embed, embedText: embedText, switchProject: switchProject, project: function(){ return sel.value; },
    reloadProjects: async function(){                   // spec-010: a new app joins the switcher without a reconnect
      var keep = sel.value, list = await json('/api/projects');
      sel.textContent = '';
      list.forEach(function(p){ var o = el('option', p.name); o.value = p.id; sel.appendChild(o); });
      sel.value = keep;
    }};
  loadProjects().catch(function(e){ msg.textContent = e.message; });
})();
