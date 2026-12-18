/* Ask mode inside a document frame (spec-003 R2, R3): outline on hover, pick on click, post the target to the desk.
   The desk adds this script when it shows a document; the file on disk is not changed. */
(function(){
  if (window.__deskAsk) return;
  var on = false, hoverBox = null, pickBox = null, picked = null;
  var BLOCKS = 'h1,h2,h3,h4,h5,h6,p,li,tr,pre,blockquote,figure,img,summary,dt,dd,button,a,label,caption,th,td';
  var KINDS = {H1:'heading',H2:'heading',H3:'heading',H4:'heading',H5:'heading',H6:'heading',P:'paragraph',LI:'list item',
    TR:'table row',TH:'table cell',TD:'table cell',PRE:'code block',BLOCKQUOTE:'quote',FIGURE:'figure',IMG:'image',
    SUMMARY:'summary',DT:'term',DD:'definition',BUTTON:'button',A:'link',LABEL:'label',CAPTION:'table caption'};
  function box(color, style){
    var b = document.createElement('div');
    b.setAttribute('data-desk-ask', '');
    b.style.cssText = 'position:fixed;pointer-events:none;z-index:2147483647;display:none;border-radius:3px;' +
      'outline:2px ' + style + ' ' + color + ';outline-offset:2px;background:rgba(47,85,200,.06)';
    (document.body || document.documentElement).appendChild(b);
    return b;
  }
  function outline(b, target){
    if (!target){ b.style.display = 'none'; return; }
    var r = target.getBoundingClientRect();
    b.style.left = r.left + 'px'; b.style.top = r.top + 'px';
    b.style.width = r.width + 'px'; b.style.height = r.height + 'px';
    b.style.display = 'block';
  }
  function svgText(el){                              // labels split over <br>, tspans or divs keep a space between parts
    var parts = [], w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), n;
    while ((n = w.nextNode())) if (n.nodeValue.trim()) parts.push(n.nodeValue.trim());
    return parts.join(' ');
  }
  // Visible text without what the desk added (feedback bars, outlines), so a picked block isn't "... Like Dislike Question".
  function textOf(el){
    if (!el.querySelector || !el.querySelector('[data-desk-ask]')) return el.innerText || el.textContent;
    var copy = el.cloneNode(true);
    copy.querySelectorAll('[data-desk-ask]').forEach(function(n){ n.remove(); });
    return copy.textContent;
  }
  function clean(s){ return String(s || '').replace(/[ \t\f\v ]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim(); }
  // The thing the owner means: a box in a diagram, else the nearest block (a table row rather than one cell).
  function pickable(node){
    if (!node || node.nodeType !== 1) node = node && node.parentElement;
    if (!node || node.closest('[data-desk-ask]')) return null;
    var svg = node.closest('svg');
    if (svg){
      var g = node.closest('g.node,g.cluster,g[data-node],g[id]');
      while (g && svg.contains(g) && !clean(g.textContent)) g = g.parentElement && g.parentElement.closest('g');
      return g && svg.contains(g) ? g : svg;
    }
    var el = node.closest(BLOCKS);
    if (el && (el.tagName === 'TD' || el.tagName === 'TH') && el.parentElement) el = el.parentElement;
    if (el && el.tagName === 'A'){ var up = el.parentElement && el.parentElement.closest('h1,h2,h3,h4,h5,h6,li,p,tr'); if (up) el = up; }
    return el || (node !== document.body && node !== document.documentElement ? node : null);
  }
  function headingFor(el){
    if (/^H[1-6]$/.test(el.tagName)) return el;
    var hs = document.querySelectorAll('h1,h2,h3,h4,h5,h6'), last = null;
    for (var i = 0; i < hs.length; i++){
      if (hs[i].compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) last = hs[i]; else break;
    }
    return last;
  }
  function describe(el){
    var inSvg = el.closest && el.closest('svg') && el.tagName.toLowerCase() !== 'svg';
    var kind = inSvg ? 'diagram box' : (el.tagName.toLowerCase() === 'svg' ? 'diagram' : (KINDS[el.tagName] || 'block'));
    var text = clean(el.closest && el.closest('svg') ? svgText(el) : textOf(el));
    if (el.tagName === 'IMG') text = el.getAttribute('alt') || el.getAttribute('src') || '';
    var h = headingFor(el);
    var anchor = h && h.id ? h.id : '';
    return {kind: kind, text: text.slice(0, 200), label: inSvg ? clean(svgText(el)).slice(0, 120) : '',
            heading: h ? clean(h.textContent).slice(0, 120) : '', anchor: anchor};
  }
  function setMode(next){
    on = !!next;
    if (!hoverBox){ hoverBox = box('#2f55c8', 'solid'); pickBox = box('#2f55c8', 'dashed'); }
    document.documentElement.style.cursor = on ? 'crosshair' : '';
    outline(hoverBox, null);
    if (!on){ picked = null; outline(pickBox, null); }
  }
  function stop(e){ e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation(); }
  // The desk's feedback buttons (feedback_bridge.js) keep working in Ask mode.
  function ours(e){ return e.target && e.target.closest && e.target.closest('[data-desk-fb]'); }
  // Capture phase: the document's own handlers don't run while Ask mode is on (D2).
  document.addEventListener('mouseover', function(e){ if (on) outline(hoverBox, pickable(e.target)); }, true);
  ['pointerdown','mousedown','mouseup','pointerup','dblclick','auxclick','submit'].forEach(function(t){
    document.addEventListener(t, function(e){ if (on && !ours(e)) stop(e); }, true);
  });
  document.addEventListener('click', function(e){
    if (!on || ours(e)) return;
    stop(e);
    pick(pickable(e.target));
  }, true);
  function pick(el){
    if (!el) return;
    picked = el; outline(pickBox, el);
    parent.postMessage({deskAsk: 'pick', target: describe(el)}, '*');
  }
  document.addEventListener('keydown', function(e){
    if (!on) return;
    if (e.key === 'Escape'){ stop(e); parent.postMessage({deskAsk: 'esc'}, '*'); }
    else if (e.key === 'Enter' && document.activeElement && document.activeElement !== document.body){ stop(e); pick(pickable(document.activeElement)); }
  }, true);
  window.addEventListener('scroll', function(){ if (on){ outline(hoverBox, null); if (picked) outline(pickBox, picked); } }, true);
  window.addEventListener('message', function(e){
    if (e.source !== parent || !e.data || e.data.deskAsk !== 'mode') return;      // only the desk turns it on
    setMode(e.data.on);
  });
  window.__deskAsk = {setMode: setMode, describe: describe, outline: outline};
  parent.postMessage({deskAsk: 'ready'}, '*');
})();
