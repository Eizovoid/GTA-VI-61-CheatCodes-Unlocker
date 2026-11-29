"""Load the fixed PS5Upload release for one session through the console’s existing elfldr."""
from ftplib import FTP, all_errors
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
import sys
import tempfile
import socket
import time
from uuid import uuid4

ELF = "ps5upload-12.6.31.elf"
DIGEST = "57bc3a0df33226c7f37c9d870aa21ec549dedb2414c09e8c47e647d14f125e45"
SETTINGS = b'{"enabled":false,"tile":false}\n'
LOADER_PORT = 9021
HELPER_PORT = 9120
RECENT_SENDS = {}
STARTUP_GRACE_SECONDS = 45
DEFAULT_VERSION = "12.6.31"
# Stock Minion artwork differs between releases. Pick a verified helper whose
# built-in launcher files match the installation already on the console.
STOCK_HELPERS = {
    DEFAULT_VERSION: (12246144, DIGEST, "a27e1d661f07ed08d5a566c23ced3199766d8e82e1a4a7f1d72123fe6245fc68"),
    "13.0.3": (13143672, "541fb8d90cfab80b710f7f6fc3674c1619e2d7581f49bd566d5a236904615ec0", "6ffe6095d270f0b6967c53b6777e6e8d8d871c6b76b34cc4a7b27efd26c685d5"),
}
TILE = "PSUP00001"
TILE_SOURCE = "/data/ps5upload/tile/" + TILE
TILE_PARAM_SHA = "84113c319507b0d258c10bfdd7c099e63f30d6344f305927d26930781e448695"
TILE_EBOOT_SHA = "ef98bdadab16cf3f32dc429652dcbc97c06d13b6eebdb6f959238767257ad258"


def local_helper(executable, assets, version=DEFAULT_VERSION):
    from urllib.request import urlopen
    binary = Path(executable).resolve()
    name = "ps5upload-" + version + ".elf"
    packaged_name = "GTA-VI-Early-Cheats-Session-Helper-" + version + ".elf"
    size, digest, _ = STOCK_HELPERS[version]
    folders = [assets.parent / "PS5 Helper"]
    for parent in binary.parents:
        if parent.suffix == ".app":
            folders.insert(0, parent.parent / "PS5 Helper")
            break
    for folder in folders:
        for filename in (packaged_name, name):
            path = folder / filename
            if path.is_file():
                data = path.read_bytes()
                if len(data) != size or sha256(data).hexdigest() != digest:
                    raise ValueError("The console helper failed its release fingerprint check.")
                return data
    if sys.platform == "darwin":
        cache = Path.home()/"Library"/"Caches"
    elif os.name == "nt":
        cache = Path(os.environ.get("LOCALAPPDATA") or Path.home()/"AppData"/"Local")
    else:
        cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home()/".cache")
    target = cache/"GTA VI Early Cheats"/"Helpers"/digest/name
    if target.is_file() and target.stat().st_size == size:
        data = target.read_bytes()
        if sha256(data).hexdigest() == digest:
            return data
    # Only official, pinned versions in STOCK_HELPERS can be selected.
    with urlopen("https://github.com/phantomptr/ps5upload/releases/download/v"+version+"/"+name, timeout=40) as response:
        data = response.read(size + 1)
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise ValueError("The downloaded console helper failed its release fingerprint check.")
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
        tmp = Path(output.name)
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return data


def names(ftp, path):
    return {item.rstrip("/").rsplit("/", 1)[-1].casefold() for item in ftp.nlst(path)} - {"", ".", ".."}


def file_digest(ftp, path):
    digest = sha256()
    ftp.retrbinary("RETR " + path, digest.update, 128 * 1024)
    return digest.hexdigest()


def verified_directory(ftp, parent, directory, filename, data):
    """Publish a complete directory. A populated destination is never overwritten."""
    expected = sha256(data).hexdigest()
    if directory in names(ftp, parent):
        raise ValueError("The setup destination already exists. Reconnect to check it.")
    temporary = parent + "/.early-cheats-" + uuid4().hex
    ftp.mkd(temporary)
    pending = temporary + "/" + filename
    try:
        ftp.storbinary("STOR " + pending, BytesIO(data), 128 * 1024)
        if file_digest(ftp, pending) != expected:
            raise ValueError("The file copied to the PS5 did not pass verification.")
        if directory in names(ftp, parent):
            raise ValueError("The destination appeared during setup. Reconnect before continuing.")
        ftp.rename(temporary, parent + "/" + directory)
    except Exception:
        # These are the unique temporary paths created by this operation.
        try:
            if filename.casefold() in names(ftp, temporary):
                ftp.delete(pending)
            ftp.rmd(temporary)
        except Exception:
            pass
        raise


def ftp_bytes(ftp, path, limit):
    result = bytearray()
    def collect(block):
        if len(result) + len(block) > limit:
            raise ValueError("Unexpected file size while checking "+path)
        result.extend(block)
    ftp.retrbinary("RETR "+path, collect, 128*1024)
    return bytes(result)


def tile_requested(ftp, directory):
    """Return the upstream enabled && tile decision, or None for an absent file."""
    if "webui.json" not in names(ftp, directory):
        return None
    raw = ftp_bytes(ftp, directory + "/webui.json", 4096)
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate setting")
        return obj
    try:
        if b"\\" in raw or not raw.lstrip().startswith(b"{"):
            raise ValueError("Unsupported preference syntax")
        prefs = json.loads(raw, object_pairs_hook=unique)
        for key in ("enabled","tile","lan","start_cheats"):
            if type(prefs.get(key, True)) is not bool:
                raise ValueError("Invalid boolean preference")
        return prefs.get("enabled", True) and prefs.get("tile", True)
    except (TypeError, ValueError) as exc:
        raise ValueError("Cannot verify the existing Minion settings. They were kept intact.") from exc


def registered_tile(ftp):
    """Read the install record locally. Never mount or edit the live console database."""
    import sqlite3
    import tempfile
    directory = "/system_data/priv/mms"
    # Include a WAL when present, and reject a changing transaction rather than
    # deciding whether to start from a torn snapshot.
    for _ in range(2):
        listing = names(ftp, directory)
        if "app.db-journal" in listing:
            raise ValueError("The PS5 is updating its application database. Try Send again in a moment.")
        wal = ftp_bytes(ftp, directory+"/app.db-wal", 64*1024*1024) if "app.db-wal" in listing else None
        db = ftp_bytes(ftp, directory+"/app.db", 64*1024*1024)
        latest = names(ftp, directory)
        if "app.db-journal" in latest or ("app.db-wal" in latest) != (wal is not None):
            continue
        if wal is not None and sha256(wal).hexdigest() != file_digest(ftp,directory+"/app.db-wal"):
            continue
        if sha256(db).hexdigest() != file_digest(ftp,directory+"/app.db"):
            continue
        with tempfile.TemporaryDirectory(prefix="early-cheats-tile-") as tmp:
            path = Path(tmp)/"app.db"
            path.write_bytes(db)
            if wal:
                (path.parent/"app.db-wal").write_bytes(wal)
            conn = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
            try:
                conn.execute("PRAGMA query_only=ON")
                conn.execute("PRAGMA trusted_schema=OFF")
                tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                found_any = False
                has_content_table = False
                for (table,) in tables:
                    if not table.replace("_", "").isalnum():
                        continue
                    table = '"'+table+'"'
                    columns = {row[1].lower() for row in conn.execute("PRAGMA table_info("+table+")")}
                    if "titleid" not in columns:
                        continue
                    is_content = "metadatapath" in columns
                    has_content_table |= is_content
                    if conn.execute("SELECT 1 FROM "+table+" WHERE titleId=? LIMIT 1",(TILE,)).fetchone():
                        if is_content:
                            return True
                        found_any = True
                return found_any and not has_content_table
            finally:
                conn.close()
    raise ValueError("The PS5 application database changed during the check. Try Send again.")


def directory_entries(ftp, path):
    """Return case-preserving basenames suitable for subsequent FTP commands."""
    entries = []
    for entry in ftp.nlst(path):
        name = entry.rstrip("/").rsplit("/",1)[-1]
        if name not in ("", ".", "..") and all(ord(c) >= 32 and ord(c) != 127 for c in name):
            entries.append(name)
    return entries


def installed_helper_release(ftp, data_entries):
    """Check stored helper identities and the most recent startup. Never infer a release from its icon."""
    import re
    parents = ["/data"]
    if "ps5upload" in data_entries:
        parents.append("/data/ps5upload")
    root = "/data/pldmgr/payloads"
    if "pldmgr" in data_entries and "payloads" in names(ftp,"/data/pldmgr"):
        parents.append(root)
        for child in directory_entries(ftp,root):
            if child in ("local","repo"):
                path = root+"/"+child
                parents.append(path)
                parents.extend(path+"/"+d for d in directory_entries(ftp,path)
                               if "ps5upload" in re.sub(r"[-_ ]","",d.lower()) and not d.lower().endswith((".elf",".bin",".txt",".json"))
                               and not any(n in d.lower() for n in ("elfldr","installer","uninstall","daemon")))
            elif child.lower() == "ps5upload":
                parents.append(root+"/"+child)
    if "payloads" in data_entries:
        parents.append("/data/payloads")
    if "etahen" in data_entries:
        for n in directory_entries(ftp,"/data"):
            if n.lower()=="etahen" and "payloads" in names(ftp,"/data/"+n):
                parents.append("/data/"+n+"/payloads")
    candidates = set()
    for parent in parents:
        for name in directory_entries(ftp,parent):
            lower = name.lower()
            if lower.startswith("ps5upload") and lower.endswith(".elf") and not any(
                    part in lower for part in ("elfldr","installer","uninstall","daemon")):
                candidates.add(parent+"/"+name)
    versions = set()
    for path in sorted(candidates):
        # Some official PS5Upload clients personalize their helper. Never
        # substitute stock bytes for an unrecognized or locally customized ELF.
        ftp.voidcmd("TYPE I")
        size = ftp.size(path)
        possible = [v for v, entry in STOCK_HELPERS.items() if entry[0]==size]
        digest = file_digest(ftp,path) if possible else None
        matched = [v for v in possible if STOCK_HELPERS[v][1]==digest]
        if len(matched)!=1:
            raise ValueError("An existing PS5Upload helper is newer, customized or unrecognized. No other version will be sent.")
        versions.add(matched[0])
    # The trace also catches a later, externally sent release, even if an
    # older file is still sitting in Payload Manager.
    recorded = None
    directory = "/data/ps5upload"
    if "ps5upload" in data_entries and "startup.log" in names(ftp,directory):
        path = directory+"/startup.log"
        ftp.voidcmd("TYPE I")
        size = ftp.size(path)
        if size:
            tail = bytearray()
            def take(block):
                if len(tail)+len(block)>96*1024:
                    raise ValueError("PS5Upload startup log changed during the version check. Try Send again.")
                tail.extend(block)
            ftp.retrbinary("RETR "+path,take,16384,rest=max(0,size-64*1024))
            matches = re.findall(rb"(?m)^\d+(?:\.\d+)? pid=\d+ v([^\s]+) ",tail)
            if not matches:
                raise ValueError("The existing helper’s startup version could not be verified.")
            recorded=matches[-1].decode("ascii",errors="replace")
            if recorded not in STOCK_HELPERS:
                raise ValueError("Your PS5 last started PS5Upload "+recorded+". This app will not substitute an older or different release.")
            versions.add(recorded)
    if len(versions)>1:
        raise ValueError("The PS5’s stored and last-started helper versions disagree. Select your intended version in your normal loader.")
    return next(iter(versions),None), bool(candidates)


def verify_installed_tile(ftp, version):
    # With unchanged files and a registered title, the stock helper can reuse
    # its launcher, including rebinding the existing mount after a reboot.
    if not registered_tile(ftp):
        raise ValueError("Minion files exist but its install record is missing. Starting the stock helper could repair or recreate that tile.")
    root = "/user/app/"+TILE
    entries = names(ftp, root)
    link = next((n for n in ("ps5upload.lnk","mount.lnk") if n in entries), None)
    if link is None or ftp_bytes(ftp,root+"/"+link,1024).rstrip(b"\0\r\n") != TILE_SOURCE.encode():
        raise ValueError("The installed Minion points to another launcher location.")
    if (sha256(ftp_bytes(ftp,TILE_SOURCE+"/sce_sys/param.json",4096)).hexdigest() != TILE_PARAM_SHA or
            sha256(ftp_bytes(ftp,TILE_SOURCE+"/eboot.bin",8192)).hexdigest() != TILE_EBOOT_SHA):
        raise ValueError("The installed Minion launcher is customized or has an unsupported layout.")
    icon = sha256(ftp_bytes(ftp,TILE_SOURCE+"/sce_sys/icon0.png",1024*1024)).hexdigest()
    if icon != STOCK_HELPERS[version][2]:
        raise ValueError("The existing Minion artwork differs from the verified helper version. Its files were kept intact.")


def create_missing_settings(ftp, directory):
    """Publish only a missing config. Serialize setup by other copies of this app."""
    lock = directory+"/.early-cheats-settings-setup"
    ftp.mkd(lock)
    tmp = lock+"/webui.json"
    try:
        if "webui.json" not in names(ftp, directory):
            ftp.storbinary("STOR "+tmp, BytesIO(SETTINGS))
            if file_digest(ftp,tmp) != sha256(SETTINGS).hexdigest():
                raise ValueError("The new preference failed verification.")
            if "webui.json" not in names(ftp,directory):
                ftp.rename(tmp, directory+"/webui.json")
    finally:
        if "webui.json" in names(ftp,lock):
            ftp.delete(tmp)
        ftp.rmd(lock)


def plan(ftp):
    """Read-only decision: matching release and whether a missing setting needs creating."""
    app = TILE.lower() in names(ftp, "/user/app")
    meta = TILE.lower() in names(ftp, "/user/appmeta")
    other = TILE.lower() in names(ftp, "/system_data/priv/appmeta")
    directory = "/data/ps5upload"
    data_entries = names(ftp,"/data")
    present = "ps5upload" in data_entries
    version, have_stored_copy = installed_helper_release(ftp, data_entries)
    if app or meta or other:
        if not (app and meta and present):
            raise ValueError("Minion has an incomplete installation. The stock helper might reinstall it.")
        if tile_requested(ftp,directory) is False:
            raise ValueError("The installed tile conflicts with a preference that tells PS5Upload to remove it.")
        if not have_stored_copy or version is None:
            raise ValueError("An installed Minion was found, but its actual helper binary could not be verified. No replacement will be sent.")
        verify_installed_tile(ftp,version)
        return version, None
    version = version or DEFAULT_VERSION
    if not present:
        return version, "directory"
    requested = tile_requested(ftp, directory)
    if requested is None:
        return version, "file"
    if requested:
        raise ValueError("There is no installed tile, but the current preference would create one. Your settings were kept intact.")
    return version, None


def prepare(ftp, get_binary):
    version, missing = plan(ftp)
    binary = get_binary(version)
    size, digest, _ = STOCK_HELPERS[version]
    if len(binary) != size or sha256(binary).hexdigest() != digest:
        raise ValueError("The console helper differs from the official release.")
    # A download may take a while. Recheck before writing a preference or sending.
    if plan(ftp) != (version, missing):
        raise ValueError("The launcher or its settings changed during setup. Try Send again.")
    if missing == "directory":
        verified_directory(ftp, "/data", "ps5upload", "webui.json", SETTINGS)
    elif missing == "file":
        create_missing_settings(ftp, "/data/ps5upload")
    if missing and plan(ftp) != (version, None):
        raise ValueError("Could not verify the new no-tile preference.")
    return binary


def helper_listening(host):
    try:
        with socket.create_connection((host, HELPER_PORT), timeout=2):
            return True
    except ConnectionRefusedError:
        return False


def send(address, get_binary):
    host, _, port = address.partition(":")
    if port and int(port) != HELPER_PORT:
        raise ValueError("Use the PS5 IP alone for a session send. Use Connect for a custom running service.")
    active = "Reused the running helper."
    if helper_listening(host):
        return active
    last = RECENT_SENDS.get(host)
    if last is not None and time.monotonic() - last < STARTUP_GRACE_SECONDS:
        raise ValueError("A helper was sent recently. Give it time to start, then choose Connect.")

    try:
        with FTP() as ftp:
            ftp.connect(host, 2121, timeout=8)
            ftp.login()
            ftp.set_pasv(True)
            binary = prepare(ftp, get_binary)
    except all_errors as exc:
        raise ValueError(f"Cannot verify the launcher using PS5 FTP on port 2121: {exc}") from exc

    # Never forward a candidate chosen by the UI or write the ELF to console storage.
    # A second check covers another client starting the helper during preference setup.
    if helper_listening(host):
        return active
    try:
        channel = socket.create_connection((host, LOADER_PORT), timeout=5)
    except OSError as exc:
        raise ValueError("Could not reach elfldr on port 9021. Start the console’s ELF loader and try again.") from exc
    with channel:
        RECENT_SENDS[host] = time.monotonic()
        channel.settimeout(20)
        try:
            channel.sendall(binary)
            channel.shutdown(socket.SHUT_WR)
        except OSError as exc:
            raise ValueError("The loader connection ended during the send. Check Connect before trying another send.") from exc

    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            if helper_listening(host):
                return "PS5Upload "+version+" was sent for this session through elfldr."
        except OSError:
            pass
        time.sleep(.4)
    raise ValueError("The ELF reached the loader but the helper did not start answering on port 9120. Try Connect when startup finishes.")
