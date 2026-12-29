import json
import logging
from urllib.parse import parse_qs

from aiohttp import web
from aiogram.utils.web_app import check_webapp_signature

from app.config import settings
from app.services import db

logger = logging.getLogger(__name__)


PAGE_HTML = """<!DOCTYPE html>
<html lang="ru" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" id="metaTheme" content="#f4effe">
<title>История запросов</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script>
(function(){
  try{
    var saved = null;
    try{ saved = localStorage.getItem('metodik-history-theme'); }catch(e){}
    var tgTheme = (window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.colorScheme) || null;
    var theme = saved || tgTheme || ((window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light');
    document.documentElement.setAttribute('data-theme', theme === 'dark' ? 'dark' : 'light');
  }catch(e){}
})();
</script>
<style>
  html[data-theme="light"]{
    color-scheme: light;
    --bg:#f4effe;
    --glow-a:rgba(167,139,250,.30);
    --glow-b:rgba(196,181,253,.26);
    --card:#ffffff;
    --card-hi:#fdfcff;
    --ink:#33255c;
    --muted:#7d6fa3;
    --q:#efe9ff;
    --a:#f8f5ff;
    --line:#e0d3fb;
    --accent:#7c5cd6;
    --accent2:#a78bdb;
    --on-accent:#ffffff;
    --accent-soft:#ece3ff;
    --btn-ink:#4a3580;
    --header-bg:rgba(246,242,255,.92);
    --shadow:0 1px 2px rgba(76,53,128,.05),0 14px 30px -18px rgba(122,84,199,.38);
    --hi:rgba(255,255,255,.65);
    --meta:#f4effe;
  }
  html[data-theme="dark"]{
    color-scheme: dark;
    --bg:#180f2e;
    --glow-a:rgba(139,92,246,.22);
    --glow-b:rgba(167,139,250,.12);
    --card:#271a4a;
    --card-hi:#2e2060;
    --ink:#f1eaff;
    --muted:#bdaedd;
    --q:#3a2a66;
    --a:#221640;
    --line:#4b3780;
    --accent:#a684e8;
    --accent2:#c4b0f2;
    --on-accent:#241243;
    --accent-soft:#3b2a66;
    --btn-ink:#f0e9ff;
    --header-bg:rgba(24,15,46,.92);
    --shadow:0 1px 2px rgba(0,0,0,.25),0 16px 32px -18px rgba(0,0,0,.55);
    --hi:rgba(255,255,255,.07);
    --meta:#180f2e;
  }
  *{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
  html{-webkit-text-size-adjust:100%}
  body{
    margin:0;min-height:100dvh;
    background-color:var(--bg);
    background-image:
      radial-gradient(560px 300px at 12% -6%, var(--glow-a), transparent 65%),
      radial-gradient(520px 320px at 96% 12%, var(--glow-b), transparent 65%),
      radial-gradient(700px 500px at 50% 115%, var(--glow-b), transparent 70%);
    background-attachment:fixed;
    color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
    font-size:16px;line-height:1.55;letter-spacing:-.006em;
    padding:0 12px calc(28px + env(safe-area-inset-bottom));
    overflow-wrap:anywhere;
  }
  /* Soft slow iridescent sheen drifting across the page background */
  body::before{
    content:"";position:fixed;inset:0;z-index:0;pointer-events:none;
    background:linear-gradient(115deg,transparent 32%,var(--glow-b) 46%,var(--glow-a) 52%,transparent 68%);
    background-size:230% 230%;background-repeat:no-repeat;
    animation:sheen 11s ease-in-out infinite alternate;
  }
  @keyframes sheen{from{background-position:115% 0}to{background-position:-25% 0}}
  @keyframes gradShift{from{background-position:0% 50%}to{background-position:100% 50%}}
  @keyframes twinkle{0%,100%{transform:scale(1);opacity:.85}50%{transform:scale(1.12);opacity:1}}
  .wrap{max-width:560px;margin:0 auto;width:100%;position:relative;z-index:1}
  .ic{width:20px;height:20px;display:block;flex:0 0 auto}
  .ic-sm{width:15px;height:15px}
  .ic-lg{width:28px;height:28px}
  .topbar{
    position:sticky;top:0;z-index:10;
    display:flex;align-items:center;gap:12px;
    margin:0 -12px;
    padding:calc(10px + env(safe-area-inset-top)) 12px 12px;
    background:var(--header-bg);
    -webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);
    border-bottom:1px solid var(--line);
    box-shadow:inset 0 -1px 0 var(--hi);
  }
  .logo-tile{
    flex:0 0 auto;width:44px;height:44px;border-radius:14px;
    display:flex;align-items:center;justify-content:center;color:var(--on-accent);
    background:linear-gradient(140deg,var(--accent) 0%,var(--accent2) 55%,var(--accent) 100%);
    background-size:200% 200%;animation:gradShift 7s ease-in-out infinite alternate;
    box-shadow:0 8px 18px -8px var(--accent),inset 0 1px 0 var(--hi);
  }
  .titlebox{flex:1 1 auto;min-width:0}
  h1{margin:0;font-size:19px;line-height:1.25;font-weight:700;letter-spacing:-.01em}
  .subtitle{margin:2px 0 0;font-size:12.5px;line-height:1.35;color:var(--muted)}
  .theme-btn{
    flex:0 0 auto;min-height:48px;min-width:48px;
    padding:0 15px;border-radius:999px;border:none;
    background:linear-gradient(135deg,var(--accent) 0%,var(--accent2) 55%,var(--accent) 100%);
    background-size:200% 200%;animation:gradShift 7s ease-in-out infinite alternate;
    color:var(--on-accent);
    font-size:14.5px;font-weight:650;font-family:inherit;letter-spacing:.01em;
    display:inline-flex;align-items:center;gap:7px;cursor:pointer;
    box-shadow:0 8px 18px -8px var(--accent),inset 0 1px 0 var(--hi);
    transition:transform .12s ease,box-shadow .12s ease;
  }
  .theme-btn:active{transform:scale(.96);box-shadow:0 4px 10px -6px var(--accent),inset 0 1px 0 var(--hi)}
  .actions{display:flex;align-items:center;gap:10px;margin:14px 2px 4px}
  .action-btn{
    min-height:48px;padding:0 16px;border-radius:999px;
    border:1px solid var(--line);
    background:linear-gradient(180deg,var(--card-hi),var(--card));
    color:var(--btn-ink);
    font-size:15px;font-weight:600;font-family:inherit;cursor:pointer;
    display:inline-flex;align-items:center;justify-content:center;gap:8px;
    box-shadow:0 4px 12px -8px var(--accent),inset 0 1px 0 var(--hi);
    transition:transform .12s ease;
  }
  .action-btn .ic{color:var(--accent)}
  .action-btn:active{transform:scale(.97)}
  .action-btn:disabled{opacity:.55}
  .count{
    margin-left:auto;color:var(--muted);font-size:13.5px;font-weight:600;
    background:linear-gradient(180deg,var(--card-hi),var(--card));
    border:1px solid var(--line);box-shadow:inset 0 1px 0 var(--hi);
    padding:9px 13px;border-radius:999px;white-space:nowrap;
  }
  .hint{color:var(--muted);font-size:13.5px;line-height:1.45;margin:6px 2px 14px}
  .item{
    background:linear-gradient(180deg,var(--card-hi),var(--card));
    border:1px solid var(--line);border-radius:22px;
    padding:14px;margin:0 0 14px;box-shadow:var(--shadow),inset 0 1px 0 var(--hi);
  }
  .q{
    background:linear-gradient(135deg,var(--q),var(--a));
    border:1px solid var(--line);border-radius:16px;
    padding:11px 13px;
    display:flex;gap:10px;align-items:flex-start;
  }
  .q-ico{
    flex:0 0 auto;width:34px;height:34px;border-radius:11px;margin-top:1px;
    display:flex;align-items:center;justify-content:center;
    background:var(--accent-soft);color:var(--accent);
    box-shadow:inset 0 1px 0 var(--hi);
  }
  .q-text{font-size:16px;font-weight:650;line-height:1.45;padding-top:4px}
  .a{
    background:var(--a);border:1px solid var(--line);border-radius:16px;
    padding:12px 14px 14px;margin-top:10px;
  }
  .a-head{
    display:flex;align-items:center;gap:6px;margin-bottom:7px;
    color:var(--accent);font-size:11.5px;font-weight:750;
    letter-spacing:.1em;text-transform:uppercase;
  }
  .a-head .ic{color:var(--accent);animation:twinkle 3.2s ease-in-out infinite}
  .a-text{font-size:15.5px;line-height:1.62;white-space:pre-wrap}
  .time{
    color:var(--muted);font-size:12.5px;margin:10px 2px 0;
    display:flex;align-items:center;justify-content:flex-end;gap:5px;
  }
  .state{
    background:linear-gradient(180deg,var(--card-hi),var(--card));
    border:1px solid var(--line);border-radius:22px;
    box-shadow:var(--shadow),inset 0 1px 0 var(--hi);
    text-align:center;color:var(--muted);
    padding:30px 18px;font-size:15.5px;line-height:1.55;
  }
  .state-ico{
    width:56px;height:56px;border-radius:18px;margin:0 auto 14px;
    display:flex;align-items:center;justify-content:center;
    background:linear-gradient(140deg,var(--accent-soft),var(--a));
    border:1px solid var(--line);color:var(--accent);
    box-shadow:inset 0 1px 0 var(--hi);
  }
  .state .action-btn{margin-top:16px;width:100%}
  .spinner{
    width:30px;height:30px;margin:2px auto 14px;border-radius:50%;
    border:3px solid var(--line);border-top-color:var(--accent);
    animation:spin .8s linear infinite;
  }
  @keyframes spin{to{transform:rotate(360deg)}}
  @media (prefers-reduced-motion:reduce){
    body::before,.logo-tile,.theme-btn,.a-head .ic,.foot .ic,.spinner{animation:none}
  }
  .foot{
    color:var(--muted);font-size:12.5px;margin:22px 4px 0;line-height:1.45;
    display:flex;align-items:center;justify-content:center;gap:6px;text-align:center;
  }
  .foot .ic{color:var(--accent);animation:twinkle 3.2s ease-in-out infinite}
  button:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
  @media (max-width:360px){
    h1{font-size:17.5px}
    .subtitle{font-size:12px}
    .theme-btn{padding:0 12px;font-size:13.5px}
    .item{padding:12px}
    .q,.a{padding:11px 12px}
  }
  @media (min-width:600px){
    .item{padding:18px}
    h1{font-size:21px}
  }
</style>
</head>
<body>

<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <defs>
    <symbol id="i-history" viewBox="0 0 24 24">
      <path fill="currentColor" d="M13 3a9 9 0 0 0-9 9H1.5L5.5 16 9.5 12H7a7 7 0 1 1 7 7 7 7 0 0 1-7-7H4.9A9 9 0 1 0 13 3zm1 5.2V13l4.6 2.8.8-1.3-3.9-2.3V8.2H13z"/>
    </symbol>
    <symbol id="i-moon" viewBox="0 0 24 24">
      <path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M20.4 14.2A8.6 8.6 0 1 1 9.8 3.6a7 7 0 0 0 10.6 10.6z"/>
    </symbol>
    <symbol id="i-sun" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">
        <circle cx="12" cy="12" r="4"/>
        <path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5 5l1.6 1.6M17.4 17.4L19 19M19 5l-1.6 1.6M6.6 17.4L5 19"/>
      </g>
    </symbol>
    <symbol id="i-refresh" viewBox="0 0 24 24">
      <path fill="currentColor" d="M17.65 6.35A8 8 0 1 0 19.73 14h-2.08a6 6 0 1 1-1.41-6.24L13 11h7V4l-2.35 2.35z"/>
    </symbol>
    <symbol id="i-chat" viewBox="0 0 24 24">
      <path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M21 11.5a8.4 8.4 0 0 1-8.5 8.5c-1.5 0-2.9-.4-4.1-1L3 20.5l1.6-5C4.2 14.2 4 12.9 4 11.5A8.5 8.5 0 0 1 12.5 3h0A8.4 8.4 0 0 1 21 11.5z"/>
      <circle cx="8.6" cy="11.5" r="1.15" fill="currentColor"/>
      <circle cx="12.2" cy="11.5" r="1.15" fill="currentColor"/>
      <circle cx="15.8" cy="11.5" r="1.15" fill="currentColor"/>
    </symbol>
    <symbol id="i-sparkle" viewBox="0 0 24 24">
      <path fill="currentColor" d="M11 4.5c.2-.8 1.8-.8 2 0l1.3 4.9c.1.4.3.6.7.7l4.9 1.3c.8.2.8 1.8 0 2l-4.9 1.3c-.4.1-.6.3-.7.7L13 20.3c-.2.8-1.8.8-2 0l-1.3-4.9c-.1-.4-.3-.6-.7-.7L4.1 13.4c-.8-.2-.8-1.8 0-2L9 10.1c.4-.1.6-.3.7-.7L11 4.5z"/>
      <path fill="currentColor" d="M19.2 2.6c.1-.4.9-.4 1 0l.5 1.7c.05.2.15.3.35.35l1.7.5c.4.1.4.9 0 1l-1.7.5c-.2.05-.3.15-.35.35l-.5 1.7c-.1.4-.9.4-1 0l-.5-1.7c-.05-.2-.15-.3-.35-.35l-1.7-.5c-.4-.1-.4-.9 0-1l1.7-.5c.2-.05.3-.15.35-.35l.5-1.7z"/>
    </symbol>
    <symbol id="i-clock" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">
        <circle cx="12" cy="12" r="8.5"/>
        <path d="M12 7.5V12l3 2"/>
      </g>
    </symbol>
  </defs>
</svg>

<div class="wrap">
  <header class="topbar">
    <div class="logo-tile"><svg class="ic" aria-hidden="true"><use href="#i-history"></use></svg></div>
    <div class="titlebox">
      <h1>История запросов</h1>
      <p class="subtitle" id="subtitle">Ваши вопросы и ответы бота</p>
    </div>
    <button id="themeBtn" class="theme-btn" type="button" aria-label="Переключить светлую и тёмную тему">
      <span id="themeIco"><svg class="ic" aria-hidden="true"><use href="#i-moon"></use></svg></span><span id="themeLabel">Тёмная</span>
    </button>
  </header>

  <div class="actions">
    <button id="refreshBtn" class="action-btn" type="button"><svg class="ic ic-sm" aria-hidden="true"><use href="#i-refresh"></use></svg>Обновить</button>
    <span class="count" id="cnt">0 записей</span>
  </div>
  <p class="hint">Свежие — сверху. После нового вопроса боту нажмите «Обновить».</p>

  <main id="list"><div class="state"><div class="spinner"></div>Загружаем историю…</div></main>
  <p class="foot"><svg class="ic ic-sm" aria-hidden="true"><use href="#i-sparkle"></use></svg>Лавандовый интерфейс · всё под телефон</p>
</div>
<script>
  var tg = (window.Telegram && window.Telegram.WebApp) ? window.Telegram.WebApp : null;

  function tap(){
    try{ if(tg && tg.HapticFeedback && tg.HapticFeedback.selectionChanged) tg.HapticFeedback.selectionChanged(); }catch(e){}
  }

  function getTheme(){
    return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  }

  function applyTheme(theme, save){
    theme = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', theme);
    var dark = theme === 'dark';
    var ico = document.getElementById('themeIco');
    var label = document.getElementById('themeLabel');
    if(ico) ico.innerHTML = '<svg class="ic" aria-hidden="true"><use href="#' + (dark ? 'i-sun' : 'i-moon') + '"></use></svg>';
    if(label) label.textContent = dark ? 'Светлая' : 'Тёмная';
    var meta = document.getElementById('metaTheme');
    var color = dark ? '#180f2e' : '#f4effe';
    if(meta) meta.setAttribute('content', color);
    if(save){
      try{ localStorage.setItem('metodik-history-theme', theme); }catch(e){}
    }
    if(tg){
      try{ if(tg.setHeaderColor) tg.setHeaderColor(color); }catch(e){}
      try{ if(tg.setBackgroundColor) tg.setBackgroundColor(color); }catch(e){}
    }
  }

  var themeBtn = document.getElementById('themeBtn');
  if(themeBtn){
    themeBtn.addEventListener('click', function(){
      tap();
      applyTheme(getTheme() === 'dark' ? 'light' : 'dark', true);
    });
  }
  applyTheme(getTheme(), false);

  if(tg){
    try{ tg.ready(); }catch(e){}
    try{ tg.expand(); }catch(e){}
    try{
      if(tg.BackButton){
        tg.BackButton.show();
        tg.BackButton.onClick(function(){ tg.close(); });
      }
    }catch(e){}
    try{
      if(tg.onEvent){
        tg.onEvent('themeChanged', function(){
          var saved = null;
          try{ saved = localStorage.getItem('metodik-history-theme'); }catch(e){}
          if(!saved) applyTheme(tg.colorScheme, false);
        });
      }
    }catch(e){}
  }

  function esc(s){
    return (s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  /* Designer-clean rendering: drop decorative pictographs from stored
     chat text (they stay in the chat itself), keep verdicts as clean
     typographic marks: ✅ -> ✓, ❌ -> ✕ */
  var STRIP = ['📌','🧪','💡','⚠️','📍','⏰','☀️','🌤','🌥','☁️','🌧','🌦','⛈','❄️','🌪','💨','💧','💦','🚿','🧴','🌱','🪴','🌿','🍃','🌾','🌸','🌼','🌻','🌞','🐛','🐜','🦠','🌡️','☔','🥒','🍅','🌶','🫑','🥬','🌽','🥕','🧄','🧅','🥔','🍆','🔎','⏭','⏹','⬅️','🔼','🔍','📊','📋','📝','🧫','⚗️','🧬','🔬','🌡','⭐','🔥','💚','💜','📜','🙋‍♀️'];
  function cleanText(s){
    var t = String(s || '');
    t = t.replace(/✅/g, '✓').replace(/❌/g, '✕');
    for(var i = 0; i < STRIP.length; i++){
      t = t.split(STRIP[i]).join('');
    }
    t = t.replace(/ {2,}/g, ' ');
    t = t.replace(/ ([,.!?;:])/g, '$1');
    return t.trim();
  }

  function fmt(iso){
    if(!iso) return '';
    var d = new Date(iso);
    if(isNaN(d)) return '';
    return d.toLocaleString('ru-RU',{day:'2-digit',month:'2-digit',year:'2-digit',hour:'2-digit',minute:'2-digit'});
  }
  function plural(n){
    var m10 = n % 10, m100 = n % 100;
    if(m10 === 1 && m100 !== 11) return 'запись';
    if(m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20)) return 'записи';
    return 'записей';
  }
  function icon(id, cls){
    return '<svg class="' + cls + '" aria-hidden="true"><use href="#' + id + '"></use></svg>';
  }

  function render(data){
    var items = ((data && data.items) || []).slice().reverse();
    document.getElementById('cnt').textContent = items.length + ' ' + plural(items.length);
    var subtitle = document.getElementById('subtitle');
    if(subtitle){
      subtitle.textContent = 'Свежие сверху · обновлено ' +
        new Date().toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'});
    }
    var box = document.getElementById('list');
    if(!items.length){
      box.innerHTML = '<div class="state"><div class="state-ico">' + icon('i-history','ic ic-lg') + '</div>' +
        'Пока пусто.<br>Задайте вопрос боту в чате — он появится здесь.</div>';
      return;
    }
    box.innerHTML = items.map(function(it){
      return '<div class="item">' +
        '<div class="q"><span class="q-ico">' + icon('i-chat','ic') + '</span><span class="q-text">' + esc(cleanText(it.question)) + '</span></div>' +
        '<div class="a"><div class="a-head">' + icon('i-sparkle','ic ic-sm') + '<span>Ответ</span></div>' +
        '<div class="a-text">' + esc(cleanText(it.answer)) + '</div></div>' +
        '<div class="time">' + icon('i-clock','ic ic-sm') + '<span>' + esc(fmt(it.time)) + '</span></div>' +
        '</div>';
    }).join('');
  }

  function renderError(code){
    var box = document.getElementById('list');
    var text = (code === 401)
      ? 'История открывается только внутри Telegram.<br>Откройте мини-апп по закреплённой кнопке в чате с ботом — по обычной ссылке в браузере история не показывается.'
      : 'Не удалось загрузить историю.<br>Проверьте интернет и нажмите «Повторить».';
    box.innerHTML = '<div class="state"><div class="state-ico">' + icon('i-history','ic ic-lg') + '</div>' + text +
      '<br><button id="retryBtn" class="action-btn" type="button">' + icon('i-refresh','ic ic-sm') + 'Повторить</button></div>';
    var retry = document.getElementById('retryBtn');
    if(retry) retry.addEventListener('click', function(){ tap(); loadHistory(); });
  }

  async function loadHistory(){
    var btn = document.getElementById('refreshBtn');
    if(btn) btn.disabled = true;
    try{
      var r = await fetch('/api/history?initData=' + encodeURIComponent(tg ? tg.initData : ''), {cache: 'no-store'});
      if(!r.ok) throw new Error('http ' + r.status);
      var data = await r.json();
      render(data);
    }catch(err){
      console.error(err);
      renderError(err && err.message && err.message.indexOf('401') > -1 ? 401 : 0);
    }finally{
      if(btn) btn.disabled = false;
    }
  }

  var refreshBtn = document.getElementById('refreshBtn');
  if(refreshBtn){
    refreshBtn.addEventListener('click', function(){ tap(); loadHistory(); });
  }
  loadHistory();
</script>
</body>
</html>"""


def _user_id_from_initdata(init_data: str) -> int | None:
    try:
        if not check_webapp_signature(settings.telegram_bot_token, init_data):
            return None
        params = parse_qs(init_data)
        user_raw = params.get("user", [None])[0]
        if not user_raw:
            return None
        return int(json.loads(user_raw)["id"])
    except Exception:
        logger.exception("initData parse failed")
        return None


def _build_pairs(user_id: int) -> list[dict]:
    rows = db.get_full_history(user_id)
    pairs: list[dict] = []
    pending = None
    for r in rows:
        if r["role"] == "user":
            pending = {"question": r["text"], "time": r["created_at"]}
        elif r["role"] == "model" and pending is not None:
            pairs.append({
                "question": pending["question"],
                "answer": r["text"],
                "time": r["created_at"],
            })
            pending = None
    return pairs


async def handle_index(request: web.Request) -> web.Response:
    return web.Response(text=PAGE_HTML, content_type="text/html")


async def handle_history(request: web.Request) -> web.Response:
    init_data = request.query.get("initData", "")
    user_id = _user_id_from_initdata(init_data)
    if not user_id:
        return web.json_response({"error": "unauthorized"}, status=401)
    return web.json_response({"items": _build_pairs(user_id)})


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/history", handle_history)
    return app
