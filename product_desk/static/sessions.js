/* product-desk session list (spec-001 R12): pick a saved session to continue it, or start a new one.
   Listens to the project socket through desk.js's `desk:event`; talks to /api/sessions. */
(function(){
  var box = document.getElementById('sessions'), msg = document.getElementById('msg');
  if (!box) return;
  var pid = '', busy = false, loading = 0;
  function when(iso){
    var d = new Date(iso);
    if (isNaN(d)) return '';
    return d.toLocaleDateString(undefined, {month: 'short', day: 'numeric'}) + ' ' +
      d.toLocaleTimeString(undefined, {hour: '2-digit', minute: '2-digit'});
  }
  function option(value, text, title){
    var o = document.createElement('option'); o.value = value; o.textContent = text; if (title) o.title = title;
    return o;
  }
  async function load(){
    if (!pid) return;
    var mine = ++loading, forPid = pid;
    try {
      var r = await fetch('/api/sessions?project=' + encodeURIComponent(forPid));
      var body = await r.json().catch(function(){ return {}; });
      if (mine !== loading || forPid !== pid) return;  // a newer load or another project won
      if (!r.ok) throw new Error(body.detail || ('sessions: ' + r.status));
      box.textContent = '';
      box.appendChild(option('', 'New conversation'));
      (body.sessions || []).forEach(function(s){
        box.appendChild(option(s.id, s.title + ' · ' + when(s.updated), s.title + ' (started ' + when(s.started) + ')'));
      });
      box.value = body.current && box.querySelector('option[value="' + CSS.escape(body.current) + '"]') ? body.current : '';
      busy = body.state && body.state !== 'idle';
      box.disabled = busy;
    } catch (e){ msg.textContent = e.message; }
  }
  box.addEventListener('change', async function(){
    var sid = box.value, url = '/api/projects/' + encodeURIComponent(pid) + '/sessions/' + (sid ? encodeURIComponent(sid) + '/resume' : 'new');
    box.disabled = true;
    try {
      var r = await fetch(url, {method: 'POST'});
      var body = await r.json().catch(function(){ return {}; });
      if (!r.ok) throw new Error(body.detail || ('request failed: ' + r.status));
      msg.textContent = '';
    } catch (e){ msg.textContent = e.message; }
    load();
  });
  document.addEventListener('desk:event', function(ev){
    var m = ev.detail || {};
    if (m.type === 'hello'){ pid = m.project || ''; load(); }
    else if (m.type === 'session' || m.type === 'session_switched'){ load(); }
    else if (m.type === 'turn_start'){ busy = true; box.disabled = true; }
    else if (m.type === 'turn_done' || m.type === 'error'){ busy = false; box.disabled = false; }
  });
})();
