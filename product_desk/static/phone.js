/* product-desk on a phone (spec-005, spec-009): at 700 px and below, one pane at a time and a tab bar at the bottom:
   Projects (the workspace: projects, timelines, features, documents), Needs you (what waits for the owner, then
   the navigator's lists), Chat. Approvals waiting in the chat show a badge on the Chat tab. Wider screens are untouched. */
(function(){
  var mq = window.matchMedia('(max-width: 700px), (max-height: 500px) and (pointer: coarse)');   // a phone on its side too
  var bar = document.createElement('div'), badge = document.createElement('span');
  bar.id = 'tabbar'; bar.setAttribute('role', 'navigation'); bar.setAttribute('aria-label', 'Phone tabs');
  var TABS = [['home', 'Projects'], ['browse', 'Needs you'], ['chat', 'Chat']];
  var buttons = {};
  TABS.forEach(function(t){
    var b = document.createElement('button');
    b.type = 'button'; b.dataset.tab = t[0]; b.textContent = t[1];
    b.addEventListener('click', function(){
      if (t[0] === 'home' && current() === 'home' && window.DeskDoc) window.DeskDoc.home();
      show(t[0]);
    });
    buttons[t[0]] = b; bar.appendChild(b);
  });
  var needs = document.createElement('span');
  badge.className = 'tabbadge'; buttons.chat.appendChild(badge);
  needs.className = 'tabbadge'; buttons.browse.appendChild(needs);
  document.body.appendChild(bar);

  function current(){ return document.body.dataset.tab || 'home'; }
  function show(tab){
    document.body.dataset.tab = tab;
    Object.keys(buttons).forEach(function(k){ buttons[k].setAttribute('aria-pressed', String(k === tab)); });
    if (tab === 'chat'){ badge.textContent = ''; var p = document.getElementById('prompt'); if (p && !mq.matches) p.focus(); }
    window.scrollTo(0, 0);
  }
  function apply(){
    document.body.classList.toggle('phone', mq.matches);
    if (mq.matches) show(current());
  }
  // A document or a notice picked in "Needs you" opens on the Projects tab.
  document.getElementById('nav').addEventListener('click', function(e){
    if (mq.matches && e.target.closest('li.doc, .ws-notice')) show('home');
  });
  document.addEventListener('desk:event', function(e){
    var m = e.detail || {};
    if (!mq.matches || current() === 'chat') return;
    if (m.type === 'approval' || m.type === 'question'){ badge.textContent = '!'; }
  });
  window.DeskPhone = {show: show, current: current, needs: function(n){ needs.textContent = n ? String(n) : ''; }};
  if (mq.addEventListener) mq.addEventListener('change', apply); else mq.addListener(apply);
  apply();
})();
