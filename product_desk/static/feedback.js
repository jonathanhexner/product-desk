/* Feedback on the open document (spec-002 R5, R6): the frame's Like / Dislike / Question buttons pick a section,
   this page asks for an optional note and saves it to feedback.md next to the document; the list under the
   document bar shows this document's entries, each with Remove. desk.js announces each opened document
   with a `desk:doc` event. */
(function(){
  var cur = null, entries = [], pick = null;
  var KINDS = {like: 'Like', dislike: 'Dislike', question: 'Question'};
  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  function frameWin(){ var f = document.getElementById('frame'); return f && f.contentWindow; }
  function anchorOf(e){ var i = e.target.indexOf('#'); return i >= 0 ? e.target.slice(i + 1) : ''; }
  function q(pid, path){ return 'project=' + encodeURIComponent(pid) + '&path=' + encodeURIComponent(path); }
  async function call(url, opts){
    var r = await fetch(url, opts), body = await r.json().catch(function(){ return {}; });
    if (!r.ok) throw new Error(body.detail || ('feedback failed: ' + r.status));
    return body;
  }
  function tellFrame(){
    var w = frameWin();
    if (w) w.postMessage({deskFeedback: 'entries', entries: entries.map(function(e){ return {anchor: anchorOf(e), kind: e.kind}; })}, '*');
  }
  function say(text){ var m = document.getElementById('fbmsg'); if (m) m.textContent = text || ''; }
  function panel(){
    var p = el('div'); p.id = 'fbpanel';
    var c = el('div', '', 'fbcompose'); c.id = 'fbcompose'; c.hidden = true;
    c.appendChild(el('b', '', 'fbwhat')).id = 'fbwhat';
    var note = el('input'); note.id = 'fbnote'; note.maxLength = 500; note.setAttribute('aria-label', 'Note (optional)');
    note.addEventListener('keydown', function(e){
      if (e.key === 'Enter'){ e.preventDefault(); save(); }
      else if (e.key === 'Escape'){ e.preventDefault(); compose(null); }
    });
    var ok = el('button', 'Save', 'primary'); ok.type = 'button'; ok.id = 'fbsave'; ok.addEventListener('click', save);
    var no = el('button', 'Cancel'); no.type = 'button'; no.id = 'fbcancel'; no.addEventListener('click', function(){ compose(null); });
    c.appendChild(note); c.appendChild(ok); c.appendChild(no);
    p.appendChild(c);
    var d = el('details'); d.id = 'fblist';
    d.appendChild(el('summary', 'Feedback')); d.appendChild(el('ul'));
    p.appendChild(d);
    var m = el('div', '', 'err'); m.id = 'fbmsg'; m.setAttribute('role', 'status'); p.appendChild(m);
    return p;
  }
  function render(file){
    var d = document.getElementById('fblist');
    if (!d) return;
    d.querySelector('summary').textContent = 'Feedback (' + entries.length + ')' + (file ? ' - ' + file : '');
    var ul = d.querySelector('ul'); ul.textContent = '';
    if (!entries.length) ul.appendChild(el('li', 'None yet: use Like / Dislike / Question under each section.', 'fbnone'));
    entries.forEach(function(e){
      var li = el('li', '', 'fbitem'); li.dataset.id = e.id;
      li.appendChild(el('span', KINDS[e.kind] || e.kind, 'fbkind ' + e.kind));
      var body = el('span', '', 'fbbody');
      body.appendChild(el('b', e.heading || anchorOf(e) || 'whole document'));
      if (e.text) body.appendChild(el('span', ' - ' + e.text));
      body.appendChild(el('span', ' (' + e.date + (e.status && e.status !== 'open' ? ', ' + e.status : '') + ')', 'fbdate'));
      li.appendChild(body);
      var rm = el('button', 'Remove', 'fbremove'); rm.type = 'button';
      rm.setAttribute('aria-label', 'Remove this feedback');
      rm.addEventListener('click', function(){ remove(e.id); });
      li.appendChild(rm);
      ul.appendChild(li);
    });
  }
  function apply(res, doc){
    if (!cur || doc !== cur) return;                 // another document opened meanwhile
    entries = res.entries || []; render(res.file); tellFrame();
  }
  async function load(){
    var doc = cur;
    try { apply(await call('/api/feedback?' + q(doc.pid, doc.shown)), doc); }
    catch (e){ say(e.message); }
  }
  function compose(p){
    pick = p;
    var c = document.getElementById('fbcompose');
    if (!c) return;
    c.hidden = !p; say('');
    if (!p) return;
    document.getElementById('fbwhat').textContent = KINDS[p.kind] + ' on ' + (p.heading || 'this part');
    var note = document.getElementById('fbnote');
    note.value = '';
    note.placeholder = p.kind === 'question' ? 'Your question (optional; Enter saves)' : 'Note (optional; Enter saves)';
    note.focus();
  }
  async function save(){
    if (!pick || !cur) return;
    var doc = cur, body = {project: doc.pid, path: doc.shown, kind: pick.kind, anchor: pick.anchor, heading: pick.heading,
                           text: document.getElementById('fbnote').value};
    try {
      var res = await call('/api/feedback', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      compose(null); apply(res, doc);
    } catch (e){ say(e.message); }
  }
  async function remove(id){
    var doc = cur;
    try { apply(await call('/api/feedback/' + encodeURIComponent(id) + '?' + q(doc.pid, doc.shown), {method: 'DELETE'}), doc); }
    catch (e){ say(e.message); }
  }
  document.addEventListener('desk:doc', function(ev){
    var d = ev.detail || {};
    cur = null; entries = []; pick = null;
    if (!d.pid || !d.shown || d.kind === 'text' || /(^|\/)feedback\.(md|html)$/i.test(d.shown)) return;
    cur = {pid: d.pid, shown: d.shown};
    var bar = document.getElementById('docbar');
    if (!bar) return;
    bar.parentNode.insertBefore(panel(), bar.nextSibling);
    render(''); load();
  });
  window.addEventListener('message', function(ev){
    var w = frameWin();
    if (!cur || !w || ev.source !== w || !ev.data || !ev.data.deskFeedback) return;
    if (ev.data.deskFeedback === 'ready') tellFrame();
    else if (ev.data.deskFeedback === 'pick' && KINDS[ev.data.kind] && ev.data.target){
      var t = ev.data.target;
      compose({kind: ev.data.kind, anchor: String(t.anchor || '').slice(0, 120), heading: String(t.heading || '').slice(0, 120)});
    }
  });
})();
