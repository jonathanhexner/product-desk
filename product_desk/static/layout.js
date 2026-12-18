/* product-desk layouts and roles (W6, R14): show / hide the navigator, open / close the chat panel,
   pane widths, the role picker and pinned documents; all saved through PUT /api/prefs.
   The chat is never hidden by a role: it is an open / close panel in every layout (owner, 2026-12-18).
   desk.js calls DeskLayout.setProject, .decorateNav and .pinButton, and reopens the document on 'desk:role'. */
(function(){
  var header = document.querySelector('header'), main = document.querySelector('main');
  var navEl = document.getElementById('nav'), chatEl = document.getElementById('chat');
  var msg = document.getElementById('msg');
  var state = {layout: {}, role: null, pinned: {}}, roles = {}, pid = '', navHook = null;
  var LIMITS = {nav: [160, 900], chat: [240, 1200]};

  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  function shown(key){ return state.layout[key] !== false; }          // panes are shown unless turned off
  async function save(change){
    try {
      var r = await fetch('/api/prefs', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(change)});
      var body = await r.json().catch(function(){ return {}; });
      if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'could not save the layout');
      state = body;
    } catch (e){ msg.textContent = e.message; }
  }

  // Header controls: role picker, navigator toggle, chat open / close.
  var bar = el('span', '', 'layoutbar');
  var roleLabel = el('label', 'Role'); roleLabel.htmlFor = 'role';
  var roleSel = el('select'); roleSel.id = 'role'; roleSel.title = 'Briefs open at this role\'s tab';
  var navBtn = el('button', 'Navigator', 'paneToggle'); navBtn.type = 'button'; navBtn.id = 'navtoggle';
  navBtn.title = 'Show or hide the navigator';
  var chatBtn = el('button', '', 'paneToggle'); chatBtn.type = 'button'; chatBtn.id = 'chattoggle';
  chatBtn.title = 'Open or close the chat panel';
  var chatText = el('span', 'Chat'), chatBadge = el('span', '', 'waitbadge'); chatBadge.id = 'chatbadge';
  chatBtn.appendChild(chatText); chatBtn.appendChild(chatBadge);
  [roleLabel, roleSel, navBtn, chatBtn].forEach(function(e){ bar.appendChild(e); });
  header.insertBefore(bar, msg);

  // Splitters: drag (or arrow keys) to set a pane's width; double-click goes back to the default.
  function splitter(pane){
    var s = el('div', '', 'split'); s.dataset.pane = pane; s.tabIndex = 0;
    s.setAttribute('role', 'separator'); s.setAttribute('aria-orientation', 'vertical');
    s.setAttribute('aria-label', 'Resize the ' + (pane === 'nav' ? 'navigator' : 'chat'));
    var start = null;
    function widthAt(x){
      var lim = LIMITS[pane], room = Math.max(lim[0], window.innerWidth - 400);
      var w = pane === 'nav' ? x - navEl.getBoundingClientRect().left : chatEl.getBoundingClientRect().right - x;
      return Math.round(Math.min(Math.max(w, lim[0]), Math.min(lim[1], room)));
    }
    s.addEventListener('pointerdown', function(e){
      start = e.pointerId; s.setPointerCapture(e.pointerId); document.body.classList.add('dragging'); e.preventDefault();
    });
    s.addEventListener('pointermove', function(e){ if (start === e.pointerId) setWidth(pane, widthAt(e.clientX)); });
    s.addEventListener('pointerup', function(e){
      if (start !== e.pointerId) return;
      start = null; document.body.classList.remove('dragging');
      var change = {}; change[pane + '_width'] = widthAt(e.clientX); save({layout: change});
    });
    s.addEventListener('dblclick', function(){
      setWidth(pane, null); var change = {}; change[pane + '_width'] = null; save({layout: change});
    });
    s.addEventListener('keydown', function(e){
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      e.preventDefault();
      var box = (pane === 'nav' ? navEl : chatEl).getBoundingClientRect().width;
      var grow = (e.key === 'ArrowRight') === (pane === 'nav') ? 20 : -20;
      var lim = LIMITS[pane], w = Math.min(Math.max(Math.round(box + grow), lim[0]), lim[1]);
      setWidth(pane, w); var change = {}; change[pane + '_width'] = w; save({layout: change});
    });
    return s;
  }
  main.insertBefore(splitter('nav'), navEl.nextSibling);
  main.insertBefore(splitter('chat'), chatEl);

  function setWidth(pane, w){
    document.body.classList.toggle(pane + '-sized', !!w);
    if (w) document.body.style.setProperty('--' + pane + '-w', w + 'px');
    else document.body.style.removeProperty('--' + pane + '-w');
  }
  function applyLayout(){
    document.body.classList.toggle('no-nav', !shown('nav'));
    document.body.classList.toggle('no-chat', !shown('chat'));
    navBtn.setAttribute('aria-pressed', String(shown('nav')));
    chatBtn.setAttribute('aria-pressed', String(shown('chat')));
    setWidth('nav', state.layout.nav_width || null);
    setWidth('chat', state.layout.chat_width || null);
    updateBadge();
  }
  function setPane(key, on){
    state.layout[key] = on; applyLayout();
    var change = {}; change[key] = on; save({layout: change});
  }
  navBtn.addEventListener('click', function(){ setPane('nav', !shown('nav')); });
  chatBtn.addEventListener('click', function(){ setPane('chat', !shown('chat')); });

  // With the chat closed, waiting approvals and questions still show on its button.
  var cardsEl = document.getElementById('cards');
  function updateBadge(){
    var n = cardsEl ? cardsEl.querySelectorAll('.card').length : 0;
    chatBadge.textContent = n && !shown('chat') ? n + ' waiting' : '';
    chatBtn.classList.toggle('waiting', !!chatBadge.textContent);
  }
  if (cardsEl) new MutationObserver(updateBadge).observe(cardsEl, {childList: true, subtree: true});
  // Picking something in Ask mode opens the chat: that is where the question gets typed (spec-003).
  var about = document.getElementById('about');
  if (about) new MutationObserver(function(){ if (!about.hidden && !shown('chat')) setPane('chat', true); })
    .observe(about, {attributes: true, attributeFilter: ['hidden']});

  // Roles: desk.yaml `roles` (role -> anchor in brief.html); the server opens briefs at the anchor.
  function fillRoles(){
    roleSel.textContent = '';
    var none = el('option', 'No role'); none.value = ''; roleSel.appendChild(none);
    Object.keys(roles).forEach(function(r){ var o = el('option', r); o.value = r; roleSel.appendChild(o); });
    if (state.role && !(state.role in roles)){        // a role this project doesn't have: kept, shown as such
      var o = el('option', state.role + ' (not in this project)'); o.value = state.role; roleSel.appendChild(o);
    }
    roleSel.value = state.role || '';
  }
  roleSel.addEventListener('change', async function(){
    await save({role: roleSel.value || null});
    document.dispatchEvent(new CustomEvent('desk:role', {detail: {role: state.role}}));
  });

  // Pinned documents: a Pinned section on top of the navigator, a Pin button on the document bar.
  function pinnedFor(p){ return (state.pinned && state.pinned[p]) || []; }
  function renderPinned(){
    if (!navHook) return;
    var old = document.getElementById('pinned'); if (old) old.remove();
    var list = pinnedFor(navHook.pid);
    if (!list.length) return;
    var box = el('section'); box.id = 'pinned';
    box.appendChild(el('h2', 'Pinned'));
    var ul = el('ul');
    list.forEach(function(path){
      var li = el('li', '', 'doc'); li.tabIndex = 0; li.dataset.path = path; li.title = path;
      li.appendChild(el('span', path));
      li.addEventListener('click', function(){ navHook.open(navHook.pid, path); });
      li.addEventListener('keydown', function(e){ if (e.key === 'Enter') navHook.open(navHook.pid, path); });
      ul.appendChild(li);
    });
    box.appendChild(ul);
    navEl.insertBefore(box, navEl.firstChild);
  }
  function pinButton(p, path){
    var b = el('button', '', 'pinbtn'); b.type = 'button'; b.id = 'pinbtn';
    function label(){ var on = pinnedFor(p).indexOf(path) >= 0; b.textContent = on ? 'Unpin' : 'Pin'; b.setAttribute('aria-pressed', String(on)); }
    label(); ready.then(label);
    b.title = 'Keep this document on top of the navigator';
    b.addEventListener('click', async function(){
      var list = pinnedFor(p).slice(), i = list.indexOf(path);
      if (i >= 0) list.splice(i, 1); else list.push(path);
      var change = {}; change[p] = list;
      await save({pinned: change});
      label(); renderPinned();
    });
    return b;
  }

  var ready = fetch('/api/prefs').then(function(r){ return r.ok ? r.json() : null; })
    .then(function(body){ if (body) state = body; applyLayout(); fillRoles(); })
    .catch(function(){ applyLayout(); fillRoles(); });

  window.DeskLayout = {
    /** The project changed: load its roles for the picker. */
    setProject: async function(p){
      pid = p;
      try {
        var r = await fetch('/api/projects/' + encodeURIComponent(p) + '/roles');
        var body = await r.json();
        roles = r.ok ? body.roles : {};
      } catch (e){ roles = {}; }
      if (pid !== p) return;
      await ready; fillRoles();
    },
    /** The navigator was (re)built: add the Pinned section on top. */
    decorateNav: async function(p, open){
      navHook = {pid: p, open: open};
      await ready;
      if (navHook.pid === p) renderPinned();
    },
    pinButton: pinButton,
    ready: ready
  };
})();
