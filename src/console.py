"""Use PS5Upload's public save and file APIs for a single GTA VI story slot."""
import base64
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, ProxyHandler
from uuid import uuid4

import early_cheats

TITLE = "PPSA38500"
IMAGE = re.compile(r"sdimg_SAVEDATA(SARC[0-9]{4})\Z")
USER = re.compile(r"[0-9a-fA-F]{8}\Z")
CLIENT = build_opener(ProxyHandler({}))
MAX_SAVE = 128 * 1024 * 1024
BLOCK = 256 * 1024

class Problem(RuntimeError):
    pass

def check(ok, message):
    if not ok:
        raise Problem(message)

def verified_file(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    check(path.read_bytes() == data, "The PC backup failed read-back verification.")

class Engine:
    def __init__(self, port=19113):
        self.base = "http://127.0.0.1:" + str(int(port)) + "/api/"

    def call(self, route, body=None, query=None, timeout=35):
        url = self.base + route
        if query: url += "?" + urlencode(query)
        req = Request(url, data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type":"application/json"})
        try:
            with CLIENT.open(req, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            msg = exc.read(2048).decode(errors="replace")
            raise Problem(f"{route} returned HTTP {exc.code}. {msg[:400]}") from exc

class Console:
    def __init__(self, engine, address):
        address = address.strip()
        host, sep, port = address.partition(":")
        ip = ip_address(host)
        check(ip.version==4 and ip.is_private and not ip.is_multicast and not ip.is_loopback and not ip.is_unspecified,
              "Enter the PS5’s local IPv4 address.")
        check(not sep or (port.isdecimal() and 1 <= int(port) <= 65535), "Invalid helper port.")
        self.addr = str(ip) + ((":"+str(int(port))) if sep else "")
        self.engine = engine

    def get(self, route, **data):
        return self.engine.call("ps5/"+route, query=dict(addr=self.addr, **data))

    def post(self, route, **data):
        return self.engine.call("ps5/"+route, body=dict(addr=self.addr, **data))

    def entries(self, path):
        out = []
        for _ in range(64):
            part = self.get("list-dir", path=path, offset=len(out), limit=128)
            received = part["entries"]
            out.extend(received)
            if not received or (not part.get("truncated") and (len(received)<128 or len(out)>=part.get("total_scanned",10**9))):
                return out
        raise Problem("The save directory listing is too large.")

    def read(self, path, limit=MAX_SAVE):
        stat = self.post("fs/stat", path=path)
        n = stat["size"]
        check(stat["kind"] == "file" and 0 < n <= limit, "Unexpected file size or type.")
        result = bytearray()
        while len(result) < n:
            size = min(BLOCK, n-len(result))
            r = self.post("fs/read-preview", path=path, offset=len(result), max_bytes=size)
            chunk = base64.b64decode(r["base64"], validate=True)
            check(len(chunk)==size, "Incomplete read from the console.")
            result.extend(chunk)
        return bytes(result)

    def catalog(self):
        saves = self.get("saves/list")["saves"]
        users = {}
        for row in self.entries("/user/home"):
            key = row["name"]
            if not USER.fullmatch(key): continue
            try:
                data = self.read("/user/home/"+key+"/username.dat",512)
                name = data.split(b"\0",1)[0].decode("utf-8").strip()
            except (Problem, UnicodeError):
                name = ""
            users[int(key,16)] = {"id":key, "name":name or ("User "+key), "slots":[]}
        for save in saves:
            uid = save["user_id"]
            if save["title_id"]!=TITLE or save["kind"]!="ps5" or uid not in users: continue
            user = users[uid]
            folder = "/user/home/"+user["id"]+"/savedata_prospero/"+TITLE
            check(save["path"]==folder, "Unexpected GTA save directory.")
            slots = []
            for f in self.entries(folder):
                m = IMAGE.fullmatch(f["name"])
                if m and f["kind"]=="file":
                    slots.append({"id":m[1], "name":"", "mtime":"", "path":folder+"/"+f["name"]})
            if slots:
                owner = self.post("saves/owner", op="info", deep=False, image=slots[0]["path"])
                check(owner.get("ok") and int(owner["user_id"])==uid, "Could not verify the save profile.")
                indexed = {r["dir_name"]:r for r in owner.get("rows",[]) if r.get("user_id",uid)==uid
                           and (r.get("game_title_id") or r.get("title_id"))==TITLE}
                for slot in slots:
                    record = indexed.get("SAVEDATA"+slot["id"],{})
                    slot["name"] = str(record.get("sub_title") or slot["id"])
                    slot["mtime"] = str(record.get("mtime") or "")
            user["slots"] = sorted(slots,key=lambda s:s["id"])
        return sorted(users.values(),key=lambda u:(u["name"].casefold(),u["id"]))

    def quiet(self):
        running = self.get("process/list")
        check(not running.get("truncated",True), "The console returned an incomplete running-app list.")
        check(not any(str(p.get("title_id","")).upper()==TITLE or
                      (p.get("name")=="eboot.bin" and not p.get("title_id"))
                      for p in running["processes"]), "Close GTA VI before editing its save.")

    def mount_info(self):
        return self.post("saves/open", image="")

    def mine(self, image, point):
        now = self.mount_info()
        check(now.get("mounted") and now.get("image")==image and now.get("mount_point")==point,
              "The active save changed. The app stopped to protect the other slot.")

    def finish(self, image, point):
        self.mine(image,point)
        for attempt in range(3):
            try:
                r = self.post("saves/close")
                check(r.get("was_open") and not r.get("mounted") and r.get("written_back") is not False,
                      "The helper did not confirm save finalization. Keep the backup.")
                return
            except (Problem,OSError) as exc:
                retryable=isinstance(exc,OSError) or any(t in str(exc).lower() for t in ("connection lost","timed out","reset by peer"))
                if not retryable or attempt==2: raise
                time.sleep(.6*(attempt+1))
                now=self.mount_info()
                if not now.get("mounted"): return
                check(now.get("image")==image and now.get("mount_point")==point,
                      "Another save is open. The app stopped without closing it.")

    @contextmanager
    def opened(self, image):
        self.quiet()
        check(not self.mount_info().get("mounted"), "A save is already open. Finish that save-manager session first.")
        r = self.post("saves/open",image=image)
        point = r.get("mount_point","")
        check(r.get("kind")=="ps5" and r.get("mounted") and r.get("image")==image and point.startswith("/") and ".." not in point.split("/"),
              "The selected slot did not open.")
        try:
            yield point.rstrip("/")
        finally:
            self.finish(image,point)

    def upload(self, source, target):
        job = self.engine.call("transfer/file",body={"addr":self.addr,"src":str(source),"dest":target})
        jobid = quote(str(job["job_id"]),safe="")
        deadline = time.monotonic()+100
        while time.monotonic()<deadline:
            result = self.engine.call("jobs/"+jobid)
            state = str(result.get("state",result.get("status",""))).lower()
            if state in ("completed","complete","done","finished","succeeded","success"): return
            if state in ("failed","error","cancelled","canceled"):
                raise Problem("The helper could not stage the updated save: "+str(result.get("error") or state))
            time.sleep(.25)
        raise Problem("The staging upload did not finish. The original file was not replaced.")

    def swap(self, image, point, name, before, after, source):
        tmp = name+".early-cheats-"+uuid4().hex+".tmp"
        target = point+"/"+name
        staged = point+"/"+tmp
        self.mine(image,point)
        try:
            self.upload(source,staged)
            check(self.read(staged)==after, "The staged file failed verification.")
            self.quiet()
            self.mine(image,point)
            check(self.read(target)==before, "The selected save changed since the backup. Reconnect and review the slot.")
            reply=self.post("fs/move", **{"from":staged,"to":target,"overwrite":True})
            check(reply.get("ok") and self.read(target)==after, "The replacement could not be verified. Keep the backup.")
        finally:
            self.mine(image,point)
            if tmp in {f["name"] for f in self.entries(point)}:
                self.post("fs/delete",path=staged)

    def apply(self, uid, sid, backup_parent, codec, progress=lambda _:None, expected=None):
        check(USER.fullmatch(uid) and re.fullmatch(r"SARC[0-9]{4}",sid), "Select a story slot.")
        catalog = self.catalog()
        matches = [(u,s) for u in catalog for s in u["slots"] if u["id"]==uid and s["id"]==sid]
        check(len(matches)==1, "The selected profile or slot is no longer available.")
        u,s=matches[0]
        if expected is not None:
            check((s["name"],s["mtime"])==expected, "The save shown in the picker has changed. Connect again before choosing it.")
        image=s["path"]
        self.quiet()
        check(not self.mount_info().get("mounted"), "Another save is open in a save manager.")
        progress("Backing up "+u["name"]+" · "+s["name"]+" · "+sid)
        backup_parent.mkdir(parents=True,exist_ok=True)
        stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        backup=Path(tempfile.mkdtemp(dir=backup_parent,prefix=f"{uid}-{sid}-{stamp}-"))
        outer=self.read(image)
        verified_file(backup/("sdimg_SAVEDATA"+sid),outer)
        info={"game":TITLE,"profile":u["name"],"user_id":uid,"slot":sid,"mission":s["name"],"original_image_sha256":sha256(outer).hexdigest()}
        verified_file(backup/"slot.json",json.dumps(info,indent=2,ensure_ascii=False).encode())
        try:
            check(self.read(image)==outer,"The slot changed during backup. Retry after the game closes.")
            progress("Checking the original story file")
            with self.opened(image) as point:
                before=self.read(point+"/"+sid)
                verified_file(backup/sid,before)
                after,stats=early_cheats.transform(before,codec)
                if after!=before:
                    progress("Writing and verifying the selected slot")
                    with tempfile.TemporaryDirectory(prefix="gta-early-cheats-") as td:
                        local=Path(td)/sid
                        verified_file(local,after)
                        self.swap(image,point,sid,before,after,local)
            if after!=before:
                progress("Reopening the finalized slot for verification")
                with self.opened(image) as point:
                    check(self.read(point+"/"+sid)==after,"The finalized slot differs from the verified edit.")
        except Exception as exc:
            raise Problem(f"{exc}\nBackup: {backup}") from exc
        return {"already":after==before,"profile":u["name"],"slot":sid,"mission":s["name"],
                "changed":stats,"backup":str(backup),"original":sha256(before).hexdigest(),"verified":sha256(after).hexdigest()}
