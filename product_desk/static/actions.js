/* One-click actions (spec-001 R13): buttons from desk.yaml `actions:`; `{input}` asks for text and
   `needs_approval` asks for a yes on the page before the prompt goes to the chat. The turn itself
   shows up in the chat through the project's socket, like any typed prompt. */
(function(){
  var box = document.getElementById('actions'), sel = document.getElementById('proj');
  if (!box || !sel) return;
  var loaded = '', panel = null;
  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  function closePanel(){ if (panel){ panel.remove(); panel = null; } }
  async function load(){
    var pid = sel.value;
    if (!pid || pid === loaded) return;
    loaded = pid; closePanel(); box.textContent = '';
    try {
      var r = await fetch('/api/actions?project=' + encodeURIComponent(pid));
      var list = await r.json();
      if (pid !== sel.value) return;
      if (!r.ok) throw new Error(list.detail || ('actions failed: ' + r.status));
      var bar = el('div', '', 'actbar');
      list.forEach(function(a){
        var b = el('button', a.label + (a.needs_approval ? ' …' : ''), 'action'); b.type = 'button';
        b.dataset.id = a.id; b.title = a.prompt + (a.needs_approval ? ' (asks first)' : '');
        b.addEventListener('click', function(){ open(pid, a); });
        bar.appendChild(b);
      });
      if (list.length) box.appendChild(bar);
    } catch (e){ box.appendChild(el('div', e.message, 'err')); }
  }
  function open(pid, a){
    closePanel();
    if (!a.needs_input && !a.needs_approval){ run(pid, a, '', false, null); return; }
    panel = el('div', '', 'actpanel'); panel.setAttribute('role', 'group'); panel.setAttribute('aria-label', a.label);
    panel.appendChild(el('b', a.label));
    var input = null;
    if (a.needs_input){
      input = el('input'); input.type = 'text'; input.id = 'actinput';
      input.placeholder = 'Text for "' + a.label + '"'; input.setAttribute('aria-label', 'Text for ' + a.label);
      panel.appendChild(input);
    }
    if (a.needs_approval) panel.appendChild(el('div', 'This action asks before it runs. Claude will get: ' + a.prompt, 'muted'));
    var row = el('div', '', 'row');
    var go = el('button', a.needs_approval ? 'Yes, send' : 'Send', 'primary'); go.type = 'button';
    var no = el('button', 'Cancel'); no.type = 'button';
    go.addEventListener('click', function(){
      var text = input ? input.value.trim() : '';
      if (input && !text){ note(panel, 'Type the text it needs first.'); input.focus(); return; }
      run(pid, a, text, a.needs_approval, panel);
    });
    no.addEventListener('click', closePanel);
    if (input) input.addEventListener('keydown', function(e){ if (e.key === 'Enter'){ e.preventDefault(); go.click(); } else if (e.key === 'Escape') closePanel(); });
    row.appendChild(go); row.appendChild(no); panel.appendChild(row);
    box.appendChild(panel);
    (input || go).focus();
  }
  function note(where, text){
    var old = where.querySelector('.err'); if (old) old.remove();
    where.appendChild(el('div', text, 'err'));
  }
  async function run(pid, a, text, confirmed, where){
    try {
      var r = await fetch('/api/actions/' + encodeURIComponent(a.id), {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({project: pid, label: a.label, input: text, confirmed: confirmed})});
      var body = await r.json().catch(function(){ return {}; });
      if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : ('action failed: ' + r.status));
      closePanel();
      var old = box.querySelector(':scope > .err'); if (old) old.remove();
    } catch (e){ note(where || box, e.message); }
  }
  sel.addEventListener('change', load);
  new MutationObserver(load).observe(sel, {childList: true});
  load();
})();
