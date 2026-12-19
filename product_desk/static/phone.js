/* product-desk on a phone (spec-005): at 700 px and below, one pane at a time and a tab bar at the bottom:
   Home (the project page and any open document), Browse (the navigator), Chat. Approvals waiting in the chat
   show a badge on the Chat tab. Wider screens are untouched. */
(function(){
  var mq = window.matchMedia('(max-width: 700px)');
  var bar = document.createElement('div'), badge = document.createElement('span');
  bar.id = 'tabbar'; bar.setAttribute('role', 'navigation'); bar.setAttribute('aria-label', 'Phone tabs');
  var TABS = [['home', 'Home'], ['browse', 'Browse'], ['chat', 'Chat']];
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
  badge.className = 'tabbadge'; buttons.chat.appendChild(badge);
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
  // A document picked in Browse opens on the Home tab.
  document.getElementById('nav').addEventListener('click', function(e){
    if (mq.matches && e.target.closest('li.doc')) show('home');
  });
  document.addEventListener('desk:event', function(e){
    var m = e.detail || {};
    if (!mq.matches || current() === 'chat') return;
    if (m.type === 'approval' || m.type === 'question'){ badge.textContent = '!'; }
  });
  window.DeskPhone = {show: show, current: current};
  if (mq.addEventListener) mq.addEventListener('change', apply); else mq.addListener(apply);
  apply();
})();
