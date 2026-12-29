import json
import logging
from urllib.parse import parse_qs

from aiohttp import web
from aiogram.utils.web_app import check_webapp_signature

from app.config import settings
from app.services import db

logger = logging.getLogger(__name__)


PAGE_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>История запросов</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
  :root{
    --bg:#f4f6f4; --card:#ffffff; --ink:#1f2a22; --muted:#6b7a6e;
    --q:#eef6ee; --a:#fbfdfb; --line:#e3eae3; --accent:#3c8c4a;
  }
  *{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
  body{margin:0;background:var(--bg);color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    font-size:15px;line-height:1.5;padding:12px 12px 32px}
  header{position:sticky;top:0;background:var(--bg);padding:10px 4px 12px;
    font-size:18px;font-weight:700;display:flex;align-items:center;gap:8px;z-index:5}
  .hint{color:var(--muted);font-size:13px;margin:0 4px 14px}
  .item{background:var(--card);border:1px solid var(--line);border-radius:16px;
    padding:12px 14px;margin-bottom:14px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
  .q{background:var(--q);border-radius:12px;padding:9px 12px;margin-bottom:10px;
    font-weight:600;display:flex;gap:8px;align-items:flex-start}
  .a{background:var(--a);border-radius:12px;padding:9px 12px;white-space:pre-wrap}
  .time{color:var(--muted);font-size:12px;margin:8px 2px 0;text-align:right}
  .ico{flex:0 0 auto}
  .empty{text-align:center;color:var(--muted);padding:40px 16px;font-size:15px}
  .badge{display:inline-block;background:var(--accent);color:#fff;font-size:11px;
    font-weight:700;border-radius:8px;padding:2px 7px;margin-left:auto}
</style>
</head>
<body>
<header>📜 История запросов <span class="badge" id="cnt"></span></header>
<p class="hint">Здесь — все ваши вопросы боту и ответы нейронки. Свежие сверху.</p>
<div id="list"><p class="hint">Загрузка…</p></div>
<script>
  const tg = window.Telegram.WebApp;
  tg.ready();
  tg.expand();
  const initData = tg.initData;
  fetch('/api/history?initData=' + encodeURIComponent(initData))
    .then(r => r.ok ? r.json() : Promise.reject(r.status))
    .then(render)
    .catch(err => {
      document.getElementById('list').innerHTML =
        '<p class="empty">Не удалось загрузить историю.<br>Откройте из Telegram.</p>';
      console.error(err);
    });

  function esc(s){
    return (s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }
  function fmt(iso){
    if(!iso) return '';
    const d = new Date(iso);
    if(isNaN(d)) return '';
    return d.toLocaleString('ru-RU',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
  }
  function render(data){
    const items = (data.items||[]).slice().reverse();
    document.getElementById('cnt').textContent = items.length ? items.length : '';
    const box = document.getElementById('list');
    if(!items.length){
      box.innerHTML = '<p class="empty">Пока пусто.<br>Задайте вопрос боту в чате — он появится здесь.</p>';
      return;
    }
    box.innerHTML = items.map(it => `
      <div class="item">
        <div class="q"><span class="ico">🙋‍♀️</span><span>${esc(it.question)}</span></div>
        <div class="a">${esc(it.answer)}</div>
        <div class="time">${esc(fmt(it.time))}</div>
      </div>`).join('');
  }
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
