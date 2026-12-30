#!/usr/bin/env python3
# ==============================================================================
# EN: nextcloud/notify.py - Nextcloud notifications in Telegram.
# RU: nextcloud/notify.py - уведомления Nextcloud в Telegram.
# ------------------------------------------------------------------------------
# EN: Events: uploads, changes, deletions, a detected virus.
#
#   How it works: every POLL_SEC it polls the Nextcloud activity API (apps/activity, OCS v2) as the user
#   NC_USER with an app password. New entries pile up while there is activity. The message goes out when
#   a poll comes back empty (the batch is over) or the batch has been growing for longer than MAX_WAIT_SEC.
#     📥 file_created - uploaded/created     ✏️ file_changed - changed
#     🗑 file_deleted - deleted               🦠 virus_detected (files_antivirus) - with sound
#   Why the activity API and not webhook_listeners: a virus only shows up in the activity stream
#   (files_antivirus has no event of its own), webhooks are delivered by cron (up to 5 minutes later),
#   while activity entries are written at once.
#
#   Cursor (the last activity_id) - STATE_DIR/last_id, saved after a successful send.
#   The first start without a cursor begins from now and does not send old entries.
#   Health: GET :HEALTH_PORT/health -> 200 if the last successful poll was at most 3 intervals + 30 s ago.
#   Python standard library only (python:3.15-alpine image).
#
#   Environment:
#     NC_URL (http://nextcloud), NC_HOST (cloud.example.com - the Host header, must be in trusted_domains;
#     empty - not set), NC_PUBLIC_URL (https://cloud.example.com - for links), NC_USER, NC_APP_PASSWORD,
#     TG_BOT_TOKEN, TG_CHAT_ID, HOST_LABEL (nextcloud), UI_LANG (en | ru), POLL_SEC (30), MAX_WAIT_SEC (300),
#     STATE_DIR (/state), HEALTH_PORT (8080),
#     DRY_RUN=1 - print messages instead of sending (testing), START_FROM=<id> - start from this id (testing).
#     TV_URL, TV_TOKEN, TV_FALLBACK_AFTER (600) - optional alert gateway.
#     If set, a batch goes to POST ${TV_URL}/v1/send (service nextcloud-notify; a virus is crit with sound,
#     everything else is a silent info) without our own footer: the gateway signs it. A rejected key (401/403)
#     sends directly at once; if the gateway is unreachable the batch waits (as when Telegram fails), and after
#     TV_FALLBACK_AFTER seconds it is sent directly with a "bypassed the gateway" note; 400/413 drop the batch
#     (a retry would not help).
#
#   Stop: SIGTERM or SIGINT sets the STOP flag, so the pause between polls ends at once, and a request that is
#   waiting for Nextcloud, the gateway or Telegram (up to 30 s) is dropped. In a container Python is PID 1, and
#   the kernel does not apply the default action of SIGTERM to PID 1: without a handler the container would wait
#   for its stop timeout and get SIGKILL. The cursor moves only after a send, so a batch that was not sent is not
#   lost: its entries are read again after the start. Exit code 0, "stopped" in the log.
# RU: События: загрузки, изменения, удаления, найденный вирус.
#
#   Как работает: раз в POLL_SEC опрашивает API активности Nextcloud (apps/activity, OCS v2) от пользователя
#   NC_USER с паролем приложения. Новые записи копятся, пока идёт активность. Сообщение уходит, когда
#   опрос вернулся пустым (пачка закончилась) или пачка копится дольше MAX_WAIT_SEC.
#     📥 file_created - загружено/создано    ✏️ file_changed - изменено
#     🗑 file_deleted - удалено               🦠 virus_detected (files_antivirus) - со звуком
#   Почему API активности, а не webhook_listeners: вирус виден только в ленте активности
#   (у files_antivirus нет своего события), webhook доставляет cron (до 5 минут позже),
#   а записи активности появляются сразу.
#
#   Курсор (последний activity_id) - STATE_DIR/last_id, сохраняется после удачной отправки.
#   Первый запуск без курсора начинает с текущего момента и старые записи не отправляет.
#   Состояние: GET :HEALTH_PORT/health -> 200, если последний удачный опрос был не больше 3 интервалов + 30 с назад.
#   Только стандартная библиотека Python (образ python:3.15-alpine).
#
#   Переменные окружения:
#     NC_URL (http://nextcloud), NC_HOST (cloud.example.com - заголовок Host, должен быть в trusted_domains;
#     пусто - не задаётся), NC_PUBLIC_URL (https://cloud.example.com - для ссылок), NC_USER, NC_APP_PASSWORD,
#     TG_BOT_TOKEN, TG_CHAT_ID, HOST_LABEL (nextcloud), UI_LANG (en | ru), POLL_SEC (30), MAX_WAIT_SEC (300),
#     STATE_DIR (/state), HEALTH_PORT (8080),
#     DRY_RUN=1 - печатать сообщения вместо отправки (проверка), START_FROM=<id> - начать с этого id (проверка).
#     TV_URL, TV_TOKEN, TV_FALLBACK_AFTER (600) - необязательный шлюз алертов.
#     Если задан, пачка идёт в POST ${TV_URL}/v1/send (service nextcloud-notify; вирус - crit со звуком,
#     всё остальное - тихий info) без нашей подписи: подписывает шлюз. Если ключ не принят (401/403),
#     отправляем сразу напрямую; если шлюз недоступен, пачка ждёт (как при сбое Telegram), а через
#     TV_FALLBACK_AFTER секунд уходит напрямую с пометкой «мимо шлюза»; при 400/413 пачка отбрасывается
#     (повтор не поможет).
#
#   Остановка: SIGTERM или SIGINT ставит флаг STOP, поэтому пауза между опросами сразу кончается, а запрос,
#   который ждёт Nextcloud, шлюз или Telegram (до 30 с), прерывается. В контейнере Python - это PID 1, а ядро
#   не применяет к PID 1 действие SIGTERM по умолчанию: без обработчика контейнер ждал бы своего таймаута
#   остановки и получал SIGKILL. Курсор сдвигается только после отправки, поэтому неотправленная пачка не
#   теряется: её записи читаются снова после запуска. Код возврата 0, в журнале "stopped".
# ==============================================================================
import base64
import contextlib
import html
import json
import os
import signal
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, HTTPServer

ENV = os.environ.get
NC_URL = ENV("NC_URL", "http://nextcloud").rstrip("/")
NC_HOST = ENV("NC_HOST", "")
NC_PUBLIC_URL = ENV("NC_PUBLIC_URL", "https://cloud.example.com").rstrip("/")
NC_USER = ENV("NC_USER", "")
NC_APP_PASSWORD = ENV("NC_APP_PASSWORD", "")
TG_BOT_TOKEN = ENV("TG_BOT_TOKEN", "")
TG_CHAT_ID = ENV("TG_CHAT_ID", "")
HOST_LABEL = ENV("HOST_LABEL", "nextcloud")
POLL_SEC = int(ENV("POLL_SEC", "30"))
MAX_WAIT_SEC = int(ENV("MAX_WAIT_SEC", "300"))
STATE_DIR = ENV("STATE_DIR", "/state")
HEALTH_PORT = int(ENV("HEALTH_PORT", "8080"))
DRY_RUN = ENV("DRY_RUN", "") == "1"
TV_URL = ENV("TV_URL", "").strip().rstrip("/")
TV_TOKEN = ENV("TV_TOKEN", "").strip()
TV_FALLBACK_AFTER = int(ENV("TV_FALLBACK_AFTER", "600") or 600)
START_FROM = ENV("START_FROM", "")

# EN: Message texts: (English, Russian). UI_LANG picks the column.
# RU: Тексты сообщений: (английский, русский). Столбец выбирает UI_LANG.
LANGS = ("en", "ru")
TEXTS = {
    "file_created": ("Uploaded", "Загружено"),
    "file_changed": ("Changed", "Изменено"),
    "file_deleted": ("Deleted", "Удалено"),
    "virus_detected": ("Virus found", "Найден вирус"),
    "upload_rejected": ("upload rejected", "загрузка отклонена"),
    "file": ("file {name}", "файл {name}"),
    "folder": ("folder", "папка"),
    "more": ("…and {n} more", "…и ещё {n}"),
    "in_dir": (" in {dir}", " в {dir}"),
    "total": (", {size} in total", ", всего {size}"),
    "cut": ("…(message cut)", "…(сообщение обрезано)"),
    "bypassed": ("⚠️ bypassed the gateway: unreachable for {min} min", "⚠️ мимо шлюза: недоступен {min} мин"),
    "units": (("B", "KB", "MB", "GB"), ("Б", "КБ", "МБ", "ГБ")),
}
_lang = 0


def set_lang(lang):
    """EN: Select the message language: "en" or "ru" (anything else falls back to English).
    RU: Выбирает язык сообщений: "en" или "ru" (для всего остального английский).
    """
    global _lang
    _lang = LANGS.index(lang) if lang in LANGS else 0


def t(key, **kw):
    s = TEXTS[key][_lang]
    return s.format(**kw) if kw else s


set_lang((ENV("UI_LANG", "en") or "en").strip().lower())

TYPES = {  # activity type -> (icon, with sound) · тип активности -> (значок, со звуком)
    "file_created": ("📥", False),
    "file_changed": ("✏️", False),
    "file_deleted": ("🗑", False),
    "virus_detected": ("🦠", True),
}
MAX_LINES = 15        # lines per type, then "…and N more" · строк на тип, дальше «…и ещё N»
TG_LIMIT = 3900       # margin below the Telegram limit of 4096 · запас до лимита Telegram 4096

AUTH = "Basic " + base64.b64encode(f"{NC_USER}:{NC_APP_PASSWORD}".encode()).decode()
health = {"last_ok": 0.0, "last_id": 0, "sent": 0, "errors": 0}
# EN: since when the gateway has not accepted the current batch (0 - it accepts)
# RU: с какого момента шлюз не принимает текущую пачку (0 - принимает)
gateway_fail_since = 0.0
STOP = threading.Event()   # SIGTERM or SIGINT came · пришёл SIGTERM или SIGINT
# EN: > 0: the main thread waits for the network (then a signal drops the request)
# RU: > 0: основной поток ждёт сеть (тогда сигнал прерывает запрос)
_net_depth = 0


class Stopping(BaseException):
    """EN: A stop during a network request. A BaseException, so `except Exception` of the poll loop does not catch it.
    RU: Остановка во время сетевого запроса. Это BaseException, поэтому `except Exception` цикла опроса его не ловит.
    """


@contextlib.contextmanager
def network():
    global _net_depth
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    _net_depth += 1
    try:
        yield
    finally:
        _net_depth -= 1


def on_signal(signum, frame):
    STOP.set()
    if _net_depth:
        raise Stopping(signal.Signals(signum).name)


def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def nc_request(method, path, body=None, headers=None):
    h = {"Authorization": AUTH, "OCS-APIRequest": "true", "Accept": "application/json"}
    if NC_HOST:
        h["Host"] = NC_HOST
    h.update(headers or {})
    req = urllib.request.Request(NC_URL + path, data=body, method=method, headers=h)
    try:
        with network(), urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        try:
            with network():
                return e.code, dict(e.headers or {}), e.read()
        finally:
            e.close()


def fetch_activities(since):
    """EN: New entries after `since` (ascending) and the new cursor.
    RU: Новые записи после `since` (по возрастанию) и новый курсор.
    """
    out, cursor = [], since
    for _ in range(20):  # at most 20 pages per poll · не больше 20 страниц за опрос
        q = urllib.parse.urlencode({"format": "json", "since": cursor, "sort": "asc", "limit": 100})
        st, hd, body = nc_request("GET", f"/ocs/v2.php/apps/activity/api/v2/activity/all?{q}")
        if st == 304:
            break
        if st != 200:
            raise RuntimeError(f"activity HTTP {st}")
        data = json.loads(body)["ocs"]["data"]
        if not data:
            break
        out.extend(data)
        last = {k.lower(): v for k, v in hd.items()}.get("x-activity-last-given")
        ids = [a["activity_id"] for a in data] + ([int(last)] if last else [])
        new_cursor = max(ids)
        if new_cursor <= cursor:
            break
        cursor = new_cursor
        if len(data) < 100:
            break
    return out, cursor


def latest_id():
    st, hd, body = nc_request("GET", "/ocs/v2.php/apps/activity/api/v2/activity/all?format=json&limit=1&sort=desc")
    if st == 304:
        return 0
    if st != 200:
        raise RuntimeError(f"activity HTTP {st}")
    first = {k.lower(): v for k, v in hd.items()}.get("x-activity-first-known")
    data = json.loads(body)["ocs"]["data"]
    return int(first) if first else (data[0]["activity_id"] if data else 0)


def file_size(path):
    """EN: Size of a file/folder (oc:size) and whether it is a folder, or None if it is already gone.
    RU: Размер файла/папки (oc:size) и папка ли это, или None, если его уже нет.
    """
    dav = f"/remote.php/dav/files/{urllib.parse.quote(NC_USER)}{urllib.parse.quote(path)}"
    body = (b'<?xml version="1.0"?><d:propfind xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns">'
            b'<d:prop><oc:size/><d:resourcetype/></d:prop></d:propfind>')
    try:
        st, _, resp = nc_request("PROPFIND", dav, body, {"Depth": "0", "Content-Type": "application/xml"})
        if st != 207:
            return None
        root = ET.fromstring(resp)
        size = root.find(".//{http://owncloud.org/ns}size")
        is_dir = root.find(".//{DAV:}collection") is not None
        return (int(size.text) if size is not None and size.text else 0), is_dir
    except Exception:
        return None


def human(n):
    units = TEXTS["units"][_lang]
    for unit in units:
        if n < 1024 or unit == units[-1]:
            s = f"{n:.0f} {unit}" if unit == units[0] else f"{n:.1f} {unit}"
            return s.replace(".", ",") if _lang == 1 else s
        n /= 1024


def dir_link(path):
    d = path.rsplit("/", 1)[0] or "/"
    url = f"{NC_PUBLIC_URL}/apps/files/files?dir={urllib.parse.quote(d)}"
    return f'<a href="{html.escape(url)}">{html.escape(d)}</a>'


def build_message(acts):
    """EN: Group entries by type; a file created and changed right away is shown only as uploaded.
    RU: Группирует записи по типу; файл, который создан и сразу изменён, показан только как загруженный.
    """
    groups = {ty: {} for ty in TYPES}  # type -> {path: extra text} · тип -> {путь: дополнительный текст}
    viruses = []
    for a in acts:
        ty = a.get("type")
        if ty not in TYPES:
            continue
        if ty == "virus_detected":
            name = a.get("object_name") or ""
            rich = a.get("subject_rich") or []
            params = rich[1] if len(rich) > 1 and isinstance(rich[1], dict) else {}
            virus = (params.get("virus") or {}).get("name") or a.get("subject") or "?"
            # EN: Nextcloud does not keep the name of a file being uploaded
            # RU: Nextcloud не сохраняет имя файла, который ещё загружается
            upload = ".part" in name or ".ocTransferId" in name
            where = t("upload_rejected") if upload else t("file", name=html.escape(name))
            viruses.append(f"<code>{html.escape(virus)}</code> — {where}")
            continue
        objs = a.get("objects") or {}
        paths = list(objs.values()) if isinstance(objs, dict) else list(objs)
        if not any(paths) and a.get("object_name"):
            paths = [a["object_name"]]
        for p in paths:
            if p:
                groups[ty][p] = ""
    for p in list(groups["file_changed"]):
        if p in groups["file_created"]:
            del groups["file_changed"][p]

    sections, sound = [], False
    for ty, (icon, loud) in TYPES.items():
        title = t(ty)
        if ty == "virus_detected":
            if viruses:
                sound = True
                lines = [f"   • {v}" for v in viruses[:MAX_LINES]]
                sections.append(f"{icon} <b>{title} ({len(viruses)})</b>\n" + "\n".join(lines))
            continue
        items = groups[ty]
        if not items:
            continue
        sound = sound or loud
        # EN: by folder: one folder -> "in /dir" in the heading, several -> a 📁 subheading for each
        # RU: по папкам: одна папка -> «в /dir» в заголовке, несколько -> подзаголовок 📁 для каждой
        by_dir = {}
        for p in sorted(items):
            by_dir.setdefault(p.rsplit("/", 1)[0] or "/", []).append(p)
        lines, total, shown = [], 0, 0
        for d, paths in by_dir.items():
            if len(by_dir) > 1:
                lines.append(f"   📁 {dir_link(paths[0])}")
            for p in paths:
                if shown >= MAX_LINES:
                    break
                extra = ""
                if ty != "file_deleted":
                    info = file_size(p)
                    if info:
                        size, is_dir = info
                        total += 0 if is_dir else size
                        extra = f" — {t('folder')}" if is_dir else f" — {human(size)}"
                indent = "      " if len(by_dir) > 1 else "   "
                lines.append(f"{indent}• {html.escape(p.rsplit('/', 1)[-1] or p)}{extra}")
                shown += 1
        if len(items) > shown:
            lines.append("   " + t("more", n=len(items) - shown))
        head = f"{icon} <b>{title} ({len(items)})</b>"
        if len(by_dir) == 1:
            head += t("in_dir", dir=dir_link(next(iter(by_dir.values()))[0]))
        if total and ty == "file_created":
            head += t("total", size=human(total))
        sections.append(head + "\n" + "\n".join(lines))
    if not sections:
        return None, False
    text = "\n\n".join(sections)
    if len(text) > TG_LIMIT:
        text = text[:TG_LIMIT].rsplit("\n", 1)[0] + "\n   " + t("cut")
    return text, sound


def footer():
    return f"<i>☁️ {html.escape(NC_HOST or NC_PUBLIC_URL)} · 🖥 {html.escape(HOST_LABEL)}</i>"


def gateway_post(text, sound):
    """EN: POST to the gateway: the HTTP status code, 0 - no answer.
    RU: POST в шлюз: код статуса HTTP, 0 - нет ответа.
    """
    body = json.dumps({"service": "nextcloud-notify", "text": text, "level": "crit" if sound else "info",
                       "silent": not sound}, ensure_ascii=False).encode()
    req = urllib.request.Request(TV_URL + "/v1/send", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + TV_TOKEN})
    try:
        with network(), urllib.request.urlopen(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        e.close()
        return e.code
    except Exception:
        return 0


def tg_send(text, sound):
    """EN: `text` has no footer. True - delivered (or dropped for good), False - retry the batch later.
    RU: `text` без подписи. True - доставлено (или отброшено насовсем), False - повторить пачку позже.
    """
    global gateway_fail_since
    if DRY_RUN:
        print("----- DRY_RUN, with sound" if sound else "----- DRY_RUN, silent")
        print(text + "\n\n" + footer())
        print("-----", flush=True)
        return True
    note = ""
    if TV_URL and TV_TOKEN:
        code = gateway_post(text, sound)
        if 200 <= code < 300:
            gateway_fail_since = 0.0
            return True
        if code in (400, 413):
            log(f"[ERROR] the gateway rejected the batch: HTTP {code} - skipping it")
            gateway_fail_since = 0.0
            return True
        if code in (401, 403):
            log(f"[WARN] the gateway did not accept TV_TOKEN (HTTP {code}) - sending directly")
        else:
            now = time.time()
            gateway_fail_since = gateway_fail_since or now
            waited = now - gateway_fail_since
            if waited < TV_FALLBACK_AFTER or not (TG_BOT_TOKEN and TG_CHAT_ID):
                log(f"[WARN] the gateway is unreachable (HTTP {code or 'no answer'}), the batch waits")
                return False
            note = "\n<i>" + t("bypassed", min=int(waited // 60)) + "</i>"
        if not (TG_BOT_TOKEN and TG_CHAT_ID):
            log("[ERROR] the gateway did not accept the key and there is no bot to send directly - batch skipped")
            return True
    text = text + "\n\n" + footer() + note
    data = urllib.parse.urlencode({
        "chat_id": TG_CHAT_ID, "text": text, "parse_mode": "HTML",
        "disable_web_page_preview": "true", "disable_notification": "false" if sound else "true",
    }).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage", data=data)
    try:
        with network(), urllib.request.urlopen(req, timeout=30) as r:
            if r.status == 200:
                gateway_fail_since = 0.0
            return r.status == 200
    except urllib.error.HTTPError as e:
        try:
            with network():
                log(f"[ERROR] Telegram HTTP {e.code}: {e.read()[:200]!r}")
        finally:
            e.close()
    except Exception as e:
        # EN: network: never print the token from the error text
        # RU: сеть: никогда не печатать токен из текста ошибки
        log(f"[ERROR] Telegram: {type(e).__name__}")
    return False


def read_cursor():
    try:
        with open(os.path.join(STATE_DIR, "last_id")) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def save_cursor(v):
    tmp = os.path.join(STATE_DIR, "last_id.tmp")
    with open(tmp, "w") as f:
        f.write(str(v))
    os.replace(tmp, os.path.join(STATE_DIR, "last_id"))


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        ok = time.time() - health["last_ok"] <= 3 * POLL_SEC + 30
        body = json.dumps({"ok": ok, **health}).encode()
        self.send_response(200 if ok and self.path.startswith("/health") else 503)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def main():
    missing = [k for k in ("NC_USER", "NC_APP_PASSWORD") if not ENV(k)]
    if not DRY_RUN and not (TV_URL and TV_TOKEN):
        missing += [k for k in ("TG_BOT_TOKEN", "TG_CHAT_ID") if not ENV(k)]
    if missing:
        log("[ERROR] not set:", ", ".join(missing))
        sys.exit(2)
    os.makedirs(STATE_DIR, exist_ok=True)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, on_signal)
    httpd = HTTPServer(("0.0.0.0", HEALTH_PORT), Health)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    pending = []
    left = lambda: f"; {len(pending)} entries not sent yet will come after the start" if pending else ""
    try:
        run(pending)
    except Stopping as e:
        log(f"stopped ({e} during a network request){left()}")
    else:
        log(f"stopped{left()}")
    finally:
        httpd.shutdown()
        httpd.server_close()
    return 0


def run(pending):
    """EN: The poll loop until STOP. pending - the list of entries not sent yet, shared with main for the stop line.
    RU: Цикл опроса до STOP. pending - список ещё не отправленных записей, общий с main для строки об остановке.
    """
    committed = int(START_FROM) if START_FROM else read_cursor()
    while committed is None:
        if STOP.is_set():
            return
        try:
            committed = latest_id()
            save_cursor(committed)
            log(f"first start: beginning at activity_id {committed}, old entries are not sent")
        except Exception as e:
            log(f"[WARN] Nextcloud is unreachable: {e}")
            STOP.wait(POLL_SEC)
    log(f"start: cursor {committed}, poll every {POLL_SEC} s, Nextcloud {NC_URL} (Host {NC_HOST or '-'})"
        + (", DRY_RUN" if DRY_RUN else "") + (f", gateway {TV_URL}" if TV_URL and TV_TOKEN else ""))

    fetched, pending_since = committed, 0.0
    while not STOP.is_set():
        try:
            acts, fetched = fetch_activities(fetched)
            health["last_ok"], health["last_id"] = time.time(), fetched
            relevant = [a for a in acts if a.get("type") in TYPES]
            if relevant:
                if not pending:
                    pending_since = time.time()
                pending.extend(relevant)
            # EN: the batch is over (a poll without new events) or has been growing too long -> send it
            # RU: пачка закончилась (опрос без новых событий) или копится слишком долго -> отправляем
            if pending and (not relevant or time.time() - pending_since >= MAX_WAIT_SEC):
                text, sound = build_message(pending)
                if text is None or tg_send(text, sound):
                    health["sent"] += 1 if text else 0
                    log(f"sent: {len(pending)} entries, cursor {fetched}")
                    pending.clear()
                    committed = fetched
                    save_cursor(committed)
            elif not pending and fetched != committed:
                # EN: only unrelated entries (calendar, security)
                # RU: только посторонние записи (календарь, безопасность)
                committed = fetched
                save_cursor(committed)
        except Exception as e:
            health["errors"] += 1
            log(f"[WARN] poll: {type(e).__name__}: {e}")
        STOP.wait(POLL_SEC)


if __name__ == "__main__":
    sys.exit(main())
