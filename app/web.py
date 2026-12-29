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
    --bg-grad:linear-gradient(180deg,#eee6ff 0%,#f8f4ff 55%,#f3efff 100%);
    --card:#ffffff;
    --ink:#3b2a5e;
    --muted:#7d6fa3;
    --q:#ece3ff;
    --a:#f7f2ff;
    --line:#ddcff9;
    --accent:#8a63d2;
    --accent-soft:#e9dfff;
    --btn:#efe8ff;
    --btn-ink:#4a3580;
    --header-bg:rgba(244,239,254,.94);
    --shadow:0 6px 18px rgba(122,84,199,.14);
    --meta:#f4effe;
  }
  html[data-theme="dark"]{
    color-scheme: dark;
    --bg:#19102f;
    --bg-grad:linear-gradient(180deg,#1b1233 0%,#241743 55%,#19102f 100%);
    --card:#2a1d4d;
    --ink:#f2ecff;
    --muted:#bdaedd;
    --q:#3a2a66;
    --a:#231640;
    --line:#4b3780;
    --accent:#a684e8;
    --accent-soft:#3b2a66;
    --btn:#382863;
    --btn-ink:#f0e9ff;
    --header-bg:rgba(25,16,47,.94);
    --shadow:0 8px 22px rgba(0,0,0,.35);
    --meta:#19102f;
  }
  *{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
  html{-webkit-text-size-adjust:100%}
  body{
    margin:0;min-height:100dvh;
    background:var(--bg);background-image:var(--bg-grad);
    color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    font-size:16px;line-height:1.55;
    padding:0 12px calc(28px + env(safe-area-inset-bottom));
    overflow-wrap:anywhere;
  }
  .wrap{max-width:560px;margin:0 auto;width:100%}
  .topbar{
    position:sticky;top:0;z-index:10;
    display:flex;align-items:center;gap:10px;
    margin:0 -12px;
    padding:calc(10px + env(safe-area-inset-top)) 12px 12px;
    background:var(--header-bg);
    -webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);
    border-bottom:1px solid var(--line);
  }
  .titlebox{flex:1 1 auto;min-width:0}
  h1{margin:0;font-size:20px;line-height:1.25;font-weight:750}
  .subtitle{margin:3px 0 0;font-size:13px;line-height:1.35;color:var(--muted)}
  .theme-btn{
    flex:0 0 auto;min-height:48px;min-width:48px;
    padding:0 14px;border-radius:999px;
    border:1px solid var(--line);background:var(--accent-soft);color:var(--btn-ink);
    font-size:15px;font-weight:650;font-family:inherit;
    display:inline-flex;align-items:center;gap:7px;cursor:pointer;
    box-shadow:var(--shadow);
  }
  .theme-btn:active{transform:scale(.97)}
  .actions{display:flex;align-items:center;gap:10px;margin:14px 2px 4px}
  .action-btn{
    min-height:48px;padding:0 18px;border-radius:14px;
    border:1px solid var(--line);background:var(--btn);color:var(--btn-ink);
    font-size:15px;font-weight:650;font-family:inherit;cursor:pointer;
    display:inline-flex;align-items:center;justify-content:center;gap:8px;
  }
  .action-btn:active{transform:scale(.98)}
  .action-btn:disabled{opacity:.55}
  .count{
    margin-left:auto;color:var(--muted);font-size:14px;font-weight:650;
    background:var(--card);border:1px solid var(--line);
    padding:9px 12px;border-radius:999px;white-space:nowrap;
  }
  .hint{color:var(--muted);font-size:13.5px;line-height:1.45;margin:6px 2px 14px}
  .item{
    background:var(--card);border:1px solid var(--line);border-radius:20px;
    padding:14px;margin:0 0 14px;box-shadow:var(--shadow);
  }
  .q{
    background:var(--q);border-radius:14px;padding:12px 14px;
    font-size:16px;font-weight:650;line-height:1.45;
    display:flex;gap:9px;align-items:flex-start;
  }
  .q .ico{flex:0 0 auto;font-size:18px;line-height:1.4}
  .a{
    background:var(--a);border-radius:14px;padding:12px 14px;margin-top:10px;
    font-size:15.5px;line-height:1.6;white-space:pre-wrap;
  }
  .time{color:var(--muted);font-size:12.5px;margin:10px 2px 0;text-align:right}
  .state{
    background:var(--card);border:1px solid var(--line);border-radius:20px;
    box-shadow:var(--shadow);text-align:center;color:var(--muted);
    padding:30px 18px;font-size:16px;line-height:1.5;
  }
  .state .action-btn{margin-top:16px;width:100%}
  .foot{color:var(--muted);font-size:12.5px;text-align:center;margin:20px 4px 0;line-height:1.45}
  button:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
  @media (max-width:360px){
    h1{font-size:18px}
    .subtitle{font-size:12.5px}
    .theme-btn{padding:0 12px;font-size:14px}
    .item{padding:12px}
    .q,.a{padding:11px 12px}
  }
  @media (min-width:600px){
    .item{padding:18px}
    h1{font-size:22px}
  }
</style>
</head>
<body>
<div class="wrap">
  <header class="topbar">
    <div class="titlebox">
      <h1>📜 История запросов</h1>
      <p class="subtitle" id="subtitle">Ваши вопросы и ответы бота</p>
    </div>
    <button id="themeBtn" class="theme-btn" type="button" aria-label="Переключить светлую и тёмную тему">
      <span id="themeIco">🌙</span><span id="themeLabel">Тёмная</span>
    </button>
  </header>

  <div class="actions">
    <button id="refreshBtn" class="action-btn" type="button">↻ Обновить</button>
    <span class="count" id="cnt">0 записей</span>
  </div>
  <p class="hint">Свежие — сверху. После нового вопроса боту нажмите «Обновить».</p>

  <main id="list"><p class="state">Загрузка…</p></main>
  <p class="foot">💜 Тема и оформление подстраиваются под телефон — всё видно и удобно нажимать.</p>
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
    if(ico) ico.textContent = dark ? '☀️' : '🌙';
    if(label) label.textContent = dark ? 'Светлая' : 'Тёмная';
    var meta = document.getElementById('metaTheme');
    var color = dark ? '#19102f' : '#f4effe';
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
      box.innerHTML = '<div class="state">Пока пусто.<br>Задайте вопрос боту в чате — он появится здесь.</div>';
      return;
    }
    box.innerHTML = items.map(function(it){
      return '<div class="item">' +
        '<div class="q"><span class="ico">🙋‍♀️</span><span>' + esc(it.question) + '</span></div>' +
        '<div class="a">' + esc(it.answer) + '</div>' +
        '<div class="time">' + esc(fmt(it.time)) + '</div>' +
        '</div>';
    }).join('');
  }

  function renderError(code){
    var box = document.getElementById('list');
    var text = (code === 401)
      ? 'История открывается только внутри Telegram.<br>Откройте мини-апп по закреплённой кнопке в чате с ботом — по обычной ссылке в браузере история не показывается.'
      : 'Не удалось загрузить историю.<br>Проверьте интернет и нажмите «Повторить».';
    box.innerHTML = '<div class="state">' + text +
      '<br><button id="retryBtn" class="action-btn" type="button">↻ Повторить</button></div>';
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
