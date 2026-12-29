import asyncio
import json
import logging
from urllib.parse import parse_qs

from aiohttp import web
from aiogram.utils.web_app import check_webapp_signature

from app.config import settings
from app.handlers.chat import process_user_text
from app.services import db

logger = logging.getLogger(__name__)


PAGE_HTML = """<!DOCTYPE html>
<html lang="ru" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" id="metaTheme" content="#f4effe">
<title>Чат с ботом</title>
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
    padding:0 12px calc(112px + env(safe-area-inset-bottom));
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
  /* ------- chat timeline ------- */
  .msg-row{display:flex;margin:0 0 10px}
  .msg-row.user{justify-content:flex-end}
  .msg-row.bot{justify-content:flex-start}
  .msg-row.mid{justify-content:center;margin:12px 0}
  .bubble{
    max-width:86%;padding:10px 14px 12px;
    font-size:15.5px;line-height:1.58;white-space:pre-wrap;
  }
  .user .bubble{
    background:linear-gradient(135deg,var(--accent) 0%,var(--accent2) 130%);
    color:var(--on-accent);border-radius:20px 20px 7px 20px;
    box-shadow:0 8px 18px -10px var(--accent),inset 0 1px 0 var(--hi);
    font-weight:550;
  }
  .bot .bubble{
    background:linear-gradient(180deg,var(--card-hi),var(--card));
    color:var(--ink);border:1px solid var(--line);
    border-radius:20px 20px 20px 7px;
    box-shadow:var(--shadow),inset 0 1px 0 var(--hi);
  }
  .b-label{
    display:flex;align-items:center;gap:6px;margin-bottom:6px;
    color:var(--accent);font-size:11px;font-weight:750;
    letter-spacing:.1em;text-transform:uppercase;
  }
  .b-label .ic{color:var(--accent);animation:twinkle 3.2s ease-in-out infinite}
  .b-label.noanim .ic{animation:none}
  .media-line{display:flex;align-items:center;gap:8px;font-weight:650}
  .media-cap{margin-top:6px;white-space:pre-wrap}
  .pend{display:flex;align-items:center;gap:5px;margin-top:7px;font-size:12px;opacity:.85;font-weight:500}
  .chip{
    display:inline-flex;align-items:center;gap:7px;max-width:94%;
    background:var(--accent-soft);color:var(--btn-ink);
    border:1px solid var(--line);border-radius:999px;
    padding:8px 13px;font-size:13px;font-weight:600;line-height:1.4;text-align:center;
    box-shadow:inset 0 1px 0 var(--hi);
  }
  .chip .ic{color:var(--accent)}
  .state{
    background:linear-gradient(180deg,var(--card-hi),var(--card));
    border:1px solid var(--line);border-radius:22px;
    box-shadow:var(--shadow),inset 0 1px 0 var(--hi);
    text-align:center;color:var(--muted);
    padding:30px 18px;font-size:15.5px;line-height:1.55;margin-top:4px;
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
  .foot{
    color:var(--muted);font-size:12.5px;margin:18px 4px 0;line-height:1.45;
    display:flex;align-items:center;justify-content:center;gap:6px;text-align:center;
  }
  .foot .ic{color:var(--accent);animation:twinkle 3.2s ease-in-out infinite}
  /* ------- composer ------- */
  .jump-btn{
    position:fixed;left:50%;transform:translateX(-50%);z-index:30;
    bottom:calc(96px + env(safe-area-inset-bottom));
    min-height:44px;padding:0 16px;border-radius:999px;border:1px solid var(--line);
    background:linear-gradient(135deg,var(--accent),var(--accent2));
    color:var(--on-accent);font-size:14px;font-weight:650;font-family:inherit;
    display:inline-flex;align-items:center;gap:7px;cursor:pointer;
    box-shadow:0 10px 22px -10px var(--accent),inset 0 1px 0 var(--hi);
  }
  .composer{
    position:fixed;left:0;right:0;bottom:0;z-index:20;
    padding:10px 12px calc(10px + env(safe-area-inset-bottom));
    background:var(--header-bg);
    -webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);
    border-top:1px solid var(--line);
    box-shadow:inset 0 1px 0 var(--hi);
  }
  .composer-in{max-width:560px;margin:0 auto;display:flex;gap:10px;align-items:center}
  #msgInput{
    flex:1 1 auto;min-width:0;min-height:48px;
    border-radius:999px;border:1px solid var(--line);
    background:linear-gradient(180deg,var(--card-hi),var(--card));
    color:var(--ink);padding:0 18px;
    font-size:16px;font-family:inherit;
    box-shadow:inset 0 1px 0 var(--hi);
  }
  #msgInput::placeholder{color:var(--muted)}
  .send-btn{
    flex:0 0 auto;width:48px;height:48px;border-radius:50%;border:none;
    display:flex;align-items:center;justify-content:center;
    background:linear-gradient(135deg,var(--accent) 0%,var(--accent2) 55%,var(--accent) 100%);
    background-size:200% 200%;animation:gradShift 7s ease-in-out infinite alternate;
    color:var(--on-accent);cursor:pointer;
    box-shadow:0 8px 18px -8px var(--accent),inset 0 1px 0 var(--hi);
    transition:transform .12s ease;
  }
  .send-btn:active{transform:scale(.94)}
  .send-btn:disabled{opacity:.55}
  .hidden{display:none !important}
  button:focus-visible,input:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
  @media (prefers-reduced-motion:reduce){
    body::before,.logo-tile,.theme-btn,.send-btn,.b-label .ic,.foot .ic,.spinner{animation:none}
  }
  @media (max-width:360px){
    h1{font-size:17.5px}
    .subtitle{font-size:12px}
    .theme-btn{padding:0 12px;font-size:13.5px}
    .bubble{max-width:92%;padding:10px 12px 11px}
  }
  @media (min-width:600px){
    h1{font-size:21px}
    .bubble{font-size:16px}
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
    <symbol id="i-send" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
        <path d="M22 2 11 13"/>
        <path d="M22 2 15 22l-4-9-9-4z"/>
      </g>
    </symbol>
    <symbol id="i-mic" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <rect x="9" y="2" width="6" height="12" rx="3"/>
        <path d="M5 10v1a7 7 0 0 0 14 0v-1"/>
        <path d="M12 19v3"/>
      </g>
    </symbol>
    <symbol id="i-camera" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
        <circle cx="12" cy="13" r="4"/>
      </g>
    </symbol>
    <symbol id="i-doc" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <path d="M14 2v6h6"/>
        <path d="M16 13H8M16 17H8"/>
      </g>
    </symbol>
    <symbol id="i-bell" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>
        <path d="M13.7 21a2 2 0 0 1-3.4 0"/>
      </g>
    </symbol>
    <symbol id="i-check" viewBox="0 0 24 24">
      <path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M20 6 9 17l-5-5"/>
    </symbol>
    <symbol id="i-down" viewBox="0 0 24 24">
      <g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 5v14"/>
        <path d="m19 12-7 7-7-7"/>
      </g>
    </symbol>
  </defs>
</svg>

<div class="wrap">
  <header class="topbar">
    <div class="logo-tile"><svg class="ic" aria-hidden="true"><use href="#i-history"></use></svg></div>
    <div class="titlebox">
      <h1>Чат с ботом</h1>
      <p class="subtitle" id="subtitle">Полная копия чата · синхронизация…</p>
    </div>
    <button id="themeBtn" class="theme-btn" type="button" aria-label="Переключить светлую и тёмную тему">
      <span id="themeIco"><svg class="ic" aria-hidden="true"><use href="#i-moon"></use></svg></span><span id="themeLabel">Тёмная</span>
    </button>
  </header>

  <div class="actions">
    <button id="refreshBtn" class="action-btn" type="button"><svg class="ic ic-sm" aria-hidden="true"><use href="#i-refresh"></use></svg>Обновить</button>
    <span class="count" id="cnt">0 сообщений</span>
  </div>
  <p class="hint">Всё, что происходит в чате бота, — сразу здесь, и наоборот. Новые сообщения подгружаются сами.</p>

  <main id="list"><div class="state"><div class="spinner"></div>Загружаем чат…</div></main>
  <p class="foot"><svg class="ic ic-sm" aria-hidden="true"><use href="#i-sparkle"></use></svg>Сообщения из мини-аппа бот видит как обычные сообщения в чате</p>
</div>

<button id="jumpBtn" class="jump-btn hidden" type="button"><svg class="ic ic-sm" aria-hidden="true"><use href="#i-down"></use></svg>Новые сообщения</button>

<div class="composer">
  <form class="composer-in" id="composerForm">
    <input id="msgInput" type="text" autocomplete="off" enterkeyhint="send"
           placeholder="Сообщение боту…" aria-label="Сообщение боту">
    <button id="sendBtn" class="send-btn" type="submit" aria-label="Отправить">
      <svg class="ic" aria-hidden="true"><use href="#i-send"></use></svg>
    </button>
  </form>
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
  var STRIP = ['📌','🧪','💡','⚠️','📍','⏰','☀️','🌤','🌥','☁️','🌧','🌦','⛈','❄️','🌪','💨','💧','💦','🚿','🧴','🌱','🪴','🌿','🍃','🌾','🌸','🌼','🌻','🌞','🐛','🐜','🦠','🌡️','☔','🥒','🍅','🌶','🫑','🥬','🌽','🥕','🧄','🧅','🥔','🍆','🔎','⏭','⏹','⬅️','🔼','🔍','📊','📋','📝','🧫','⚗️','🧬','🔬','🌡','⭐','🔥','💚','💜','📜','🙋‍♀️','🏠','🔔','☀','⏰'];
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

  function plural(n, one, few, many){
    var m10 = n % 10, m100 = n % 100;
    if(m10 === 1 && m100 !== 11) return one;
    if(m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20)) return few;
    return many;
  }
  function icon(id, cls){
    return '<svg class="' + cls + '" aria-hidden="true"><use href="#' + id + '"></use></svg>';
  }

  var seen = {};
  var lastId = 0;
  var msgCount = 0;
  var initialLoaded = false;

  function setSubtitle(){
    var el = document.getElementById('subtitle');
    if(el){
      el.textContent = 'Синхронизировано с чатом · ' +
        new Date().toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'});
    }
  }
  function updateCount(){
    var el = document.getElementById('cnt');
    if(el) el.textContent = msgCount + ' ' + plural(msgCount, 'сообщение', 'сообщения', 'сообщений');
  }
  function nearBottom(){
    return (window.innerHeight + window.scrollY) >= (document.documentElement.scrollHeight - 160);
  }
  function scrollBottom(smooth){
    try{ window.scrollTo({top: document.documentElement.scrollHeight, behavior: smooth ? 'smooth' : 'auto'}); }catch(e){}
  }
  function hideJump(){ var j = document.getElementById('jumpBtn'); if(j) j.classList.add('hidden'); }
  function showJump(){ var j = document.getElementById('jumpBtn'); if(j) j.classList.remove('hidden'); }

  function evHTML(ev){
    var clean = cleanText(ev.text || '');
    var idAttr = ' data-id="' + ev.id + '"';
    if(ev.kind === 'action' || ev.kind === 'system'){
      var ic = ev.kind === 'action' ? 'i-check' : 'i-sparkle';
      return '<div class="msg-row mid"' + idAttr + '><span class="chip">' + icon(ic,'ic ic-sm') + '<span>' + esc(clean) + '</span></span></div>';
    }
    if(ev.direction === 'user'){
      if(ev.kind === 'voice'){
        return '<div class="msg-row user"' + idAttr + '><div class="bubble"><div class="media-line">' + icon('i-mic','ic') + '<span>Голосовое сообщение</span></div></div></div>';
      }
      if(ev.kind === 'photo'){
        var cap = (ev.meta && ev.meta.caption) ? cleanText(ev.meta.caption) : clean.split('[Фото]').join('').trim();
        var capHtml = cap ? '<div class="media-cap">' + esc(cap) + '</div>' : '';
        return '<div class="msg-row user"' + idAttr + '><div class="bubble"><div class="media-line">' + icon('i-camera','ic') + '<span>Фото</span></div>' + capHtml + '</div></div>';
      }
      return '<div class="msg-row user"' + idAttr + '><div class="bubble">' + esc(clean) + '</div></div>';
    }
    /* bot */
    var label = 'Бот', ic = 'i-sparkle', anim = '';
    if(ev.kind === 'reminder'){ label = 'Напоминание'; ic = 'i-bell'; anim = ' noanim'; }
    if(ev.kind === 'document'){ label = 'Документ'; ic = 'i-doc'; anim = ' noanim'; }
    return '<div class="msg-row bot"' + idAttr + '><div class="bubble"><div class="b-label' + anim + '">' + icon(ic,'ic ic-sm') + '<span>' + label + '</span></div>' + esc(clean) + '</div></div>';
  }

  function emptyHTML(){
    return '<div class="state"><div class="state-ico">' + icon('i-chat','ic ic-lg') + '</div>' +
      'Пока пусто.<br>Напишите что-нибудь боту — в чате или прямо здесь, внизу.</div>';
  }

  function appendEvents(items){
    var list = document.getElementById('list');
    var wasNear = nearBottom();
    var added = 0;
    items.forEach(function(ev){
      if(seen[ev.id]) return;
      seen[ev.id] = true;
      if(ev.id > lastId) lastId = ev.id;
      msgCount += 1;
      var cid = ev.meta && ev.meta.client_id;
      if(cid){
        var pend = document.getElementById('tmp-' + cid);
        if(pend) pend.remove();
      }
      list.insertAdjacentHTML('beforeend', evHTML(ev));
      added += 1;
    });
    if(added){
      updateCount();
      if(wasNear){ scrollBottom(true); hideJump(); } else { showJump(); }
    }
    return added;
  }

  async function fetchEvents(since){
    var url = since
      ? '/api/chat?since_id=' + encodeURIComponent(since) + '&initData=' + encodeURIComponent(tg ? tg.initData : '')
      : '/api/chat?initData=' + encodeURIComponent(tg ? tg.initData : '');
    var r = await fetch(url, {cache: 'no-store'});
    if(!r.ok) throw new Error('http ' + r.status);
    return await r.json();
  }

  function renderError(code){
    var box = document.getElementById('list');
    var text = (code === 401)
      ? 'Чат открывается только внутри Telegram.<br>Откройте мини-апп по кнопке «История запросов» в чате с ботом — по обычной ссылке в браузере он не загружается.'
      : 'Не удалось загрузить чат.<br>Проверьте интернет и нажмите «Повторить».';
    box.innerHTML = '<div class="state"><div class="state-ico">' + icon('i-history','ic ic-lg') + '</div>' + text +
      '<br><button id="retryBtn" class="action-btn" type="button">' + icon('i-refresh','ic ic-sm') + 'Повторить</button></div>';
    var retry = document.getElementById('retryBtn');
    if(retry) retry.addEventListener('click', function(){ tap(); loadInitial(); });
  }

  async function loadInitial(){
    var btn = document.getElementById('refreshBtn');
    if(btn) btn.disabled = true;
    try{
      var data = await fetchEvents(0);
      var items = (data && data.items) || [];
      seen = {}; lastId = 0; msgCount = items.length;
      var list = document.getElementById('list');
      if(!items.length){
        list.innerHTML = emptyHTML();
      }else{
        list.innerHTML = items.map(function(ev){
          seen[ev.id] = true;
          if(ev.id > lastId) lastId = ev.id;
          return evHTML(ev);
        }).join('');
      }
      initialLoaded = true;
      updateCount();
      setSubtitle();
      hideJump();
      scrollBottom(false);
    }catch(err){
      console.error(err);
      renderError(err && err.message && err.message.indexOf('401') > -1 ? 401 : 0);
    }finally{
      if(btn) btn.disabled = false;
    }
  }

  async function pollOnce(){
    if(document.hidden || !initialLoaded) return;
    try{
      var data = await fetchEvents(lastId);
      var items = (data && data.items) || [];
      if(items.length){
        if(!msgCount && document.querySelector('#list .state')){ loadInitial(); return; }
        appendEvents(items);
        setSubtitle();
      }
    }catch(err){
      /* transient network errors are silent — next poll retries */
    }
  }
  setInterval(pollOnce, 4000);

  var refreshBtn = document.getElementById('refreshBtn');
  if(refreshBtn){
    refreshBtn.addEventListener('click', function(){ tap(); loadInitial(); });
  }
  var jumpBtn = document.getElementById('jumpBtn');
  if(jumpBtn){
    jumpBtn.addEventListener('click', function(){ tap(); scrollBottom(true); hideJump(); });
  }
  window.addEventListener('scroll', function(){ if(nearBottom()) hideJump(); }, {passive: true});

  /* ------- sending from the Mini App (same path as the Telegram chat) ------- */
  var form = document.getElementById('composerForm');
  var input = document.getElementById('msgInput');
  var sendBtn = document.getElementById('sendBtn');

  function localChip(text){
    var list = document.getElementById('list');
    list.insertAdjacentHTML('beforeend',
      '<div class="msg-row mid"><span class="chip">' + icon('i-clock','ic ic-sm') + '<span>' + esc(text) + '</span></span></div>');
  }

  async function sendCurrent(){
    var text = input.value.trim();
    if(!text) return;
    var cid = 'c' + Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36);
    var list = document.getElementById('list');
    list.insertAdjacentHTML('beforeend',
      '<div class="msg-row user" id="tmp-' + cid + '"><div class="bubble">' + esc(cleanText(text)) +
      '<div class="pend">' + icon('i-clock','ic ic-sm') + '<span>Отправляется…</span></div></div></div>');
    input.value = '';
    scrollBottom(true);
    hideJump();
    if(sendBtn) sendBtn.disabled = true;
    try{
      var r = await fetch('/api/send?initData=' + encodeURIComponent(tg ? tg.initData : ''), {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text: text, client_id: cid})
      });
      if(!r.ok) throw new Error('http ' + r.status);
      tap();
      setTimeout(pollOnce, 1200);
      setTimeout(pollOnce, 3500);
      setTimeout(pollOnce, 8000);
    }catch(err){
      console.error(err);
      var pend = document.getElementById('tmp-' + cid);
      if(pend) pend.remove();
      input.value = text;
      localChip('Не отправилось. Нажмите «Обновить» и попробуйте ещё раз.');
      scrollBottom(true);
    }finally{
      if(sendBtn) sendBtn.disabled = false;
      try{ input.focus({preventScroll: true}); }catch(e){}
    }
  }

  if(form){
    form.addEventListener('submit', function(e){ e.preventDefault(); sendCurrent(); });
  }

  loadInitial();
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


def _get_user_id(request: web.Request) -> int | None:
    return _user_id_from_initdata(request.query.get("initData", ""))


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
    user_id = _get_user_id(request)
    if not user_id:
        return web.json_response({"error": "unauthorized"}, status=401)
    return web.json_response({"items": _build_pairs(user_id)})


async def handle_chat(request: web.Request) -> web.Response:
    user_id = _get_user_id(request)
    if not user_id:
        return web.json_response({"error": "unauthorized"}, status=401)
    since_raw = request.query.get("since_id")
    if since_raw is None:
        items = db.get_latest_chat_events(user_id, limit=200)
    else:
        try:
            since_id = int(since_raw)
        except ValueError:
            since_id = 0
        items = db.get_chat_events(user_id, since_id=since_id, limit=200)
    return web.json_response({"items": items})


async def handle_send(request: web.Request) -> web.Response:
    user_id = _get_user_id(request)
    if not user_id:
        return web.json_response({"error": "unauthorized"}, status=401)
    bot = request.app.get("bot")
    if bot is None:
        return web.json_response({"error": "bot_unavailable"}, status=503)
    try:
        payload = await request.json()
    except Exception:
        return web.json_response({"error": "bad_json"}, status=400)
    text = str((payload or {}).get("text", "")).strip()[:4000]
    client_id = str((payload or {}).get("client_id", ""))[:64] or None
    if not text:
        return web.json_response({"error": "empty_text"}, status=400)

    task = asyncio.create_task(
        process_user_text(bot, user_id, text, source="miniapp", client_id=client_id)
    )
    tasks = request.app.setdefault("send_tasks", set())
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return web.json_response({"ok": True, "client_id": client_id}, status=202)


def create_app() -> web.Application:
    app = web.Application()
    app["bot"] = None
    app["send_tasks"] = set()
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/history", handle_history)
    app.router.add_get("/api/chat", handle_chat)
    app.router.add_post("/api/send", handle_send)
    return app
