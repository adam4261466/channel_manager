from __future__ import annotations

if __name__ == "__main__" and __package__ is None:
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
    __package__ = "channels_manager"

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import manager, reports
from .db import DEFAULT_DB_PATH
from .models import CONTENT_STATUSES, IDEA_STATUSES, PLATFORMS, POSTING_GUIDANCE, QUALITY_CHECKLIST


def _json(handler: BaseHTTPRequestHandler, status: int, payload: Any) -> None:
    body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def _read_json(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0") or "0")
    raw = handler.rfile.read(length) if length else b"{}"
    if not raw:
        return {}
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object")
    return data


def _int(value: str | None) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


class Handler(BaseHTTPRequestHandler):
    db_path: str = str(DEFAULT_DB_PATH)

    def log_message(self, fmt: str, *args: Any) -> None:
        # quieter default; keep errors visible
        if args and str(args[1]) != "200":
            super().log_message(fmt, *args)

    def do_GET(self) -> None:  # noqa: N802
        try:
            self._handle_get()
        except Exception as e:  # noqa: BLE001
            _json(self, 500, {"error": str(e)})

    def do_POST(self) -> None:  # noqa: N802
        try:
            self._handle_post()
        except (ValueError, KeyError) as e:
            _json(self, 400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            _json(self, 500, {"error": str(e)})

    def _handle_get(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}
        db = self.db_path

        if path == "/" or path == "/index.html":
            body = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/health":
            return _json(self, 200, {"ok": True, "db": db})

        if path == "/api/accounts":
            return _json(self, 200, manager.list_accounts(platform=qs.get("platform"), db_path=db))

        if path == "/api/ideas":
            return _json(self, 200, manager.list_ideas(
                account_id=_int(qs.get("account_id")),
                platform=qs.get("platform"),
                status=qs.get("status"),
                pillar=qs.get("pillar"),
                limit=int(qs.get("limit") or 200),
                db_path=db,
            ))

        if path == "/api/content":
            return _json(self, 200, manager.list_content(
                account_id=_int(qs.get("account_id")),
                platform=qs.get("platform"),
                status=qs.get("status"),
                pillar=qs.get("pillar"),
                scheduled_from=qs.get("scheduled_from"),
                scheduled_to=qs.get("scheduled_to"),
                limit=int(qs.get("limit") or 500),
                db_path=db,
            ))

        if path.startswith("/api/content/"):
            content_id = int(path.rsplit("/", 1)[-1])
            item = manager.get_content(content_id, db_path=db)
            if item is None:
                return _json(self, 404, {"error": "not_found", "id": content_id})
            return _json(self, 200, item)

        if path == "/api/metrics":
            cid = qs.get("content_id")
            if not cid:
                return _json(self, 400, {"error": "content_id is required"})
            return _json(self, 200, manager.list_metrics(int(cid), db_path=db))

        if path == "/api/reports/weekly":
            return _json(self, 200, reports.weekly_report(platform=qs.get("platform"), account_id=_int(qs.get("account_id")), db_path=db))
        if path == "/api/reports/monthly":
            return _json(self, 200, reports.monthly_report(platform=qs.get("platform"), account_id=_int(qs.get("account_id")), db_path=db))
        if path == "/api/reports/mix":
            return _json(self, 200, reports.content_mix_report(platform=qs.get("platform"), account_id=_int(qs.get("account_id")), days=int(qs.get("days") or 30), db_path=db))

        if path == "/api/checklist":
            platform = qs.get("platform")
            if platform not in QUALITY_CHECKLIST:
                return _json(self, 400, {"error": "platform must be youtube or tiktok"})
            return _json(self, 200, {"platform": platform, "checklist": QUALITY_CHECKLIST[platform]})

        if path == "/api/guidance":
            platform = qs.get("platform")
            if platform:
                if platform not in POSTING_GUIDANCE:
                    return _json(self, 400, {"error": "unknown platform"})
                return _json(self, 200, {"platform": platform, "guidance": POSTING_GUIDANCE[platform]})
            return _json(self, 200, POSTING_GUIDANCE)

        if path == "/api/meta":
            return _json(self, 200, {
                "platforms": list(PLATFORMS),
                "content_statuses": list(CONTENT_STATUSES),
                "idea_statuses": list(IDEA_STATUSES),
            })

        _json(self, 404, {"error": "not_found", "path": path})

    def _handle_post(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        db = self.db_path
        data = _read_json(self)

        if path == "/api/accounts":
            item = manager.add_account(db_path=db, **data)
            return _json(self, 201, item)

        if path == "/api/ideas":
            item = manager.add_idea(db_path=db, **data)
            return _json(self, 201, item)

        if path.startswith("/api/ideas/"):
            idea_id = int(path.rsplit("/", 1)[-1])
            item = manager.update_idea(idea_id, db_path=db, **data)
            return _json(self, 200, item)

        if path == "/api/content":
            item = manager.add_content(db_path=db, **data)
            return _json(self, 201, item)

        if path.startswith("/api/content/") and path.endswith("/status"):
            content_id = int(path.split("/")[-2])
            item = manager.set_status(content_id, db_path=db, **data)
            return _json(self, 200, item)

        if path.startswith("/api/content/"):
            content_id = int(path.rsplit("/", 1)[-1])
            item = manager.update_content(content_id, db_path=db, **data)
            return _json(self, 200, item)

        if path == "/api/metrics":
            content_id = data.pop("content_id", None)
            if content_id is None:
                return _json(self, 400, {"error": "content_id is required"})
            item = manager.add_metric(int(content_id), db_path=db, **data)
            return _json(self, 201, item)

        _json(self, 404, {"error": "not_found", "path": path})


def serve(*, host: str = "127.0.0.1", port: int = 8765, db_path: str | Path = DEFAULT_DB_PATH) -> None:
    Handler.db_path = str(db_path)
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Channels Manager UI running at http://{host}:{port}")
    print(f"Using DB: {Handler.db_path}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Run Channels Manager web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    args = parser.parse_args(argv)
    serve(host=args.host, port=args.port, db_path=args.db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


INDEX_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Channels Manager</title>
  <style>
    :root { --bg:#f6f7fb; --card:#fff; --line:#d9dde7; --text:#1f2937; --muted:#6b7280; --accent:#2563eb; --bad:#dc2626; --good:#16a34a; }
    * { box-sizing: border-box; }
    body { margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background:var(--bg); color:var(--text); }
    header { padding:16px 20px; background:#fff; border-bottom:1px solid var(--line); display:flex; gap:16px; align-items:center; flex-wrap:wrap; }
    header h1 { margin:0; font-size:20px; }
    header .sub { color:var(--muted); font-size:13px; }
    nav { display:flex; gap:8px; padding:12px 20px; background:#fff; border-bottom:1px solid var(--line); position:sticky; top:0; }
    nav button { padding:8px 12px; border:1px solid var(--line); background:#fff; border-radius:6px; cursor:pointer; }
    nav button.active { background:var(--accent); color:#fff; border-color:var(--accent); }
    main { padding:20px; max-width:1400px; margin:0 auto; }
    .panel { display:none; }
    .panel.active { display:block; }
    .grid { display:grid; grid-template-columns: 360px 1fr; gap:16px; align-items:start; }
    @media (max-width: 1000px) { .grid { grid-template-columns: 1fr; } }
    .card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:16px; }
    .card h2 { margin:0 0 12px 0; font-size:16px; }
    label { display:block; font-size:12px; color:var(--muted); margin:8px 0 4px; }
    input, select, textarea { width:100%; padding:8px; border:1px solid var(--line); border-radius:6px; font:inherit; background:#fff; }
    textarea { min-height:70px; resize:vertical; }
    .row { display:flex; gap:8px; }
    .row > * { flex:1; }
    .actions { margin-top:12px; display:flex; gap:8px; flex-wrap:wrap; }
    button.primary { background:var(--accent); color:#fff; border:none; padding:9px 14px; border-radius:6px; cursor:pointer; }
    button.secondary { background:#fff; color:var(--text); border:1px solid var(--line); padding:9px 14px; border-radius:6px; cursor:pointer; }
    table { width:100%; border-collapse:collapse; font-size:13px; }
    th, td { padding:8px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }
    th { color:var(--muted); font-weight:600; }
    .muted { color:var(--muted); }
    .pill { display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; background:#eef2ff; color:#3730a3; }
    .status-draft { background:#f3f4f6; color:#374151; }
    .status-scheduled { background:#fef3c7; color:#92400e; }
    .status-published { background:#dcfce7; color:#166534; }
    .status-failed { background:#fee2e2; color:#991b1b; }
    .error { color:var(--bad); margin-top:8px; font-size:13px; white-space:pre-wrap; }
    .ok { color:var(--good); margin-top:8px; font-size:13px; }
    pre { background:#f8fafc; border:1px solid var(--line); padding:12px; border-radius:6px; overflow:auto; font-size:12px; }
    .toolbar { display:flex; gap:8px; margin-bottom:10px; flex-wrap:wrap; align-items:end; }
    .toolbar .field { min-width:140px; }
    .small { font-size:12px; color:var(--muted); }
    .linkbtn { background:none; border:none; color:var(--accent); cursor:pointer; padding:0; font:inherit; }
  </style>
</head>
<body>
  <header>
    <h1>Channels Manager</h1>
    <div class="sub">Local content manager for YouTube & TikTok (calendar / ideas / reports) &middot; DB: <span id="dbPath"></span></div>
  </header>
  <nav>
    <button data-tab="accounts" class="active">Accounts</button>
    <button data-tab="ideas">Ideas</button>
    <button data-tab="content">Content</button>
    <button data-tab="reports">Reports</button>
  </nav>
  <main>
    <section id="tab-accounts" class="panel active">
      <div class="grid">
        <div class="card">
          <h2>Add account</h2>
          <label>Name</label><input id="a_name" placeholder="Main YT" />
          <label>Platform</label>
          <select id="a_platform"><option value="youtube">youtube</option><option value="tiktok">tiktok</option></select>
          <label>Profile path (separate per account)</label><input id="a_profile" placeholder=".\profiles\youtube-main" />
          <label>Handle</label><input id="a_handle" placeholder="@channel" />
          <div class="row">
            <div><label>Timezone</label><input id="a_tz" value="UTC" /></div>
            <div><label>Niche</label><input id="a_niche" placeholder="education" /></div>
          </div>
          <label>Audience</label><input id="a_audience" placeholder="who it's for" />
          <label>Goal</label><input id="a_goal" placeholder="+10k subs in 90 days" />
          <label>Notes</label><textarea id="a_notes"></textarea>
          <div class="actions"><button class="primary" onclick="addAccount()">Add account</button></div>
          <div id="a_msg"></div>
        </div>
        <div class="card">
          <h2>Accounts</h2>
          <div class="actions" style="margin-top:0;margin-bottom:10px;"><button class="secondary" onclick="loadAccounts()">Refresh</button></div>
          <div id="accountsTable" class="muted">Loading...</div>
        </div>
      </div>
    </section>

    <section id="tab-ideas" class="panel">
      <div class="grid">
        <div class="card">
          <h2>Add idea</h2>
          <label>Title</label><input id="i_title" placeholder="3 mistakes beginners make" />
          <div class="row">
            <div><label>Platform</label><select id="i_platform"><option value="">(any)</option><option value="youtube">youtube</option><option value="tiktok">tiktok</option></select></div>
            <div><label>Account ID</label><input id="i_account" type="number" min="1" /></div>
          </div>
          <div class="row">
            <div><label>Pillar</label><input id="i_pillar" placeholder="proven / variation / experiment" /></div>
            <div><label>Format</label><input id="i_format" placeholder="longform / short / ..." /></div>
          </div>
          <label>Hook</label><input id="i_hook" placeholder="Stop doing this..." />
          <label>Angle</label><input id="i_angle" />
          <div class="row">
            <div><label>Status</label><select id="i_status"><option>new</option><option>planned</option><option>used</option><option>dropped</option></select></div>
            <div><label>Priority (1=high)</label><input id="i_priority" type="number" value="3" /></div>
          </div>
          <label>Source / Notes</label><textarea id="i_notes"></textarea>
          <div class="actions"><button class="primary" onclick="addIdea()">Add idea</button></div>
          <div id="i_msg"></div>
        </div>
        <div class="card">
          <h2>Idea bank</h2>
          <div class="toolbar">
            <div class="field"><label>Status</label><select id="if_status"><option value="">all</option><option>new</option><option>planned</option><option>used</option><option>dropped</option></select></div>
            <div class="field"><label>Platform</label><select id="if_platform"><option value="">all</option><option>youtube</option><option>tiktok</option></select></div>
            <div class="field"><label>&nbsp;</label><button class="secondary" onclick="loadIdeas()">Refresh</button></div>
          </div>
          <div id="ideasTable" class="muted">Loading...</div>
        </div>
      </div>
    </section>

    <section id="tab-content" class="panel">
      <div class="grid">
        <div class="card">
          <h2 id="contentFormTitle">Add content item</h2>
          <input type="hidden" id="c_id" />
          <div class="row">
            <div><label>Platform</label><select id="c_platform" onchange="togglePlatformFields()"><option value="youtube">youtube</option><option value="tiktok">tiktok</option></select></div>
            <div><label>Status</label><select id="c_status"><option>draft</option><option>scheduled</option><option>published</option><option>failed</option><option>idea</option><option>script</option><option>recorded</option><option>edited</option><option>review</option></select></div>
          </div>
          <div class="row">
            <div><label>Account ID</label><input id="c_account" type="number" min="1" /></div>
            <div><label>Idea ID</label><input id="c_idea" type="number" min="1" /></div>
          </div>
          <div class="row">
            <div><label>Pillar</label><input id="c_pillar" placeholder="proven/variation/experiment" /></div>
            <div><label>Format</label><input id="c_format" placeholder="longform/short" /></div>
          </div>
          <label>Video path</label><input id="c_video" placeholder="D:\videos\file.mp4" />
          <div class="row">
            <div><label>Scheduled at (ISO)</label><input id="c_scheduled" placeholder="2026-12-10T18:00:00" /></div>
            <div><label>Timezone</label><input id="c_tz" placeholder="Europe/Paris" /></div>
          </div>
          <div class="row">
            <div><label>Visibility</label><input id="c_visibility" placeholder="public/private/scheduled..." /></div>
            <div><label>Language</label><input id="c_language" placeholder="en" /></div>
          </div>

          <div id="ytFields">
            <label>Title (YouTube)</label><input id="c_title" />
            <label>Description</label><textarea id="c_description"></textarea>
            <label>Tags (comma-separated)</label><input id="c_tags" />
            <div class="row">
              <div><label>Thumbnail path</label><input id="c_thumb" /></div>
              <div><label>Playlist</label><input id="c_playlist" /></div>
            </div>
            <div class="row">
              <div><label>Category</label><input id="c_category" placeholder="Education" /></div>
              <div><label>Comments setting</label><input id="c_comments_setting" placeholder="on/off/hold_for_review" /></div>
            </div>
            <div class="row">
              <div><label>Made for kids</label><select id="c_kids"><option value="">(unset)</option><option value="true">true</option><option value="false">false</option></select></div>
              <div><label>Altered content</label><select id="c_altered"><option value="">(unset)</option><option value="true">true</option><option value="false">false</option></select></div>
            </div>
            <label>Subtitles path (optional)</label><input id="c_subs" />
          </div>

          <div id="ttFields" style="display:none">
            <label>Caption (TikTok)</label><textarea id="c_caption"></textarea>
            <label>Hashtags (comma-separated)</label><input id="c_hashtags" placeholder="#tips,#learn" />
            <label>Mentions (comma-separated)</label><input id="c_mentions" placeholder="@someone" />
            <label>Cover path</label><input id="c_cover" />
            <div class="row">
              <div><label>Allow comments</label><select id="c_allow_comments"><option value="">(unset)</option><option value="true">true</option><option value="false">false</option></select></div>
              <div><label>Allow duet</label><select id="c_allow_duet"><option value="">(unset)</option><option value="true">true</option><option value="false">false</option></select></div>
            </div>
            <div class="row">
              <div><label>Allow stitch</label><select id="c_allow_stitch"><option value="">(unset)</option><option value="true">true</option><option value="false">false</option></select></div>
              <div><label>AI-generated content</label><select id="c_ai"><option value="">(unset)</option><option value="true">true</option><option value="false">false</option></select></div>
            </div>
          </div>

          <label>Hook / notes / owner</label>
          <input id="c_hook" placeholder="Hook" />
          <div class="row">
            <div><label>Owner</label><input id="c_owner" /></div>
            <div><label>Result link</label><input id="c_result" placeholder="https://..." /></div>
          </div>
          <label>Notes / error message</label><textarea id="c_notes"></textarea>
          <div class="actions">
            <button class="primary" onclick="saveContent()">Save content</button>
            <button class="secondary" onclick="resetContentForm()">Clear</button>
          </div>
          <div id="c_msg"></div>
        </div>
        <div class="card">
          <h2>Content calendar</h2>
          <div class="toolbar">
            <div class="field"><label>Platform</label><select id="cf_platform"><option value="">all</option><option>youtube</option><option>tiktok</option></select></div>
            <div class="field"><label>Status</label><select id="cf_status"><option value="">all</option><option>draft</option><option>scheduled</option><option>published</option><option>failed</option><option>review</option></select></div>
            <div class="field"><label>&nbsp;</label><button class="secondary" onclick="loadContent()">Refresh</button></div>
          </div>
          <div id="contentTable" class="muted">Loading...</div>
          <div id="contentDetail" style="margin-top:12px;"></div>
        </div>
      </div>
    </section>

    <section id="tab-reports" class="panel">
      <div class="card">
        <h2>Reports & guidance</h2>
        <div class="toolbar">
          <div class="field"><label>Platform</label><select id="r_platform"><option value="">all</option><option value="youtube">youtube</option><option value="tiktok">tiktok</option></select></div>
          <div class="field"><label>Account ID (optional)</label><input id="r_account" type="number" min="1" /></div>
          <div class="field"><label>&nbsp;</label><button class="secondary" onclick="loadReport('weekly')">Weekly</button></div>
          <div class="field"><label>&nbsp;</label><button class="secondary" onclick="loadReport('monthly')">Monthly</button></div>
          <div class="field"><label>&nbsp;</label><button class="secondary" onclick="loadReport('mix')">Content mix</button></div>
          <div class="field"><label>&nbsp;</label><button class="secondary" onclick="loadChecklist()">Checklist</button></div>
          <div class="field"><label>&nbsp;</label><button class="secondary" onclick="loadGuidance()">Guidance</button></div>
        </div>
        <div class="small">Reports use manual metric snapshots (add them from the Content tab per item). Weekly/monthly ranking is a simple composite score; interpret with platform context.</div>
        <pre id="reportOut">Choose a report.</pre>
      </div>
    </section>
  </main>

<script>
const $ = (id) => document.getElementById(id);
function esc(s) { return String(s ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;'); }
function fmt(v) { if (v === null || v === undefined || v === '') return '<span class="muted">-</span>'; return esc(v); }
function val(id) { const v = $(id).value; return v === '' ? null : v; }
function numVal(id) { const v = $(id).value; return v === '' ? null : Number(v); }
function boolVal(id) { const v = $(id).value; if (v === '') return null; return v === 'true'; }
async function api(path, opts={}) {
  const res = await fetch(path, { headers: {'Content-Type':'application/json'}, ...opts });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
  return data;
}
function showMsg(id, msg, ok=false) { $(id).innerHTML = msg ? `<div class="${ok?'ok':'error'}">${esc(msg)}</div>` : ''; }

document.querySelectorAll('nav button').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
    $('tab-' + btn.dataset.tab).classList.add('active');
  });
});

function statusPill(s) {
  const cls = ['draft','scheduled','published','failed'].includes(s) ? 'status-'+s : '';
  return `<span class="pill ${cls}">${esc(s||'-')}</span>`;
}

async function loadAccounts() {
  const items = await api('/api/accounts');
  $('dbPath').textContent = (await api('/api/health')).db;
  if (!items.length) { $('accountsTable').innerHTML = '<div class="muted">No accounts yet.</div>'; return; }
  $('accountsTable').innerHTML = '<table><thead><tr><th>ID</th><th>Name</th><th>Platform</th><th>Profile</th><th>TZ</th><th>Goal</th></tr></thead><tbody>' +
    items.map(a => `<tr><td>${a.id}</td><td>${esc(a.name)}</td><td>${esc(a.platform)}</td><td>${fmt(a.profile_path)}</td><td>${fmt(a.timezone)}</td><td>${fmt(a.goal)}</td></tr>`).join('') +
    '</tbody></table>';
}
async function addAccount() {
  try {
    await api('/api/accounts', {method:'POST', body: JSON.stringify({
      name: $('a_name').value.trim(), platform: $('a_platform').value, profile_path: val('a_profile'), handle: val('a_handle'),
      timezone: $('a_tz').value || 'UTC', niche: val('a_niche'), audience: val('a_audience'), goal: val('a_goal'), notes: val('a_notes')
    })});
    showMsg('a_msg', 'Account added.', true);
    ['a_name','a_profile','a_handle','a_niche','a_audience','a_goal','a_notes'].forEach(id => $(id).value='');
    loadAccounts();
  } catch(e) { showMsg('a_msg', e.message); }
}

async function loadIdeas() {
  const p = new URLSearchParams();
  if ($('if_status').value) p.set('status', $('if_status').value);
  if ($('if_platform').value) p.set('platform', $('if_platform').value);
  const items = await api('/api/ideas?' + p.toString());
  if (!items.length) { $('ideasTable').innerHTML = '<div class="muted">No ideas.</div>'; return; }
  $('ideasTable').innerHTML = '<table><thead><tr><th>ID</th><th>Title</th><th>Platform</th><th>Pillar</th><th>Status</th><th>Pri</th><th></th></tr></thead><tbody>' +
    items.map(i => `<tr><td>${i.id}</td><td>${esc(i.title)}<div class="small">${esc(i.hook||'')}</div></td><td>${fmt(i.platform)}</td><td>${fmt(i.pillar)}</td><td>${statusPill(i.status)}</td><td>${i.priority}</td><td><button class="linkbtn" onclick="markIdeaUsed(${i.id})">mark used</button></td></tr>`).join('') +
    '</tbody></table>';
}
async function addIdea() {
  try {
    await api('/api/ideas', {method:'POST', body: JSON.stringify({
      title: $('i_title').value.trim(), platform: val('i_platform'), account_id: numVal('i_account'), pillar: val('i_pillar'),
      format: val('i_format'), hook: val('i_hook'), angle: val('i_angle'), status: $('i_status').value, priority: Number($('i_priority').value||3), notes: val('i_notes')
    })});
    showMsg('i_msg', 'Idea added.', true);
    ['i_title','i_hook','i_angle','i_notes','i_pillar','i_format','i_account'].forEach(id=>$(id).value='');
    loadIdeas();
  } catch(e) { showMsg('i_msg', e.message); }
}
async function markIdeaUsed(id) {
  try { await api('/api/ideas/'+id, {method:'POST', body: JSON.stringify({status:'used'})}); loadIdeas(); } catch(e) { alert(e.message); }
}

function togglePlatformFields() {
  const p = $('c_platform').value;
  $('ytFields').style.display = p === 'youtube' ? '' : 'none';
  $('ttFields').style.display = p === 'tiktok' ? '' : 'none';
}
function resetContentForm() {
  $('contentFormTitle').textContent = 'Add content item';
  ['c_id','c_account','c_idea','c_pillar','c_format','c_video','c_scheduled','c_tz','c_visibility','c_language','c_title','c_description','c_tags','c_thumb','c_playlist','c_category','c_comments_setting','c_subs','c_caption','c_hashtags','c_mentions','c_cover','c_hook','c_owner','c_result','c_notes'].forEach(id=>$(id).value='');
  ['c_kids','c_altered','c_allow_comments','c_allow_duet','c_allow_stitch','c_ai'].forEach(id=>$(id).value='');
  $('c_status').value='draft'; $('c_platform').value='youtube'; togglePlatformFields(); showMsg('c_msg','');
}
function collectContent() {
  const p = $('c_platform').value;
  const body = {
    platform: p, status: $('c_status').value, account_id: numVal('c_account'), idea_id: numVal('c_idea'),
    pillar: val('c_pillar'), format: val('c_format'), video_path: val('c_video'), scheduled_at: val('c_scheduled'),
    timezone: val('c_tz'), visibility: val('c_visibility'), language: val('c_language'), hook: val('c_hook'),
    owner: val('c_owner'), result_link: val('c_result'), notes: val('c_notes')
  };
  if (p === 'youtube') Object.assign(body, {
    title: val('c_title'), description: val('c_description'), tags: val('c_tags'), thumbnail_path: val('c_thumb'),
    playlist: val('c_playlist'), category: val('c_category'), comments_setting: val('c_comments_setting'),
    made_for_kids: boolVal('c_kids'), altered_content: boolVal('c_altered'), subtitles_path: val('c_subs')
  });
  if (p === 'tiktok') Object.assign(body, {
    caption: val('c_caption'), hashtags: val('c_hashtags'), mentions: val('c_mentions'), cover_path: val('c_cover'),
    allow_comments: boolVal('c_allow_comments'), allow_duet: boolVal('c_allow_duet'), allow_stitch: boolVal('c_allow_stitch'), ai_generated_content: boolVal('c_ai')
  });
  Object.keys(body).forEach(k => body[k] === null && delete body[k]);
  return body;
}
async function saveContent() {
  try {
    const id = $('c_id').value;
    const body = collectContent();
    if (id) { await api('/api/content/' + id, {method:'POST', body: JSON.stringify(body)}); showMsg('c_msg','Content updated.', true); }
    else { const item = await api('/api/content', {method:'POST', body: JSON.stringify(body)}); showMsg('c_msg','Content created (id '+item.id+').', true); }
    loadContent();
  } catch(e) { showMsg('c_msg', e.message); }
}
async function loadContent() {
  const p = new URLSearchParams();
  if ($('cf_platform').value) p.set('platform', $('cf_platform').value);
  if ($('cf_status').value) p.set('status', $('cf_status').value);
  const items = await api('/api/content?' + p.toString());
  if (!items.length) { $('contentTable').innerHTML = '<div class="muted">No content items.</div>'; return; }
  $('contentTable').innerHTML = '<table><thead><tr><th>ID</th><th>Platform</th><th>Title/Caption</th><th>Status</th><th>Scheduled</th><th>Pillar</th><th></th></tr></thead><tbody>' +
    items.map(c => `<tr>
      <td>${c.id}</td><td>${esc(c.platform)}</td>
      <td>${esc(c.title || c.caption || '(untitled)')}<div class="small">${esc(c.video_path||'')}</div></td>
      <td>${statusPill(c.status)}</td><td>${fmt(c.scheduled_at)}<div class="small">${esc(c.timezone||'')}</div></td><td>${fmt(c.pillar)}</td>
      <td><button class="linkbtn" onclick="editContent(${c.id})">edit</button> · <button class="linkbtn" onclick="showContent(${c.id})">details</button></td>
    </tr>`).join('') + '</tbody></table>';
}
async function editContent(id) {
  const c = await api('/api/content/' + id);
  resetContentForm();
  $('contentFormTitle').textContent = 'Edit content #' + id;
  $('c_id').value = c.id;
  $('c_platform').value = c.platform; togglePlatformFields();
  $('c_status').value = c.status || 'draft';
  $('c_account').value = c.account_id ?? ''; $('c_idea').value = c.idea_id ?? '';
  $('c_pillar').value = c.pillar || ''; $('c_format').value = c.format || '';
  $('c_video').value = c.video_path || ''; $('c_scheduled').value = c.scheduled_at || ''; $('c_tz').value = c.timezone || '';
  $('c_visibility').value = c.visibility || ''; $('c_language').value = c.language || '';
  $('c_hook').value = c.hook || ''; $('c_owner').value = c.owner || ''; $('c_result').value = c.result_link || ''; $('c_notes').value = c.notes || c.error_message || '';
  $('c_title').value = c.title || ''; $('c_description').value = c.description || ''; $('c_tags').value = (c.tags||[]).join(', ');
  $('c_thumb').value = c.thumbnail_or_cover_path || ''; $('c_playlist').value = c.playlist || ''; $('c_category').value = c.category || '';
  $('c_comments_setting').value = c.comments_setting || ''; $('c_subs').value = c.subtitles_path || '';
  $('c_kids').value = c.made_for_kids === null ? '' : String(c.made_for_kids);
  $('c_altered').value = c.altered_content === null ? '' : String(c.altered_content);
  $('c_caption').value = c.caption || ''; $('c_hashtags').value = (c.hashtags||[]).join(', '); $('c_mentions').value = (c.mentions||[]).join(', ');
  $('c_cover').value = c.thumbnail_or_cover_path || '';
  $('c_allow_comments').value = c.allow_comments === null ? '' : String(c.allow_comments);
  $('c_allow_duet').value = c.allow_duet === null ? '' : String(c.allow_duet);
  $('c_allow_stitch').value = c.allow_stitch === null ? '' : String(c.allow_stitch);
  $('c_ai').value = c.ai_generated_content === null ? '' : String(c.ai_generated_content);
  window.scrollTo({top:0, behavior:'smooth'});
}
async function showContent(id) {
  const c = await api('/api/content/' + id);
  const metrics = await api('/api/metrics?content_id=' + id);
  $('contentDetail').innerHTML = `
    <h2>Content #${c.id} details</h2>
    <div class="actions" style="margin-top:0">
      <button class="secondary" onclick="quickStatus(${c.id}, 'scheduled')">Mark scheduled</button>
      <button class="secondary" onclick="quickStatus(${c.id}, 'published')">Mark published</button>
      <button class="secondary" onclick="quickStatus(${c.id}, 'failed')">Mark failed</button>
      <button class="secondary" onclick="editContent(${c.id})">Edit</button>
    </div>
    <pre>${esc(JSON.stringify(c, null, 2))}</pre>
    <h2>Metrics snapshots</h2>
    <div class="row">
      <div><label>Views</label><input id="m_views" type="number" /></div>
      <div><label>Impressions</label><input id="m_impr" type="number" /></div>
      <div><label>CTR</label><input id="m_ctr" type="number" step="0.01" /></div>
      <div><label>Retention %</label><input id="m_ret" type="number" step="0.01" /></div>
    </div>
    <div class="row">
      <div><label>Likes</label><input id="m_likes" type="number" /></div>
      <div><label>Comments</label><input id="m_comments" type="number" /></div>
      <div><label>Shares</label><input id="m_shares" type="number" /></div>
      <div><label>Saves</label><input id="m_saves" type="number" /></div>
    </div>
    <div class="row">
      <div><label>Followers gained</label><input id="m_followers" type="number" /></div>
      <div><label>Watch time (min)</label><input id="m_watch" type="number" step="0.1" /></div>
      <div><label>Profile visits</label><input id="m_visits" type="number" /></div>
      <div><label>Revenue</label><input id="m_rev" type="number" step="0.01" /></div>
    </div>
    <div class="actions"><button class="primary" onclick="addMetric(${c.id})">Add metric snapshot</button></div>
    <div id="m_msg"></div>
    <pre>${esc(JSON.stringify(metrics, null, 2))}</pre>`;
}
async function quickStatus(id, status) {
  const body = {status};
  if (status === 'published') { const link = prompt('Result link (optional):') || null; if (link) body.result_link = link; }
  if (status === 'failed') { body.error_message = prompt('Error message (optional):') || 'Failed'; }
  await api('/api/content/'+id+'/status', {method:'POST', body: JSON.stringify(body)});
  loadContent(); showContent(id);
}
async function addMetric(contentId) {
  try {
    const body = {content_id: contentId};
    const map = {views:'m_views', impressions:'m_impr', ctr:'m_ctr', retention_pct:'m_ret', likes:'m_likes', comments:'m_comments', shares:'m_shares', saves:'m_saves', followers_gained:'m_followers', watch_time_minutes:'m_watch', profile_visits:'m_visits', revenue:'m_rev'};
    for (const [k,id] of Object.entries(map)) { const v = $(id).value; if (v !== '') body[k] = Number(v); }
    await api('/api/metrics', {method:'POST', body: JSON.stringify(body)});
    showContent(contentId);
  } catch(e) { showMsg('m_msg', e.message); }
}

async function loadReport(kind) {
  const p = new URLSearchParams();
  if ($('r_platform').value) p.set('platform', $('r_platform').value);
  if ($('r_account').value) p.set('account_id', $('r_account').value);
  const path = kind === 'weekly' ? '/api/reports/weekly' : kind === 'monthly' ? '/api/reports/monthly' : '/api/reports/mix';
  $('reportOut').textContent = JSON.stringify(await api(path + '?' + p.toString()), null, 2);
}
async function loadChecklist() {
  const platform = $('r_platform').value || 'youtube';
  $('reportOut').textContent = JSON.stringify(await api('/api/checklist?platform=' + encodeURIComponent(platform)), null, 2);
}
async function loadGuidance() {
  const p = $('r_platform').value ? ('?platform=' + encodeURIComponent($('r_platform').value)) : '';
  $('reportOut').textContent = JSON.stringify(await api('/api/guidance' + p), null, 2);
}

async function init() {
  togglePlatformFields();
  await Promise.all([loadAccounts(), loadIdeas(), loadContent()]);
}
init().catch(e => { console.error(e); alert('Failed to load UI: ' + e.message); });
</script>
</body>
</html>
"""
