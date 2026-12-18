/* Like / Dislike / Question next to every ## / ### section and [data-feedback] region (spec-002 R5).
   Runs inside the document frame, added on the way out like the Ask picker; the file on disk is not changed.
   A click only tells the desk which section and kind; the desk page asks for the note and saves (nothing is
   written from inside the frame, so a document's own scripts can't add feedback). */
(function(){
  if (window.__deskFeedback) return;
  var KINDS = [['like', 'Like'], ['dislike', 'Dislike'], ['question', 'Question']];
  var bars = [];
  function clean(s){ return String(s || '').replace(/\s+/g, ' ').trim(); }
  function slug(s){ return clean(s).toLowerCase().replace(/[^\w\- ]+/g, '').replace(/ /g, '-').slice(0, 120); }
  function headingFor(el){
    var hs = document.querySelectorAll('h1,h2,h3,h4,h5,h6'), last = null;
    for (var i = 0; i < hs.length; i++){
      if (hs[i].compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) last = hs[i]; else break;
    }
    return last;
  }
  function targetOf(el){
    if (/^H[23]$/.test(el.tagName)){
      var text = clean(el.textContent);
      return {anchor: el.id || slug(text), heading: text.slice(0, 120)};
    }
    var name = clean(el.getAttribute('data-feedback')), h = headingFor(el);
    return {anchor: el.id || slug(name) || (h && h.id) || '', heading: (name || (h ? clean(h.textContent) : '')).slice(0, 120)};
  }
  function button(kind, label, target){
    var b = document.createElement('button');
    b.type = 'button'; b.textContent = label; b.setAttribute('data-kind', kind);
    b.title = label + ' this section (the desk asks for an optional note)';
    b.style.cssText = 'font:11px/1.4 system-ui,sans-serif;color:#5f5b54;background:#fff;border:1px solid #d8d4cc;' +
      'border-radius:10px;padding:1px 8px;margin:0 4px 0 0;cursor:pointer;min-height:0';
    b.addEventListener('click', function(e){
      e.preventDefault(); e.stopPropagation();
      parent.postMessage({deskFeedback: 'pick', kind: kind, target: target}, '*');
    });
    return b;
  }
  function addBar(el){
    var target = targetOf(el);
    var bar = document.createElement('div');
    bar.setAttribute('data-desk-fb', target.anchor);
    bar.setAttribute('data-desk-ask', '');                         // the Ask picker ignores it
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', 'Feedback on ' + (target.heading || 'this part'));
    bar.style.cssText = 'margin:2px 0 6px;opacity:.7;transition:opacity .15s';
    bar.addEventListener('mouseenter', function(){ bar.style.opacity = '1'; });
    bar.addEventListener('mouseleave', function(){ bar.style.opacity = '.7'; });
    bar.addEventListener('focusin', function(){ bar.style.opacity = '1'; });
    KINDS.forEach(function(k){ bar.appendChild(button(k[0], k[1], target)); });
    // Under a heading; above a region. A sibling, so the heading's own text stays as it was.
    el.parentNode.insertBefore(bar, el.hasAttribute('data-feedback') ? el : el.nextSibling);
    bars.push({anchor: target.anchor, bar: bar});
  }
  function scan(){
    var seen = document.querySelectorAll('[data-desk-fb]').length;
    if (seen) return;
    document.querySelectorAll('h2,h3,[data-feedback]').forEach(function(el){
      if (el.closest('[data-desk-ask]') || !el.parentNode) return;
      addBar(el);
    });
  }
  // The desk sends this document's entries; each button shows how many there are.
  function show(entries){
    var n = {};
    (entries || []).forEach(function(e){ var k = (e.anchor || '') + '|' + e.kind; n[k] = (n[k] || 0) + 1; });
    bars.forEach(function(b){
      b.bar.querySelectorAll('button').forEach(function(btn){
        var kind = btn.getAttribute('data-kind'), c = n[b.anchor + '|' + kind] || 0;
        var label = KINDS.filter(function(k){ return k[0] === kind; })[0][1];
        btn.textContent = c ? label + ' ' + c : label;
        btn.style.fontWeight = c ? '600' : '';
      });
    });
  }
  window.addEventListener('message', function(e){
    if (e.source !== parent || !e.data || e.data.deskFeedback !== 'entries') return;
    show(e.data.entries);
  });
  function start(){ scan(); parent.postMessage({deskFeedback: 'ready'}, '*'); }
  // Markdown pages build their headings after load; give them a moment, then look again.
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  window.addEventListener('load', function(){ if (!document.querySelector('[data-desk-fb]')){ scan(); parent.postMessage({deskFeedback: 'ready'}, '*'); } });
  window.__deskFeedback = {scan: scan, show: show};
})();
