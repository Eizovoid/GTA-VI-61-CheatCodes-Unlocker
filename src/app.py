"""Desktop UI for the GTA VI personal story-save editor."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import tempfile
import zipfile
import subprocess
import sys
import threading
import time
import webbrowser
import console
import early_cheats
import helper_setup

ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
def appdata():
    if sys.platform == "darwin":
        return Path.home()/"Library"/"Application Support"/"GTA VI Early Cheats"
    return Path(os.environ.get("LOCALAPPDATA",Path.home()))/"GTA VI Early Cheats"

def get_codec():
    if getattr(sys, "frozen", False) and sys.platform == "darwin" and not os.environ.get("SSL_CERT_FILE"):
        import certifi
        os.environ["SSL_CERT_FILE"]=certifi.where()
    path=early_cheats.default_codec()
    if path.is_file():
        return path
    return early_cheats.install_codec()

class Desktop:
    def __init__(self):
        self.token=secrets.token_urlsafe(32)
        self.lock=threading.RLock()
        self.worker=ThreadPoolExecutor(max_workers=1)
        self.engine=None
        self.sidecar=None
        self.console=None
        self.profiles=[]
        self.revision=""
        self.status={"stage":"idle","message":"Enter your console’s IP address."}
        self.last_seen=time.monotonic()

    def state(self,stage,message,**extras):
        with self.lock:self.status={"stage":stage,"message":message,**extras}

    def local_engine(self):
        if self.engine:return self.engine
        if self.sidecar is not None:
            self.sidecar.terminate()
            self.sidecar.wait(timeout=10)
            self.sidecar=None
        standard=console.Engine()
        try:
            routes=standard.call("openapi.json",timeout=2)["paths"]
            if all("/api/"+p in routes for p in ("ps5/saves/owner","ps5/fs/read-preview","ps5/saves/open","transfer/file")):
                self.engine=standard
                return standard
        except (OSError, ValueError, KeyError, console.Problem):
            pass
        windows=sys.platform=="win32"
        filename="ps5upload-engine.exe" if windows else "ps5upload-engine"
        expected=("6dabaf1361c00cb411060ada4ece6237978930027271bdbdfea51b480f9d3ed0" if windows
                  else "d17e89fe230426c95c35e18509b9d9ece0c818545422fa882ad47ab84f258ffd")
        executable=appdata()/"Engine"/expected[:12]/filename
        if not executable.is_file() or hashlib.sha256(executable.read_bytes()).hexdigest()!=expected:
            executable.parent.mkdir(parents=True,exist_ok=True)
            with zipfile.ZipFile(ASSETS/"engine.zip") as package:
                binary=package.read(filename)
            console.check(hashlib.sha256(binary).hexdigest()==expected,"The bundled desktop engine failed verification.")
            with tempfile.NamedTemporaryFile(dir=executable.parent,delete=False) as f:
                tmp=Path(f.name)
            try:
                tmp.write_bytes(binary);tmp.chmod(0o700);os.replace(tmp,executable)
            finally:tmp.unlink(missing_ok=True)
        with closing(socket.socket()) as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        env={k:v for k,v in os.environ.items() if not k.startswith("PS5UPLOAD_")}
        env.update(PS5UPLOAD_ENGINE_PORT=str(port))
        self.sidecar=subprocess.Popen([str(executable)],env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        engine=console.Engine(port)
        for _ in range(100):
            if self.sidecar.poll() is not None:break
            try:
                if engine.call("version",timeout=1).get("version")=="12.6.31":
                    self.engine=engine
                    return engine
            except (OSError, ValueError, console.Problem):pass
            time.sleep(.1)
        raise console.Problem("The included desktop engine could not start.")

    def dispatch(self,action,payload):
        with self.lock:
            console.check(self.status["stage"]!="busy","An operation is already running.")
            if action in ("connect","stage-helper"):
                self.profiles=[];self.revision="";self.console=None
            elif action=="unlock":
                console.check(self.console and self.revision and payload.get("revision")==self.revision,
                              "Connect again before selecting a slot.")
                uid,sid=payload.get("user"),payload.get("slot")
                console.check(any(u["id"]==uid and any(s["id"]==sid for s in u["slots"]) for u in self.profiles),
                              "Select a slot under the displayed profile.")
            else:raise console.Problem("Unknown action.")
            self.state("busy",{"connect":"Connecting to the PS5…","stage-helper":"Checking for an existing helper…","unlock":"Checking the selected slot…"}[action])
            self.worker.submit(self.work,action,payload)

    def work(self,action,payload):
        try:
            if action in ("connect","stage-helper"):
                notice = ""
                if action == "stage-helper":
                    address = console.Console(None,payload["address"]).addr
                    try:
                        notice = helper_setup.send(address, lambda version: helper_setup.local_helper(sys.executable,ASSETS,version))
                    except Exception as exc:
                        raise console.Problem(f"{exc} If needed, load your usual helper manually and choose Connect.") from exc
                device=console.Console(self.local_engine(),payload["address"])
                deadline = time.monotonic() + (9 if action == "stage-helper" else 0)
                while True:
                    try:
                        users=device.catalog()
                        break
                    except Exception as exc:
                        reason=str(exc)
                        warming=any(k in reason.lower() for k in ("helper_not_ava1","connection refused","connection reset","connection lost","timed out"))
                        if warming and time.monotonic() < deadline:
                            time.sleep(.75)
                            continue
                        if "helper_not_ava1" in reason.lower():
                            if action == "connect":
                                raise console.Problem("The PS5 loader is available but the save helper did not answer. Choose Send session helper to start it.") from exc
                            raise console.Problem("The save service did not answer after Send. Check the helper notification on the PS5, then use Connect or load your normal helper manually.") from exc
                        if action == "stage-helper":
                            raise console.Problem(f"The helper did not provide a usable save connection. {reason} If needed, load the helper manually and choose Connect.") from exc
                        raise console.Problem(f"Could not read saves from {device.addr}. If the helper has stopped, choose Send session helper. {reason}") from exc
                with self.lock:
                    self.console=device;self.profiles=users;self.revision=secrets.token_hex(10)
                    # Return the IDs and human-readable PS5 metadata only.
                    public=[dict(id=u["id"],name=u["name"],slots=[{k:s[k] for k in ("id","name","mtime")} for s in u["slots"]]) for u in users]
                    self.state("connected",(notice+" " if notice else "")+"Connected. Choose a profile and a story slot.",profiles=public,revision=self.revision)
            else:
                self.state("busy","Preparing the verified save-format helper on this computer…")
                codec=get_codec()
                original=next(s for u in self.profiles if u["id"]==payload["user"] for s in u["slots"] if s["id"]==payload["slot"])
                result=self.console.apply(payload["user"],payload["slot"],appdata()/"Backups",codec,
                        lambda msg:self.state("busy",msg),expected=(original["name"],original["mtime"]))
                self.state("done","All 62 cheats were already unlocked." if result["already"] else "All 62 cheat unlocks verified.",result=result)
        except Exception as exc:
            self.state("error",str(exc))

def serve():
    model=Desktop()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def send(self,code,content,b):
            self.send_response(code);self.send_header("Content-Type",content);self.send_header("Content-Length",str(len(b)))
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers();self.wfile.write(b)
        def local(self):
            return self.headers.get("Host")==self.server.address
        def auth(self):
            origin=self.headers.get("Origin")
            return self.local() and origin in (None,"http://"+self.server.address) and secrets.compare_digest(
                self.headers.get("Authorization",""), "Bearer "+model.token)
        def do_GET(self):
            if self.path=="/" and self.local():return self.send(200,"text/html; charset=utf-8",(ASSETS/"index.html").read_bytes())
            if self.path=="/state" and self.auth():
                with model.lock:
                    model.last_seen=time.monotonic();data=json.dumps(model.status).encode()
                return self.send(200,"application/json",data)
            self.send(404,"text/plain",b"Not found")
        def do_POST(self):
            if not self.auth():return self.send(403,"text/plain",b"Forbidden")
            try:
                n=int(self.headers.get("Content-Length","0"))
                console.check(0<n<=2048,"Invalid request.")
                payload=json.loads(self.rfile.read(n));action=self.path.removeprefix("/")
                if action=="quit":
                    with model.lock:console.check(model.status["stage"]!="busy","Wait for the current operation to finish.")
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                else:model.dispatch(action,payload)
                self.send(200,"application/json",b'{"ok":true}')
            except (ValueError,KeyError,TypeError,console.Problem) as exc:
                self.send(400,"application/json",json.dumps({"error":str(exc)}).encode())
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    server.address="127.0.0.1:"+str(server.server_port)
    def watchdog():
        while True:
            time.sleep(20)
            with model.lock:
                if model.status["stage"]!="busy" and time.monotonic()-model.last_seen>300:break
        server.shutdown()
    threading.Thread(target=watchdog,daemon=True).start()
    url="http://"+server.address+"/#"+model.token
    if "--print-url" in sys.argv:
        print(url,flush=True)
    else:webbrowser.open(url)
    try:server.serve_forever()
    finally:
        model.worker.shutdown(wait=True)
        server.server_close()
        if model.sidecar and model.sidecar.poll() is None:
            model.sidecar.terminate()
            model.sidecar.wait(timeout=8)

if __name__=="__main__":serve()
