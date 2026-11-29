"""Load the fixed PS5Upload release for one session through the console’s existing elfldr."""
from ftplib import FTP, all_errors
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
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
EXISTING = ("An existing PS5Upload installation or settings folder was found. Start your existing "
            "helper and choose Connect. Your installation and settings were left alone.")


def local_helper(executable, assets):
    binary = Path(executable).resolve()
    candidates = [assets.parent / "PS5 Helper" / ELF]
    for parent in binary.parents:
        if parent.suffix == ".app":
            candidates.insert(0, parent.parent / "PS5 Helper" / ELF)
            break
    for path in candidates:
        if path.is_file():
            data = path.read_bytes()
            if sha256(data).hexdigest() != DIGEST:
                raise ValueError("The console helper differs from the official release. Extract the ZIP again.")
            return data
    raise ValueError("Keep the PS5 Helper folder beside the desktop app in the extracted ZIP.")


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


def disabled_minion(ftp, directory):
    """Accept only unambiguous boolean settings understood by the bundled release."""
    if "webui.json" not in names(ftp, directory):
        return False
    settings = bytearray()
    def take(block):
        if len(settings) + len(block) > 4096:
            raise ValueError("Unexpected PS5Upload preference size. Use the existing helper.")
        settings.extend(block)
    ftp.retrbinary("RETR " + directory + "/webui.json", take, 4096)
    if b"\\" in settings:  # Upstream compares literal key names.
        return False
    try:
        pairs = json.loads(settings, object_pairs_hook=lambda obj: obj)
        if not bytes(settings).lstrip().startswith(b"{"):
            return False
        prefs = dict(pairs)
        return (len(prefs) == len(pairs) and all(type(v) is bool for v in prefs.values())
                and prefs.get("enabled") is False and prefs.get("tile") is False)
    except (ValueError, TypeError):
        return False


def prepare(ftp):
    """Only the no-tile preference may be written here, never a program."""
    for parent in ("/user/app", "/user/appmeta", "/system_data/priv/appmeta"):
        if "psup00001" in names(ftp, parent):
            return False
    directory = "/data/ps5upload"
    if "ps5upload" not in names(ftp, "/data"):
        verified_directory(ftp, "/data", "ps5upload", "webui.json", SETTINGS)
    return disabled_minion(ftp, directory)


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
    active = "The helper port is already active. Choose Connect to use the existing helper."
    if helper_listening(host):
        return active
    last = RECENT_SENDS.get(host)
    if last is not None and time.monotonic() - last < STARTUP_GRACE_SECONDS:
        raise ValueError("A helper was sent recently. Give it time to start, then choose Connect.")

    binary = get_binary()
    if sha256(binary).hexdigest() != DIGEST:
        raise ValueError("The console helper differs from the official release. Extract the ZIP again.")
    try:
        with FTP() as ftp:
            ftp.connect(host, 2121, timeout=8)
            ftp.login()
            ftp.set_pasv(True)
            if not prepare(ftp):
                return EXISTING
    except all_errors as exc:
        raise ValueError("Cannot verify the Minion preference over PS5 FTP on port 2121. The ELF was not sent.") from exc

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
                return "Session helper sent through elfldr. The helper port is responding. Choose Connect."
        except OSError:
            pass
        time.sleep(.4)
    return "ELF sent to elfldr for this session. Startup is unconfirmed. Try Connect in a moment."
