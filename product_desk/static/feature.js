/* Feature pages (spec-005): one page per feature, drawn from <status_dir>/<id>.json, which Claude keeps.
   Blocks: headline, "where we are" stages, now, next steps (you / Claude), decision cards (tap an option,
   saved to <id>.answers.json for Claude's next turn), the lifecycle every feature goes through, details, links.
   home.js asks DeskFeature.section() for the "In flight" cards; a card opens the page in the document pane. */
(function(){
  var pane = document.getElementById('doc');
  var open = null;                                       // {pid, fid} while a feature page is showing

  function el(tag, text, cls){ var e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; }
  async function json(url, opts){
    var r = await fetch(url, opts);
    var body = await r.json().catch(function(){ return {}; });
    if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'request failed (' + r.status + ')');
    return body;
  }
  function q(pid){ return '?project=' + encodeURIComponent(pid); }
  function safeHref(h){ return /^(https?:)?\/\//i.test(h) || /^[\w./#-]+$/.test(h) ? h : '#'; }

  function lifeBar(step, total){
    var bar = el('div', '', 'ft-life-bar');
    for (var i = 0; i < total; i++) bar.appendChild(el('span', '', step == null ? '' : i < step ? 'y' : i === step ? 'now' : ''));
    return bar;
  }

  /** The "In flight" cards for the home screen; null when the project keeps no status files. */
  function section(pid, list, lifecycle){
    if (!list || !list.length) return null;
    var s = el('section', '', 'ft-flight');
    s.appendChild(el('h3', 'In flight'));
    var row = el('div', '', 'ft-cards');
    list.forEach(function(f){
      var c = el('button', '', 'ft-card'); c.type = 'button'; c.dataset.feature = f.id;
      var top = el('div', '', 'ft-card-top');
      top.appendChild(el('b', f.title));
      if (f.waiting) top.appendChild(el('span', f.waiting + ' for you', 'ft-wait'));
      c.appendChild(top);
      if (f.error) c.appendChild(el('span', f.error, 'err'));
      else if (f.headline) c.appendChild(el('span', f.headline, 'ft-head'));
      if (f.step != null && lifecycle) {
        c.appendChild(lifeBar(f.step, lifecycle.length));
        c.appendChild(el('small', lifecycle[f.step] || '', 'ft-stepname'));
      }
      c.addEventListener('click', function(){ if (window.DeskWorkspace) DeskWorkspace.feature(pid, f.id); else show(pid, f.id); });
      row.appendChild(c);
    });
    s.appendChild(row);
    return s;
  }

  function stages(list){
    var w = el('section', '', 'ft-block');
    w.appendChild(el('h3', 'Where we are'));
    var ol = el('ol', '', 'ft-stages');
    list.forEach(function(st){
      var li = el('li', '', 'st-' + st.state);
      li.appendChild(el('b', st.label));
      if (st.state === 'now') li.appendChild(el('span', 'you are here', 'ft-here'));
      if (st.note) li.appendChild(el('small', st.note));
      ol.appendChild(li);
    });
    w.appendChild(ol);
    return w;
  }

  function nextSteps(list){
    var w = el('section', '', 'ft-block');
    w.appendChild(el('h3', 'Exactly what happens next'));
    var ol = el('ol', '', 'ft-next');
    list.forEach(function(n){
      var li = el('li', '', 'who-' + n.who);
      var who = el('span', n.who === 'you' ? 'You' : n.who === 'claude' ? 'Claude' : 'Other', 'ft-who');
      li.appendChild(who);
      var t = el('span', n.what, 'ft-what');
      li.appendChild(t);
      if (n.when) li.appendChild(el('small', n.when));
      ol.appendChild(li);
    });
    w.appendChild(ol);
    return w;
  }

  function decisionCard(pid, fid, d, ans, onSaved){
    var card = el('section', '', 'ft-dec' + (ans ? ' done' : ''));
    card.dataset.decision = d.id;
    card.appendChild(el('b', d.question, 'ft-q'));
    if (d.why){
      var why = el('p', '', 'ft-why');
      d.why.split(/(https?:\/\/[^\s)]+)/).forEach(function(part, i){
        if (i % 2){ var a = el('a', /artifact/.test(part) ? 'the decision brief ↗' : part); a.href = part; a.target = '_blank'; a.rel = 'noopener'; why.appendChild(a); }
        else if (part) why.appendChild(document.createTextNode(part.replace(/\s+\.\s/, '. ')));
      });
      card.appendChild(why);
    }
    var opts = el('div', '', 'ft-opts');
    var chosen = ans ? ans.choice : '';
    var known = d.options.some(function(o){ return o.id === chosen; });
    var msg = el('span', ans ? 'Saved' : '', 'ft-saved');
    var note = el('input'); note.type = 'text'; note.placeholder = 'Note (optional)'; note.value = ans ? ans.note : '';
    async function save(choice){
      msg.textContent = 'Saving…';
      try {
        await json('/api/status/' + encodeURIComponent(fid) + '/answer', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({project: pid, decision: d.id, choice: choice, note: note.value})});
        if (onSaved) onSaved(); else render(pid, fid);
      } catch (e){ msg.textContent = e.message; }
    }
    d.options.forEach(function(o){
      var b = el('button', '', 'ft-opt' + (o.id === chosen ? ' sel' : '')); b.type = 'button'; b.dataset.option = o.id;
      var l = el('span', o.label, 'ft-ol');
      if (o.recommended) l.appendChild(el('span', 'recommended', 'ft-rec'));
      b.appendChild(l);
      if (o.detail) b.appendChild(el('small', o.detail));
      if (o.implications && o.implications.length){      // spec-009 R11: what follows from this choice
        var ul = el('ul', '', 'ft-impl');
        o.implications.forEach(function(t){ ul.appendChild(el('li', t)); });
        b.appendChild(ul);
      }
      b.addEventListener('click', function(){ save(o.id); });
      opts.appendChild(b);
    });
    card.appendChild(opts);
    var row = el('div', '', 'ft-row');
    if (d.allow_other){
      var other = el('input'); other.type = 'text'; other.placeholder = 'Other…'; other.value = chosen && !known ? chosen : '';
      var ob = el('button', 'Save other', 'ft-othersave'); ob.type = 'button';
      ob.addEventListener('click', function(){ if (other.value.trim()) save(other.value.trim()); });
      row.appendChild(other); row.appendChild(ob);
    }
    card.appendChild(row);
    var row2 = el('div', '', 'ft-row');
    row2.appendChild(note);
    if (chosen){
      var nb = el('button', 'Save note', ''); nb.type = 'button';
      nb.addEventListener('click', function(){ save(chosen); });
      row2.appendChild(nb);
    }
    row2.appendChild(msg);
    card.appendChild(row2);
    return card;
  }

  function lifecycle(names, step){
    var w = el('section', '', 'ft-block');
    w.appendChild(el('h3', 'How any feature gets finished'));
    var ol = el('ol', '', 'ft-life');
    names.forEach(function(n, i){
      var li = el('li', '', step == null ? '' : i < step ? 'y' : i === step ? 'now' : '');
      li.appendChild(el('b', n));
      if (i === step) li.appendChild(el('span', 'this feature is here', 'ft-here'));
      ol.appendChild(li);
    });
    w.appendChild(ol);
    return w;
  }

  function details(list){
    var w = el('section', '', 'ft-block');
    w.appendChild(el('h3', 'Status, in detail'));
    list.forEach(function(d){
      var det = el('details', '', 'ft-det st-' + d.state);
      var sum = el('summary');
      sum.appendChild(el('b', d.title));
      if (d.summary) sum.appendChild(el('small', d.summary));
      det.appendChild(sum);
      var ul = el('ul', '', 'ft-check');
      d.items.forEach(function(it){ ul.appendChild(el('li', it.text, 'st-' + it.state)); });
      det.appendChild(ul);
      w.appendChild(det);
    });
    return w;
  }

  async function render(pid, fid){
    try {
      var page = await json('/api/status/' + encodeURIComponent(fid) + q(pid));
      if (!open || open.pid !== pid || open.fid !== fid) return;
      var s = page.status, root = el('div', '', 'ft'); root.id = 'feature'; root.dataset.feature = fid;
      if (!open || !open.into){                       // inside the workspace's feature tabs, the crumb bar goes back
        var back = el('button', '← Home', 'ft-back'); back.type = 'button';
        back.addEventListener('click', function(){ if (window.DeskDoc) DeskDoc.home(); });
        root.appendChild(back);
      }
      var head = el('div', '', 'ft-header');
      head.appendChild(el('span', 'Feature ' + fid + (s.updated ? ' · updated ' + s.updated : ''), 'ft-eyebrow'));
      head.appendChild(el('h2', s.title, 'ft-title'));
      if (s.headline) head.appendChild(el('p', s.headline, 'ft-headline'));
      if (s.step != null) { head.appendChild(lifeBar(s.step, page.lifecycle.length)); head.appendChild(el('small', 'Step ' + (s.step + 1) + ' of ' + page.lifecycle.length + ': ' + (page.lifecycle[s.step] || ''), 'ft-stepname')); }
      root.appendChild(head);
      if (s.now){ var now = el('section', '', 'ft-now'); now.appendChild(el('b', 'Now')); now.appendChild(el('p', s.now)); root.appendChild(now); }
      var waiting = s.decisions.filter(function(d){ return !page.answers[d.id]; });
      if (s.decisions.length){
        var dw = el('section', '', 'ft-block');
        dw.appendChild(el('h3', waiting.length ? 'Decisions waiting for you (' + waiting.length + ')' : 'Your decisions'));
        if (waiting.length && s.links.length){         // owner rule 2026-12-26: every decision comes with a guide (links[0])
          var g = el('a', '📖 Read the decision brief first: ' + s.links[0].label, 'ft-guide'); g.href = safeHref(s.links[0].href);
          g.target = '_blank'; g.rel = 'noopener'; dw.appendChild(g);
        } else if (waiting.length) dw.appendChild(el('p', 'No decision brief linked yet: ask Claude for one before you decide.', 'ft-noguide'));
        waiting.concat(s.decisions.filter(function(d){ return page.answers[d.id]; })).forEach(function(d){
          dw.appendChild(decisionCard(pid, fid, d, page.answers[d.id]));
        });
        root.appendChild(dw);
      }
      if (s.next.length) root.appendChild(nextSteps(s.next));
      if (s.stages.length) root.appendChild(stages(s.stages));
      root.appendChild(lifecycle(page.lifecycle, s.step));
      if (s.details.length) root.appendChild(details(s.details));
      if (s.links.length){
        var lw = el('section', '', 'ft-block ft-links'); lw.appendChild(el('h3', 'Links'));
        s.links.forEach(function(l){ var a = el('a', l.label); a.href = safeHref(l.href); a.target = '_blank'; a.rel = 'noopener'; lw.appendChild(a); });
        root.appendChild(lw);
      }
      var old = document.getElementById('feature');
      // Keep the reader's place and any half-typed note when the file changes underneath.
      var ae = document.activeElement, y = window.scrollY;
      var active = old && ae && old.contains(ae) && ae.tagName === 'INPUT' && ae.value;
      if (active) return;
      var host = (open && open.into) || pane;
      if (old) old.replaceWith(root); else { host.textContent = ''; host.appendChild(root); }
      window.scrollTo(0, y);
    } catch (e){
      var h = (open && open.into) || pane; h.textContent = ''; h.appendChild(el('p', e.message, 'err'));
    }
  }

  function show(pid, fid, into){
    if (window.DeskHome) DeskHome.hide();
    open = {pid: pid, fid: fid, into: into || null};
    (into || pane).textContent = '';
    window.scrollTo(0, 0);
    render(pid, fid);
  }

  document.addEventListener('desk:event', function(ev){
    var m = ev.detail || {};
    if (m.type === 'files' && open && document.getElementById('feature')) render(open.pid, open.fid);
  });
  document.addEventListener('desk:doc', function(){ open = null; });
  window.DeskFeature = {
    section: section, show: show, decisionCard: decisionCard,
    close: function(){ open = null; },
    current: function(){ return open; }
  };
})();
