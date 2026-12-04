/* EMS v3.2 — fixed employee chat launcher. Names are fetched only when opened. */
(() => {
  'use strict';
  const shell = document.getElementById('ems-floating-chat');
  if (!shell) return;
  const toggle = document.getElementById('ems-floating-chat-toggle');
  const panel = document.getElementById('ems-floating-chat-panel');
  const close = document.getElementById('ems-floating-chat-close');
  const search = document.getElementById('ems-floating-chat-search');
  const list = document.getElementById('ems-floating-chat-contacts');
  let colleagues = [];
  const chatSvg = () => {
    const NS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '2');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(NS, 'path');
    path.setAttribute('d', 'M21 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-4-.9L3 21l1.9-5.5a9 9 0 0 1-.9-4A8.5 8.5 0 0 1 12.5 3H13a8.5 8.5 0 0 1 8 8.5Z');
    svg.appendChild(path);
    return svg;
  };
  function message(text) {
    list.replaceChildren();
    const p = document.createElement('p');
    p.className = 'ems-floating-chat-info';
    p.textContent = text;
    list.appendChild(p);
  }
  function render() {
    list.replaceChildren();
    const term = search.value.trim().toLocaleLowerCase();
    const matching = colleagues.filter(c => (c.full_name + ' ' + c.worker_code).toLocaleLowerCase().includes(term));
    if (!matching.length) {
      message(term ? 'No colleagues in your role match this search.' : 'No other active accounts with your role are available.');
      return;
    }
    matching.forEach(c => {
      const row = document.createElement('div'); row.className='ems-floating-chat-person';
      const avatar = document.createElement('span'); avatar.className='ems-avatar';
      avatar.setAttribute('aria-hidden','true'); avatar.textContent = (c.full_name || '?').slice(0,1).toUpperCase();
      const info = document.createElement('span'); info.className='ems-floating-chat-person-info';
      const name = document.createElement('strong'); name.textContent = c.full_name;
      const code = document.createElement('small'); code.textContent = c.worker_code;
      info.append(name, code);
      const action = document.createElement('a'); action.className='ems-floating-chat-message-link';
      action.href = c.url; action.setAttribute('aria-label', 'Chat with ' + c.full_name);
      action.title = 'Chat with ' + c.full_name; action.appendChild(chatSvg());
      row.append(avatar, info, action); list.appendChild(row);
    });
  }
  async function load() {
    message('Loading colleagues...');
    try {
      const response = await fetch('/messages/colleagues', {credentials: 'same-origin', cache:'no-store'});
      if (!response.ok) throw new Error('Could not load employees.');
      const data = await response.json();
      colleagues = Array.isArray(data.colleagues) ? data.colleagues : [];
      render();
    } catch (_) { message('Could not load colleagues. Check your connection and try again.'); }
  }
  function setOpen(open) {
    panel.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Close private chat' : 'Open private chat');
    if (open) { search.focus(); load(); }
    else toggle.focus();
  }
  toggle.addEventListener('click', () => setOpen(panel.hidden));
  close.addEventListener('click', () => setOpen(false));
  search.addEventListener('input', () => {render();});
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !panel.hidden) setOpen(false); });
  document.addEventListener('pointerdown', ev => {
    if (!panel.hidden && !shell.contains(ev.target)) setOpen(false);
  });
})();
