#!/usr/bin/env python3
"""Posts each approved item once to Telegram, Instagram and YouTube at its time.

  poster.py run      post what is due (does nothing unless config.json says "live": true)
  poster.py keys     check the five keys; posts nothing
  poster.py check    check every file and question of every post; posts nothing
  poster.py approve FROM TO   (used by hand) mark the posts of those days as approved, exactly as they are now

Order for every post: check the files, check the question against the live site, write "sending" to state/posted.json and push it,
post, write "done". A post marked "sending" is never sent again until the site itself shows that it is not there.
"""
import base64, datetime as dt, hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request, uuid
ROOT = os.environ.get("POSTER_ROOT") or os.path.dirname(os.path.abspath(__file__))
E = os.environ.get
TG = E("TG_API", "https://api.telegram.org"); BUF = E("BUFFER_API", "https://api.buffer.com"); BUP = E("BUFFER_UPLOADS", "https://uploads.buffer.com")
YT = E("YT_API", "https://www.googleapis.com"); GT = E("GOOGLE_TOKEN", "https://oauth2.googleapis.com/token"); SITE = E("SITE", "https://govtexamprep.mypixelogs.com")
PLATFORMS = ("telegram", "instagram", "youtube")
WAIT = float(E("WAIT_SCALE", "1"))          # tests set this to 0
FINAL = ("done", "held", "missed", "skipped")
LATE = dt.timedelta(hours=3)                # after this a missed post is skipped and reported
LEAD = dt.timedelta(minutes=40)             # a run may start this early and wait
SECRETS = [E(k) for k in ("TELEGRAM_BOT_TOKEN", "BUFFER_API_KEY", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "GITHUB_TOKEN") if E(k)]

class Refused(Exception): "The site clearly did not post it. Safe to try again."
class Unsure(Exception): "It may or may not have been posted. Never send again without looking."
class Bad(Exception): "The post itself is not right. Do not post it."

def clean(s):
    s = str(s)
    for k in SECRETS: s = s.replace(k, "***")
    return re.sub(r"(access_token|refresh_token|client_secret)=[^&\s\"']+", r"\1=***", s)[:600]
def log(*a): print(clean(" ".join(map(str, a))), flush=True)
def now(): return dt.datetime.fromisoformat(E("FAKE_NOW")) if E("FAKE_NOW") else dt.datetime.now(dt.timezone.utc)
def path(*a): return os.path.join(ROOT, *a)
def load(f): return json.load(open(path(f), encoding="utf-8"))
def dump(f, x):
    t = path(f) + ".tmp"
    with open(t, "w", encoding="utf-8") as h: json.dump(x, h, ensure_ascii=False, indent=1, sort_keys=True); h.write("\n")
    os.replace(t, path(f))
def posts_list(): return load("posts/posts.json") if os.path.exists(path("posts/posts.json")) else []
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(p): return sha(json.dumps(p, ensure_ascii=False, sort_keys=True).encode())
def pause(s): time.sleep(s * WAIT)

def http(method, url, data=None, headers=None, timeout=90):
    """Returns (status, headers, body). Raises Unsure when no clear answer came back."""
    if isinstance(data, dict): data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": "govtexamprep-poster", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: s, h, b = r.status, r.headers, r.read()
    except urllib.error.HTTPError as e: s, h, b = e.code, e.headers, e.read()
    except Exception as e: raise Unsure(f"no answer from {urllib.parse.urlsplit(url).netloc}: {type(e).__name__}")
    try: j = json.loads(b or b"{}")
    except ValueError: j = {"error": b[:200].decode("utf-8", "replace")}
    return s, h, j
def get_safe(method, url, data=None, headers=None, tries=3):
    """For calls that publish nothing, so they can be repeated."""
    for k in range(tries):
        try:
            s, h, j = http(method, url, data, headers)
            if s < 400: return h, j
            err = f"{s} {j}"
            if s < 500 and s != 429: break
        except Unsure as e: err = str(e)
        pause(10 * (k + 1))
    raise Refused(clean(err))

# ---------- Telegram ----------
def tg_token():
    if not E("TELEGRAM_BOT_TOKEN"): raise Refused("TELEGRAM_BOT_TOKEN is missing in the repository's secrets")
    return E("TELEGRAM_BOT_TOKEN")
def multipart(fields, files):
    b = uuid.uuid4().hex; out = b""
    for k, v in fields.items(): out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, f in files.items(): out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{k}.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + open(f, "rb").read() + b"\r\n"
    return out + f"--{b}--\r\n".encode(), {"Content-Type": f"multipart/form-data; boundary={b}"}
def post_telegram(p, cfg):
    t = tg_token(); fs = [path("posts", p["id"], f) for f in p["images"]]; chat = cfg["telegram_channel"]
    if len(fs) == 1: m, (d, h) = "sendPhoto", multipart({"chat_id": chat, "caption": p["telegram"]}, {"photo": fs[0]})
    else:
        media = [{"type": "photo", "media": f"attach://p{i}", **({"caption": p["telegram"]} if i == 0 else {})} for i in range(len(fs))]
        m, (d, h) = "sendMediaGroup", multipart({"chat_id": chat, "media": json.dumps(media, ensure_ascii=False)}, {f"p{i}": f for i, f in enumerate(fs)})
    s, _, j = http("POST", f"{TG}/bot{t}/{m}", d, h, 180)
    if j.get("ok"): r = j["result"]; return str((r[0] if isinstance(r, list) else r)["message_id"])
    if s >= 500: raise Unsure(f"Telegram answered {s}")
    raise Refused(f"Telegram: {j.get('description', s)}")
def find_telegram(p, cfg): return None     # a bot cannot read a channel back

# ---------- Instagram, through Buffer ----------
class Stopped(Exception): "Never try this one again by itself; somebody has to look."
_buf = {}
def buffer(query, **variables):
    """One question to Buffer. Raises Refused when Buffer clearly said no, Unsure when no clear answer came back."""
    if not E("BUFFER_API_KEY"): raise Refused("BUFFER_API_KEY is missing in the repository's secrets")
    s, h, j = http("POST", BUF, json.dumps({"query": query, "variables": variables}).encode(), {"Authorization": f"Bearer {E('BUFFER_API_KEY')}", "Content-Type": "application/json"})
    if s >= 500: raise Unsure(f"Buffer answered {s}")
    if s >= 400: raise Refused(f"Buffer: {s} {j.get('errors') or j}" + (f", try again in {h['Retry-After']} s" if h.get("Retry-After") else ""))
    if j.get("errors"):
        code = (j["errors"][0].get("extensions") or {}).get("code", "")
        raise (Unsure if code in ("", "UNEXPECTED", "INTERNAL_SERVER_ERROR") else Refused)(f"Buffer: {code} {j['errors'][0].get('message')}")
    return j["data"]
def buffer_ask(query, **v):
    """For questions that change nothing, so they can be repeated."""
    for k in range(3):
        try: return buffer(query, **v)
        except Unsure as e: err = e
        pause(10 * (k + 1))
    raise Refused(clean(err))
def buffer_channel(cfg):
    """(organisation, channel) of the one Instagram account this may post to."""
    if not _buf:
        seen = []
        for o in buffer_ask("query { account { organizations { id } } }")["account"]["organizations"]:
            for c in buffer_ask("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id name service type isDisconnected isLocked } }", o=o["id"])["channels"]:
                seen.append(f"{c['service']} {c['name']}")
                if c["service"] == "instagram" and c["name"].lower().lstrip("@") == cfg["instagram_account"].lower(): _buf.update(org=o["id"], channel=c["id"], c=c)
        if not _buf: raise Refused(f"Buffer has no Instagram channel @{cfg['instagram_account']}, only: {', '.join(seen) or 'none'}")
    c = _buf["c"]; no = [w for k, w in (("isDisconnected", "is disconnected; reconnect it in Buffer"), ("isLocked", "is locked by the plan")) if c.get(k)] + ["is a personal profile, which cannot post by itself"] * (c["type"] == "profile")
    if no: raise Refused(f"@{cfg['instagram_account']} in Buffer {' and '.join(no)}")
    return _buf["org"], _buf["channel"]
def buffer_upload(f, org):
    """Puts one file on Buffer. It is not a post yet; Buffer deletes files that no post uses."""
    b = open(f, "rb").read(); b64 = lambda x: base64.b64encode(x.encode()).decode()
    meta = f"filename {b64(os.path.basename(f))},organizationId {b64(org)}"
    for k in range(3):
        try:
            s, h, j = http("POST", BUP + "/uploads", b, {"Authorization": f"Bearer {E('BUFFER_API_KEY')}", "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(len(b)), "Upload-Metadata": meta}, 300)
            if s == 201 and j.get("id"): break
            err = f"{s} {j}"
            if s < 500 and s != 429: raise Refused(f"Buffer did not take {os.path.basename(f)}: {err}")
        except Unsure as e: err = str(e)
        pause(15 * (k + 1))
    else: raise Refused(f"Buffer did not take {os.path.basename(f)}: {err}")
    if j.get("size") not in (None, len(b)): raise Refused(f"Buffer got {j['size']} of {len(b)} bytes of {os.path.basename(f)}")
    st = j.get("status", "ready")
    for w in (5, 10, 20, 40, 60, 60):
        if st != "processing": break
        pause(w); st = buffer_ask("query($o: OrganizationId!, $i: [AssetId!]!) { assets(input: {organizationId: $o, ids: $i}) { edges { node { id status } } } }", o=org, i=[j["id"]])["assets"]["edges"][0]["node"]["status"]
    if st != "ready": raise Refused(f"Buffer could not prepare {os.path.basename(f)}: {st}")
    return j["id"]
def caption_instagram(p, cfg):
    t = p["instagram"]; tags = re.findall(r"#\w+", t); top = 5   # Instagram's own limit
    if len(tags) <= top: return t
    drop = cfg.get("instagram_leave_out")   # set only after the owner has agreed to it
    if drop and tags[-1] == drop and len(tags) == top + 1: return t[:t.rindex(drop)].rstrip()
    raise Stopped(f"the Instagram caption has {len(tags)} hashtags and Instagram allows {top}")
BUFFER_POST = "id text status externalLink error { message }"
same = lambda a: re.sub(r"\W+", "", a or "")
def buffer_find(p, cfg):
    """The newest posts on this channel, sent, waiting or failed: is this one among them?"""
    org, ch = buffer_channel(cfg)
    q = "query($o: OrganizationId!, $c: [ChannelId!]) { posts(first: 30, input: {organizationId: $o, sort: [{field: createdAt, direction: desc}], filter: {channelIds: $c}}) { edges { node { %s } } } }" % BUFFER_POST
    return next((n["node"] for n in buffer_ask(q, o=org, c=[ch])["posts"]["edges"] if same(n["node"]["text"]) == same(caption_instagram(p, cfg))), None)
def buffer_outcome(n):
    if n["status"] == "sent": return n.get("externalLink") or n["id"]
    if n["status"] == "error": raise Stopped(f"Buffer could not publish it: {(n.get('error') or {}).get('message')}")
    if n["status"] in ("scheduled", "sending"): return None
    raise Stopped(f"it stands in Buffer as {n['status']}")
def buffer_wait(n):
    for w in (15, 30, 60, 90, 120, 0):
        got = buffer_outcome(n)
        if got: return got
        if w: pause(w); n = buffer_ask("query($i: PostId!) { post(input: {id: $i}) { %s } }" % BUFFER_POST, i=n["id"])["post"]
    raise Unsure("Buffer has the post but has not published it yet")
def post_instagram(p, cfg):
    org, ch = buffer_channel(cfg); text = caption_instagram(p, cfg); n = buffer_find(p, cfg)
    if not n:
        reel = p["instagram_as"] == "reel"
        assets = [{"video": {"id": buffer_upload(path("posts", p["id"], p["video"]), org), "metadata": {"thumbnailOffset": 3000}}}] if reel else [{"image": {"id": buffer_upload(path("posts", p["id"], f), org)}} for f in p["images"]]
        r = buffer("mutation($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { %s } } ... on MutationError { message } } }" % BUFFER_POST,   # the one step that publishes
            i={"channelId": ch, "text": text, "schedulingType": "automatic", "mode": "shareNow", "assets": assets, "metadata": {"instagram": {"type": "reel" if reel else "post", "shouldShareToFeed": True}}})["createPost"]
        if not r.get("post"): raise Refused(f"Buffer: {r.get('__typename')} {r.get('message')}")
        n = r["post"]
    return buffer_wait(n)
def find_instagram(p, cfg):
    n = buffer_find(p, cfg); return buffer_wait(n) if n else False

# ---------- YouTube ----------
_yt = {}
def yt_auth():
    if not _yt:
        d = {k: E("YOUTUBE_" + k.upper()) for k in ("client_id", "client_secret", "refresh_token")}
        if not all(d.values()): raise Refused("a YOUTUBE_ key is missing in the repository's secrets")
        j = get_safe("POST", GT, {**d, "grant_type": "refresh_token"})[1]; _yt["t"] = j["access_token"]; _yt["may"] = j.get("scope", ""); SECRETS.append(_yt["t"])
    return {"Authorization": f"Bearer {_yt['t']}"}
def yt_channel(cfg):
    _, j = get_safe("GET", f"{YT}/youtube/v3/channels?part=snippet,contentDetails&mine=true", None, yt_auth()); it = j.get("items") or [{}]
    if it[0].get("snippet", {}).get("customUrl", "").lower().lstrip("@") != cfg["youtube_handle"].lower(): raise Refused(f"the YouTube key is for {it[0].get('snippet', {}).get('customUrl')}, not @{cfg['youtube_handle']}")
    if cfg.get("youtube_channel_id") and it[0].get("id") != cfg["youtube_channel_id"]: raise Refused(f"the YouTube key is for channel {it[0].get('id')}, not {cfg['youtube_channel_id']}")
    return it[0]["contentDetails"]["relatedPlaylists"]["uploads"]
def post_youtube(p, cfg):
    yt_channel(cfg); v = open(path("posts", p["id"], p["video"]), "rb").read()
    body = {"snippet": {"title": p["youtube"]["title"], "description": p["youtube"]["description"], "categoryId": "27", "defaultLanguage": "en-IN", "defaultAudioLanguage": "en-IN"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}, "paidProductPlacementDetails": {"hasPaidProductPlacement": False}}
    h, _ = get_safe("POST", f"{YT}/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status,paidProductPlacementDetails&notifySubscribers={'true' if p['slot'] == 'quiz' else 'false'}",
        json.dumps(body).encode(), {**yt_auth(), "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(v))})
    s, _, j = http("PUT", h["Location"], v, {**yt_auth(), "Content-Type": "video/mp4"}, 300)   # the one step that publishes
    if s < 300 and j.get("id"):
        if j.get("status", {}).get("privacyStatus") != "public": log("::warning::YouTube kept the video", j.get("status"))
        return j["id"]
    raise Unsure(f"YouTube answered {s}: {j}")
def find_youtube(p, cfg):
    _, j = get_safe("GET", f"{YT}/youtube/v3/playlistItems?part=snippet&maxResults=25&playlistId=" + yt_channel(cfg), None, yt_auth())
    return next((i["snippet"]["resourceId"]["videoId"] for i in j.get("items", []) if i["snippet"]["title"].strip() == p["youtube"]["title"].strip()), False)

KEYS = dict(telegram=("TELEGRAM_BOT_TOKEN",), instagram=("BUFFER_API_KEY",), youtube=("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"))
has_key = lambda pf: all(E(k) for k in KEYS[pf])
ready = lambda pf, cfg: has_key(pf) and pf not in cfg.get("switched_off", [])
SEND = dict(telegram=post_telegram, instagram=post_instagram, youtube=post_youtube); FIND = dict(telegram=find_telegram, instagram=find_instagram, youtube=find_youtube)

# ---------- checks ----------
def check_files(p):
    for f in p["images"] + [p["video"]]:
        if sha(open(path("posts", p["id"], f), "rb").read()) != p["sha256"][f]: raise Bad(f"{f} is not the approved file")
    for q in p["questions"]:
        a = q["shown"]["ABCD".index(q["answer"])]
        if a != re.sub(r"^\([A-D]\) ", "", q["a"]) and a != q["a"]: raise Bad(f"question {q['id']}: the shown answer is not the bank's answer")
        if p["slot"] in ("answers", "answer") and f"({q['answer']}) {a}" not in p["telegram"]: raise Bad(f"question {q['id']}: the caption gives another answer")
_pool = {}
def check_live(p):
    """The question must still be on the site, with the same words, options and answer. If it was corrected or taken down, don't post it."""
    for q in p["questions"]:
        if q["file"] not in _pool: _pool[q["file"]] = {u["id"]: u for u in get_safe("GET", f"{SITE}/pool/{q['file']}.json", tries=4)[1]}
        u = _pool[q["file"]].get(q["id"])
        if not u: raise Bad(f"question {q['id']} is no longer on the site")
        x = u["qs"][0]
        # the site may list the same options in another order; the words, the set of options, the right answer and its reason must all be the same
        if (x["q"], sorted(x["o"]), x["o"][x["a"]], x["w"]) != (q["q"], sorted(q["o"]), q["a"], q["w"]): raise Bad(f"question {q['id']} was changed on the site")

# ---------- running ----------
def push(msg):
    if E("NO_GIT"): return
    g = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True)
    g("add", "state"); 
    if g("diff", "--cached", "--quiet").returncode == 0: return
    g("commit", "-m", msg)
    for k in range(4):
        r = g("push")
        if r.returncode == 0: return
        g("pull", "--rebase"); pause(5 * (k + 1))
    raise RuntimeError("could not save the record of what was posted, so nothing more is sent: " + clean(r.stderr))
def report(problems):
    text = "\n".join("- " + clean(x) for x in problems); log("PROBLEMS\n" + text)
    if E("GITHUB_TOKEN") and E("GITHUB_REPOSITORY") and not E("NO_GIT"):
        repo = E("GITHUB_REPOSITORY"); body = {"title": f"Posting problem, {now().astimezone(IST):%d %b %H:%M}", "body": f"@{repo.split('/')[0]}\n\n{text}\n\nThe posts named here were held back. The others go on as planned."}
        try: http("POST", f"https://api.github.com/repos/{repo}/issues", json.dumps(body).encode(), {"Authorization": f"Bearer {E('GITHUB_TOKEN')}", "Accept": "application/vnd.github+json"})
        except Exception as e: log("could not open an issue:", e)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
def run():
    cfg, posts, state = load("config.json"), posts_list(), load("state/posted.json"); problems = []
    if cfg.get("live") is not True: log("Posting is switched off in config.json. Nothing sent."); return 0
    approved = load("approved.json"); t = now()
    due = [p for p in posts if t - LATE <= dt.datetime.fromisoformat(p["at"]) <= t + LEAD]
    never = set(cfg.get("never_send", [])); posts = [p for p in posts if p["id"] not in never]; due = [p for p in due if p["id"] not in never]
    # A platform without its key is left out quietly. It joins from the first post after the first run that sees its key; earlier posts are never sent late.
    first = "_joined" not in state; joined = state.setdefault("_joined", {})
    for pf in cfg["platforms"]:
        if ready(pf, cfg):
            if not joined.get(pf): joined[pf] = cfg["start"] if first else t.isoformat(); log(f"{pf}: posts from {joined[pf]}")
        else:
            if joined.get(pf) and not has_key(pf): problems.append(f"the {pf} key is no longer in the repository's secrets, so {pf} is left out until it is back")
            else: log(f"{pf}: {'switched off in config.json' if has_key(pf) else 'no key yet'}, left out")
            joined[pf] = None
    for p in posts:
        if dt.datetime.fromisoformat(cfg["start"]) <= dt.datetime.fromisoformat(p["at"]) <= t + LEAD:
            for pf in cfg["platforms"]:
                if not joined[pf] or dt.datetime.fromisoformat(p["at"]) < dt.datetime.fromisoformat(joined[pf]): state.setdefault(p["id"], {}).setdefault(pf, {"status": "skipped"})
    asked = {p["id"]: dt.datetime.fromisoformat(p["at"]) for p in posts_list()}
    not_there = lambda n, pf: state.get(n, {}).get(pf, {}).get("status") == "skipped" or (not state.get(n, {}).get(pf) and asked[n] < dt.datetime.fromisoformat(cfg["start"]))
    for p in posts:   # anything whose time has fully passed without being sent is reported once
        if dt.datetime.fromisoformat(p["at"]) < t - LATE and dt.datetime.fromisoformat(p["at"]) > dt.datetime.fromisoformat(cfg["start"]):
            for pf in cfg["platforms"]:
                s = state.setdefault(p["id"], {}).get(pf, {})
                if s.get("status") in FINAL: continue
                state[p["id"]][pf] = {**s, "status": "missed"}; problems.append(f"{p['id']} did not go out on {pf} ({s.get('error', 'no run at its time')})")
    for p in due:
        if dt.datetime.fromisoformat(p["at"]) < dt.datetime.fromisoformat(cfg["start"]): continue
        st = state.setdefault(p["id"], {}); todo = [pf for pf in cfg["platforms"] if st.get(pf, {}).get("status") not in FINAL]
        if not todo: continue
        if approved.get(p["id"]) != digest(p): problems.append(f"{p['id']} is not approved as it stands now, so it was held back"); [st.__setitem__(pf, {"status": "held", "error": "not approved"}) for pf in todo]; continue
        try: check_files(p); check_live(p)
        except Bad as e: problems.append(f"{p['id']}: {e}"); [st.__setitem__(pf, {"status": "held", "error": clean(e)}) for pf in todo]; continue
        except Refused as e: problems.append(f"{p['id']}: the site could not be read for the last check, will try again: {e}"); continue
        wait = (dt.datetime.fromisoformat(p["at"]) - now()).total_seconds()
        if wait > 0: log(f"{p['id']}: waiting {int(wait // 60)} min"); pause(wait)
        for pf in todo:
            s = st.get(pf, {})
            miss = [n for n in p["needs"] if state.get(n, {}).get(pf, {}).get("status") != "done"]
            if any(not_there(n, pf) for n in miss): st[pf] = {"status": "skipped"}; log(f"{p['id']} on {pf}: left out, its question was never on {pf}"); continue
            if miss: st[pf] = {"status": "held", "error": f"its question {', '.join(miss)} was not posted on {pf}"}; problems.append(f"{p['id']} on {pf}: {st[pf]['error']}"); continue
            try:
                if s.get("status") == "sending":   # an earlier run stopped halfway: look before doing anything
                    f = FIND[pf](p, cfg)
                    if f: st[pf] = {**s, "status": "done", "post": f, "found": True}; push(f"{p['id']} {pf}: already there"); continue
                    if f is None: st[pf] = {**s, "status": "held", "error": "an earlier run stopped halfway; check the channel by hand"}; problems.append(f"{p['id']} on {pf}: {st[pf]['error']}"); continue
                if s.get("tries", 0) >= 4: st[pf] = {**s, "status": "held"}; problems.append(f"{p['id']} on {pf}: stopped after 4 tries"); continue
                st[pf] = {"status": "sending", "tries": s.get("tries", 0) + 1, "at": now().isoformat()}; dump("state/posted.json", state); push(f"{p['id']} {pf}: sending")
                got = SEND[pf](p, cfg); st[pf] = {**st[pf], "status": "done", "post": got}; log(p["id"], pf, "done", got)
            except Refused as e: st[pf] = {**st.get(pf, {}), "status": "refused", "error": clean(e)}; problems.append(f"{p['id']} on {pf}: {e}")
            except Stopped as e: st[pf] = {**st.get(pf, {}), "status": "held", "error": clean(e)}; problems.append(f"{p['id']} on {pf}: {e}. It is not tried again.")
            except Unsure as e: st[pf] = {**st.get(pf, {}), "status": "sending", "error": clean(e)}; problems.append(f"{p['id']} on {pf}: {e}. It is not sent again until the next run has looked.")
            dump("state/posted.json", state); push(f"{p['id']} {pf}: {st[pf]['status']}")
    dump("state/posted.json", state); push("record")
    if problems: report(problems); return 1
    log("All good."); return 0
def keys():
    cfg = load("config.json"); bad = 0
    def tg():
        t = tg_token(); _, me = get_safe("GET", f"{TG}/bot{t}/getMe"); _, m = get_safe("GET", f"{TG}/bot{t}/getChatMember?" + urllib.parse.urlencode({"chat_id": cfg["telegram_channel"], "user_id": me["result"]["id"]}))
        if not m["result"].get("can_post_messages"): raise Refused("the bot is not an admin that can post in the channel")
        return "@" + me["result"]["username"] + " can post"
    def igk():
        org, ch = buffer_channel(cfg); p = next(p for p in posts_list() if p["images"] and p["instagram"].count("#") <= 5); buffer_upload(path("posts", p["id"], p["images"][0]), org)
        buffer_find(p, cfg)   # reads the list of posts, as is done before every post
        try:   # the words this program uses must be the ones Buffer knows
            for t, names in (("CreatePostInput", "channelId text schedulingType mode assets metadata"), ("InstagramPostMetadataInput", "type shouldShareToFeed"), ("VideoMetadataInput", "thumbnailOffset"), ("Post", "id text status externalLink error")):
                x = buffer_ask("query($n: String!) { __type(name: $n) { inputFields { name type { kind } defaultValue } fields { name } } }", n=t)["__type"] or {}; have = x.get("inputFields") or x.get("fields") or []; miss = set(names.split()) - {k["name"] for k in have}
                must = [k["name"] for k in x.get("inputFields") or [] if k["type"]["kind"] == "NON_NULL" and k["defaultValue"] is None and k["name"] not in names.split()]
                log(f"     Buffer {t}: " + (f"PROBLEM, missing {miss}, also needed {must}" if miss or must else "as expected"))
        except (Refused, Unsure) as e: log("     Buffer does not show its list of fields:", e)
        return f"@{cfg['instagram_account']} through Buffer, channel {ch}, files can be uploaded" + (" (switched off in config.json)" if not ready("instagram", cfg) else "")
    def ytk():
        yt_channel(cfg); may = _yt["may"].split()
        if not any(x.rsplit("/", 1)[1] in ("youtube", "youtube.upload", "youtube.force-ssl") for x in may if "/" in x): raise Refused(f"the YouTube key may not upload: {' '.join(may)}")
        return f"@{cfg['youtube_handle']}, channel {cfg.get('youtube_channel_id')}, may upload ({', '.join(x.rsplit('/', 1)[-1] for x in may)})"
    for n, f in (("telegram", tg), ("instagram", igk), ("youtube", ytk)):
        if not has_key(n): log("NOT YET", n, "has no key; it is left out until it has one"); continue
        try: log("OK  ", n, f())
        except Exception as e: bad = 1; log("FAIL", n, e)
    log("Nothing was posted."); return bad
def check():
    bad = 0; ap = load("approved.json"); posts = posts_list(); cfg = load("config.json")
    for p in posts:
        try:
            check_files(p); check_live(p)
            if "instagram" not in cfg.get("switched_off", []): caption_instagram(p, cfg)
        except Exception as e: bad += 1; log("FAIL", p["id"], e)
    log(f"{len(posts)} posts, {bad} with a problem, {sum(ap.get(p['id']) == digest(p) for p in posts)} approved. Nothing was posted."); return bool(bad)
def approve(a, b):
    ap = load("approved.json"); n = 0; cfg = load("config.json")
    for p in posts_list():
        if p["id"] in cfg.get("never_send", []): continue
        if int(a) <= p["day"] <= int(b): check_files(p); ap[p["id"]] = digest(p); n += 1
    dump("approved.json", ap); log(n, "posts approved"); return 0
if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "check"; sys.exit({"run": run, "keys": keys, "check": check, "approve": approve}[c](*sys.argv[2:]))
