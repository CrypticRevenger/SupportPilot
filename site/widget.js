/* SupportPilot embeddable chat widget.
 * Usage: <script src="https://YOUR-SERVER/widget.js" data-color="#0f766e" data-title="Leafy" defer></script>
 */
(function () {
  const script = document.currentScript;
  const API = (script.dataset.api || new URL(script.src).origin).replace(/\/$/, "");
  const COLOR = script.dataset.color || "#e2572b";
  const COLOR2 = script.dataset.color2 || "#1f4d3a";
  const TITLE = script.dataset.title || "Support";
  const SUBTITLE = script.dataset.subtitle || "AI assistant · replies instantly";
  const GREETING = script.dataset.greeting || "Hi! 👋 How can I help you today?";
  const STARTERS = (script.dataset.starters || "").split("|").filter(Boolean);
  // Static hosting (e.g. GitHub Pages): answer from a file of recorded agent replies instead of a live server.
  const REPLAY = script.dataset.replay || null;
  const KEY = "supportpilot_conv";

  const css = `
  .sp-root{--c:${COLOR};--c2:${COLOR2};position:fixed;right:24px;bottom:24px;z-index:2147483000;font-family:"DM Sans",Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
  .sp-launch{width:62px;height:62px;border-radius:20px;border:0;background:linear-gradient(140deg,var(--c),#f2a541);color:#fff;cursor:pointer;
    box-shadow:0 14px 30px -8px rgba(0,0,0,.35);display:grid;place-items:center;transition:transform .2s, border-radius .3s}
  .sp-launch:hover{border-radius:50%}
  .sp-launch:hover{transform:scale(1.07)}
  .sp-launch svg{width:28px;height:28px}
  .sp-badge{position:absolute;top:-2px;right:-2px;width:14px;height:14px;border-radius:50%;background:#22c55e;border:2px solid #fff}
  .sp-panel{position:absolute;right:0;bottom:76px;width:380px;max-width:calc(100vw - 32px);height:600px;max-height:calc(100vh - 120px);
    background:#fff;border-radius:18px;box-shadow:0 24px 60px rgba(15,23,42,.28);display:none;flex-direction:column;overflow:hidden}
  .sp-panel.open{display:flex;animation:sp-in .22s ease-out}
  @keyframes sp-in{from{opacity:0;transform:translateY(12px) scale(.98)}to{opacity:1;transform:none}}
  .sp-head{background:radial-gradient(120% 140% at 0% 0%,var(--c) 0%,transparent 55%),var(--c2);color:#fff;padding:16px 18px;display:flex;gap:12px;align-items:center}
  .sp-av{width:40px;height:40px;border-radius:50%;background:rgba(255,255,255,.18);display:grid;place-items:center;font-size:20px}
  .sp-head b{display:block;font-size:15px}.sp-head small{opacity:.85;font-size:12px}
  .sp-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#4ade80;margin-right:5px}
  .sp-x{margin-left:auto;background:none;border:0;color:#fff;font-size:22px;cursor:pointer;opacity:.85}
  .sp-body{flex:1;overflow-y:auto;padding:16px;background:#f7f2ea;display:flex;flex-direction:column;gap:10px}
  .sp-msg{max-width:85%;padding:10px 13px;border-radius:16px;font-size:14px;line-height:1.5;word-wrap:break-word}
  .sp-bot{background:#fffdf8;border:1px solid #e7dfd2;color:#1c1f2a;border-bottom-left-radius:4px;align-self:flex-start}
  .sp-user{background:#1c1f2a;color:#f7f2ea;border-bottom-right-radius:4px;align-self:flex-end}
  .sp-bot ul{margin:6px 0;padding-left:18px}.sp-bot p{margin:0 0 6px}.sp-bot p:last-child{margin:0}
  .sp-cite{display:inline-block;font-size:10px;font-weight:700;background:var(--c);color:#fff;border-radius:5px;padding:0 5px;margin:0 1px;vertical-align:super}
  .sp-src{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
  .sp-src span{font-size:11px;background:#efe7da;color:#5b5348;border-radius:999px;padding:3px 9px}
  .sp-act{font-size:12.5px;border-radius:10px;padding:8px 11px;align-self:flex-start;max-width:85%}
  .sp-act.lead{background:#dcfce7;color:#166534}.sp-act.esc{background:#fef3c7;color:#92400e}.sp-act.urgent{background:#fee2e2;color:#991b1b}
  .sp-sugg{display:flex;flex-wrap:wrap;gap:6px}
  .sp-sugg button{border:1px solid var(--c);color:var(--c);background:#fff;border-radius:999px;padding:6px 11px;font-size:12.5px;cursor:pointer}
  .sp-sugg button:hover{background:var(--c);color:#fff}
  .sp-typing{display:flex;gap:4px;padding:12px 14px}.sp-typing i{width:7px;height:7px;border-radius:50%;background:#94a3b8;animation:sp-b 1s infinite}
  .sp-typing i:nth-child(2){animation-delay:.15s}.sp-typing i:nth-child(3){animation-delay:.3s}
  @keyframes sp-b{0%,60%,100%{transform:none;opacity:.5}30%{transform:translateY(-4px);opacity:1}}
  .sp-foot{border-top:1px solid #e7dfd2;padding:10px;display:flex;gap:8px;background:#fffdf8}
  .sp-foot input{flex:1;border:1px solid #e7dfd2;border-radius:12px;padding:11px 13px;font-size:14px;outline:none;background:#fff;font-family:inherit}
  .sp-foot input:focus{border-color:var(--c)}
  .sp-foot button{background:linear-gradient(140deg,var(--c),#f2a541);border:0;color:#fff;border-radius:12px;width:44px;cursor:pointer}
  .sp-pow{text-align:center;font-size:10.5px;color:#9a9286;padding:0 0 8px;background:#fffdf8}`;

  const style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  const root = document.createElement("div");
  root.className = "sp-root";
  root.innerHTML = `
    <div class="sp-panel" role="dialog" aria-label="${TITLE} chat">
      <div class="sp-head"><div class="sp-av">🍃</div>
        <div><b>${TITLE}</b><small><span class="sp-dot"></span>${SUBTITLE}</small></div>
        <button class="sp-x" aria-label="Close">×</button></div>
      <div class="sp-body"></div>
      <form class="sp-foot"><input placeholder="Type your question…" maxlength="2000" aria-label="Message"/>
        <button aria-label="Send"><svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M3 20.5 21 12 3 3.5 3 10l12 2-12 2z"/></svg></button></form>
      <div class="sp-pow">Powered by SupportPilot · AI answers from verified sources</div>
    </div>
    <button class="sp-launch" aria-label="Open chat"><span class="sp-badge"></span>
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3C6.5 3 2 6.9 2 11.6c0 2.4 1.2 4.6 3.1 6.1L4.5 21l3.9-1.9c1.1.3 2.3.5 3.6.5 5.5 0 10-3.9 10-8.6S17.5 3 12 3z"/></svg></button>`;
  document.body.appendChild(root);

  const panel = root.querySelector(".sp-panel");
  const body = root.querySelector(".sp-body");
  const form = root.querySelector(".sp-foot");
  const input = form.querySelector("input");
  let convId = localStorage.getItem(KEY);
  let busy = false;
  let pageContext = null; // e.g. the product the visitor is looking at
  const queue = [];

  const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  function md(text) {
    const lines = esc(text).split(/\n+/);
    let html = "", inList = false;
    for (const l of lines) {
      const item = l.match(/^\s*[-*•]\s+(.*)/);
      if (item && !inList) { html += "<ul>"; inList = true; }
      if (!item && inList) { html += "</ul>"; inList = false; }
      const fmt = (item ? item[1] : l).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\[(\d+)\]/g, '<span class="sp-cite">$1</span>');
      html += item ? `<li>${fmt}</li>` : `<p>${fmt}</p>`;
    }
    return html + (inList ? "</ul>" : "");
  }
  function add(el) { body.appendChild(el); body.scrollTop = body.scrollHeight; return el; }
  function bubble(cls, html) { const d = document.createElement("div"); d.className = `sp-msg ${cls}`; d.innerHTML = html; return add(d); }
  function suggestions(list) {
    body.querySelectorAll(".sp-sugg").forEach((n) => n.remove());
    if (!list || !list.length) return;
    const wrap = document.createElement("div"); wrap.className = "sp-sugg";
    list.forEach((s) => { const b = document.createElement("button"); b.type = "button"; b.textContent = s; b.onclick = () => send(s); wrap.appendChild(b); });
    add(wrap);
  }


  // ---------- replay mode (static demo, no server) ----------
  let replayData = null;
  const STOP = new Set("the a an is are i my to for of and on in it do does can what how with you your me be this that which there from have will about need want please get tell".split(" "));
  const SYN = { quote: "price", pricing: "price", cost: "price", discount: "price", bulk: "price", refund: "return", returns: "return",
    guarantee: "warranty", covered: "warranty", ship: "deliver", shipping: "deliver", delivery: "deliver", fridge: "refrigerator" };
  const stem = (w) => SYN[w] || (w.length > 4 ? w.replace(/(ing|es|s)$/, "") : w);
  const words = (t) => (t || "").toLowerCase().match(/[a-z0-9]+/g)?.filter((w) => w.length > 2 && !STOP.has(w)).map(stem) || [];
  const FAMILIES = ["frostfree", "duocool", "aquawave", "coolbreeze", "brewmate", "mixpro"];
  async function replayReply(text, context) {
    replayData = replayData || await fetch(REPLAY).then((r) => r.json());
    const asked = new Set(words(text));
    const productOf = (t) => (t || "").match(/^[^(—]+/)?.[0].trim();
    let pool = replayData.items;
    if (context) { const p = productOf(context); const own = pool.filter((i) => i.product === p); if (own.length) pool = own; }
    const fams = FAMILIES.filter((f) => asked.has(f));
    if (fams.length) pool = pool.filter((i) => fams.every((f) => i.q.toLowerCase().includes(f) || (i.product || "").toLowerCase().includes(f)));
    let best = null, bestScore = 0;
    for (const item of pool) {
      const qw = new Set(words(item.q));
      const hit = [...asked].filter((w) => qw.has(w)).length;
      const score = hit / Math.sqrt(Math.max(1, asked.size) * Math.max(1, qw.size));
      if (score > bestScore) { best = item; bestScore = score; }
    }
    const others = replayData.items.filter((i) => !i.product && i !== best && !/@|^(yes|i.m)\b/i.test(i.q) && i.q.length < 80).sort(() => Math.random() - 0.5).slice(0, 3).map((i) => i.q);
    await new Promise((r) => setTimeout(r, 700 + Math.random() * 700)); // feel like a reply, not a lookup
    if (!best || bestScore < 0.28) {
      return { answer: "This is the **static preview**, which replays answers recorded from the real AI agent, and I don't have a recording close to that question. Try one of these, or ask about a product from its card:", sources: [], action: "none", suggestions: others, replay: true };
    }
    return { ...best, suggestions: (best.suggestions && best.suggestions.length ? best.suggestions : others).slice(0, 3), replay: true };
  }

  async function send(text, opts = {}) {
    text = (text || "").trim();
    if (!text) return;
    const context = opts.context !== undefined ? opts.context : pageContext;
    if (busy) { queue.push([text, { context }]); return; } // don't drop messages sent while answering
    busy = true; suggestions([]);
    bubble("sp-user", esc(text));
    const typing = add(Object.assign(document.createElement("div"), { className: "sp-msg sp-bot sp-typing", innerHTML: "<i></i><i></i><i></i>" }));
    try {
      let data;
      if (REPLAY) data = await replayReply(text, context);
      else {
      const payload = JSON.stringify({ message: text, conversation_id: convId, page_url: location.href, context });
      let r, attempt = 0;
      // Retry with back-off so a brief network blip or server restart doesn't lose the message.
      while (true) {
        try {
          r = await fetch(`${API}/api/chat`, { method: "POST", headers: { "Content-Type": "application/json" }, body: payload });
          if (r.ok || r.status < 500) break;
        } catch (_) { /* network error: retry */ }
        if (++attempt > 3) throw new Error("unreachable");
        await new Promise((res) => setTimeout(res, 1200 * attempt));
      }
      if (r.status === 429) {
        typing.remove(); bubble("sp-bot", "You've hit this demo's hourly limit. Please try again a bit later. 🙏");
        busy = false; return;
      }
      if (!r.ok) throw new Error(r.status);
      data = await r.json();
      convId = data.conversation_id; localStorage.setItem(KEY, convId);
      }
      typing.remove();
      const b = bubble("sp-bot", md(data.answer));
      const label = (s) => `${s.doc.replace(/\.(pdf|docx|txt|md|html?)$/i, "").replace(/_/g, " ")}${s.page ? " · p." + s.page : ""}`;
      const cited = [...new Set((data.sources || []).filter((s) => s.cited).map(label))]; // one chip per doc/page
      if (cited.length) {
        const src = document.createElement("div"); src.className = "sp-src";
        src.innerHTML = cited.map((l) => `<span>📄 ${esc(l)}</span>`).join("");
        b.appendChild(src);
      }
      if (data.action === "capture_lead") bubble("sp-act lead", data.replay
        ? "✅ Lead captured: name and email go straight to the sales dashboard."
        : "✅ Thanks! Your details are saved. Our team will contact you shortly.");
      if (data.action === "escalate") {
        const urgent = /urgent|unplug|safety/i.test(data.answer);
        bubble(`sp-act ${urgent ? "urgent" : "esc"}`, data.replay
          ? `🎫 ${urgent ? "Urgent ticket" : "Ticket"} created for a human agent${urgent ? ", flagged as a priority" : ""}.`
          : `🎫 Ticket #${data.ticket_id} created. A human agent will follow up${urgent ? " as a priority" : ""}.`);
      }
      if (data.replay) b.insertAdjacentHTML("beforeend", '<div style="margin-top:6px;font-size:11px;opacity:.6">▶ Recorded answer from the live agent</div>');
      suggestions(data.suggestions);
    } catch (e) {
      typing.remove();
      const b = bubble("sp-bot", "I couldn't reach the server just now. ");
      const retry = document.createElement("button");
      retry.textContent = "↻ Try again"; retry.type = "button";
      retry.style.cssText = "border:0;background:none;color:var(--c);font-weight:700;cursor:pointer;padding:0";
      retry.onclick = () => { b.remove(); [...body.querySelectorAll(".sp-user")].pop()?.remove(); send(text, { context }); };
      b.appendChild(retry);
    }
    busy = false;
    if (queue.length) send(...queue.shift());
  }

  function open() {
    panel.classList.add("open");
    root.querySelector(".sp-badge").style.display = "none";
    if (!body.children.length) { bubble("sp-bot", md(GREETING)); suggestions(STARTERS); }
    setTimeout(() => input.focus(), 50);
  }
  root.querySelector(".sp-launch").onclick = () => (panel.classList.contains("open") ? panel.classList.remove("open") : open());
  root.querySelector(".sp-x").onclick = () => panel.classList.remove("open");
  form.onsubmit = (e) => { e.preventDefault(); const t = input.value; input.value = ""; send(t); };
  window.SupportPilot = {
    open, send, close: () => panel.classList.remove("open"),
    /** Tell the assistant what the visitor is looking at (product, order, plan…). Pass null to clear. */
    setContext: (c) => { pageContext = c || null; },
    /** Start a fresh conversation. */
    reset: () => { convId = null; localStorage.removeItem(KEY); body.innerHTML = ""; },
  };
})();
