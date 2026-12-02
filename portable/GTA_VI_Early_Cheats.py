#!/usr/bin/env python3
"""GTA VI Early Cheats — portable Python edition for your own PS5 story slots.

Run with Python 3.9+ to open the local profile and slot picker. On Android, use
64-bit Termux. Live console access downloads a SHA-256-pinned PS5Upload engine
on this device if needed; Termux uses its glibc and gcc-libs-glibc packages.
Use --file for exported saves; that mode does not require a connection engine.
An ASAV-format helper from alfizari is verified and cached on first use.

Game and map: EizoVoid, PPSA38500 01.002.001. Upstream transports:
https://github.com/phantomptr/ps5upload/releases/tag/v12.6.31
https://github.com/alfizari/GTA-6-Save-decrypt
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import csv
from datetime import datetime, timezone
from ftplib import FTP, all_errors
import hashlib
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
from io import BytesIO
from ipaddress import ip_address
import json
import os
from pathlib import Path
import platform
import re
import secrets
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener, urlopen
from uuid import uuid4
import webbrowser

APP = "GTA VI Early Cheats"
HERE = Path(__file__).resolve().parent
MAP_SHA = "0c4cc4e3dd68d3eb445fcc3c5e42ecf09850c5a215d96bdeeded4598ee0cfc72"
CODEC_SHA = "c3d68ab1112b276d2bb91ceab80ad757e29e5216860b111b9e23ed3574605be4"
CODEC_URL = "https://raw.githubusercontent.com/alfizari/GTA-6-Save-decrypt/ea3b8f4b83cd50c49c253016258994c5e912d7a9/gta6_save_tool.py"
STORY = 0xca39875f
IDS, STATES = "$0xc17a88eb", "$0xd681b464"
CHALLENGES = "$0x3000010d"
SET_ID, RECORDS = "$0xe3232852", "$0x272d68ad"
TRACKER, COMPLETE, PARAM = "$0xb96168ee", "$0x5b6d61b8", "$0xb7440b46"
CHEAT_SET = 0xd6d53427
EMPTY = {"$type": "0x209f39e2"}
GROUPS = (("CodeSaveBlocks", "$0x7a47cb05"), ("ScriptSaveBlocks", "$0x24d043f2"))
HEX = re.compile(r"\$0x[0-9a-fA-F]{8}\Z")
WS = re.compile(r"[ \r\n\t]*")


class SaveError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise SaveError(message)


DEC = json.JSONDecoder()


def skip(text, pos):
    return WS.match(text, pos).end()


CHEAT_CSV = """name,unlock_hash,tracker_hash,buttons
"$250,000",7f287fc1,93c167e8,UP RIGHT DOWN LEFT UP LEFT DOWN RIGHT
Drunk,1dbf68a3,731194da,UP LEFT RIGHT UP UP LEFT RIGHT UP LEFT RIGHT
Raise Heat Level,008ed056,eb403ceb,LEFT DOWN RIGHT DOWN UP DOWN UP
Raise Wanted Level,b4d6e48e,6ea8045f,LEFT DOWN RIGHT DOWN UP RIGHT UP
Super Jump,5469bc9c,0c7d4ae2,DOWN UP UP DOWN UP DOWN UP DOWN UP UP
Unlimited Focus,c8ebd173,1c461386,DOWN UP UP DOWN UP DOWN UP DOWN UP RIGHT
No Fall Damage,19129ec4,91a70a6b,DOWN UP UP UP UP UP UP UP DOWN
Parachute,469e81ec,e29bc6d2,RIGHT UP LEFT UP RIGHT UP LEFT UP RIGHT
Body Armor,aa4633e9,33ac72c7,DOWN UP LEFT UP UP UP UP UP DOWN DOWN
Repair Vehicle,d0a22d4c,9a79a2b4,RIGHT DOWN DOWN RIGHT DOWN RIGHT RIGHT DOWN
Unlimited Nitrous,fde0f9ee,25f5ca4f,RIGHT DOWN DOWN RIGHT DOWN RIGHT RIGHT LEFT
Max Ammo,9dee5781,69ea7515,DOWN UP RIGHT DOWN LEFT LEFT UP UP DOWN LEFT
Infinite Ammo,3adb11e6,ab40ebc9,DOWN UP RIGHT DOWN LEFT LEFT UP DOWN DOWN DOWN
No Reload,813bb5b8,45114a22,DOWN UP RIGHT DOWN LEFT LEFT UP DOWN DOWN UP
All Explosive Weapons,6f326b08,e7fb8d9d,RIGHT UP LEFT UP RIGHT UP LEFT UP LEFT
Incendiary Ammo,65f55e03,b47e7a74,DOWN UP RIGHT DOWN LEFT DOWN UP RIGHT DOWN DOWN
Exploding Bottles,92817186,3ad12871,DOWN UP LEFT LEFT RIGHT DOWN DOWN UP LEFT
Explosive Shotgun,64957d65,4d256389,DOWN UP RIGHT DOWN LEFT DOWN UP RIGHT DOWN LEFT
Hauners H-AT,f57f51bf,2185857e,RIGHT UP LEFT UP RIGHT UP LEFT UP UP
Attack Force,6c8e9cd4,7251a43b,DOWN UP LEFT LEFT RIGHT DOWN DOWN UP DOWN
Exploding Balls,56bb6e7c,357874b7,DOWN UP LEFT LEFT RIGHT DOWN DOWN UP RIGHT
Vehicle Force,1e0527b4,9b29a915,DOWN UP LEFT LEFT RIGHT DOWN LEFT UP DOWN
Interstate Ambulance,8d026b8a,03ace5ed,LEFT UP RIGHT DOWN LEFT RIGHT RIGHT RIGHT
Airboat 09,139e9b12,f01756a3,LEFT UP RIGHT DOWN LEFT DOWN UP RIGHT
Bravado Banshee,b92c5887,d40c07aa,LEFT UP RIGHT DOWN LEFT RIGHT UP LEFT
Tuff BMX,f0623e2a,69d73f42,LEFT UP RIGHT DOWN LEFT LEFT UP RIGHT
Maibatsu Boomazoom,2891bfcc,fb6c7959,LEFT UP RIGHT DOWN LEFT LEFT UP LEFT
Nagasaki Carbon RS,afbb1143,73049a44,LEFT UP RIGHT DOWN LEFT LEFT UP UP
'65 Vapid Dominator,17f89863,95e3faca,LEFT UP RIGHT DOWN LEFT RIGHT LEFT RIGHT
Progen Emerus,d6b40416,81b4c218,LEFT UP RIGHT DOWN LEFT RIGHT UP RIGHT
Inflatable Flamingo,298f1645,cc6427bc,LEFT UP RIGHT DOWN LEFT DOWN UP DOWN
MTL Pumper,04d370a8,ce2b3393,LEFT UP RIGHT DOWN LEFT RIGHT RIGHT UP
Vapid Stanier G2 Taxi,2429a411,ccda9645,LEFT UP RIGHT DOWN LEFT RIGHT RIGHT LEFT
Hauners P-996 LAZER,9cd9ebef,a976680f,LEFT UP RIGHT DOWN LEFT UP UP DOWN
HVY Bulldozer,474db6d9,869e9aa8,LEFT UP RIGHT DOWN LEFT RIGHT RIGHT DOWN
Lapwing Mallard,26404ec9,71d02e27,LEFT UP RIGHT DOWN LEFT UP UP UP
Brimstone Golfer,e13de1d8,5d5dc42e,LEFT UP RIGHT DOWN LEFT RIGHT UP DOWN
Hauners Rhino Tank,6a5de5c5,fbd6b7fe,LEFT UP RIGHT DOWN LEFT RIGHT LEFT UP
Maibatsu Sanchez,a7ad0fda,d67c8051,LEFT UP RIGHT DOWN LEFT LEFT RIGHT UP
Nagasaki Sea Sparrow,c6d9590b,6ca2e622,LEFT UP RIGHT DOWN LEFT UP UP RIGHT
Speeder 700 GT,bb1b89c4,c2737d73,LEFT UP RIGHT DOWN LEFT DOWN UP UP
Truffade Thrax,0e0ac767,e9902a97,LEFT UP RIGHT DOWN LEFT RIGHT UP UP
Western Zombie Bobber,2f1e4968,9896d0e2,LEFT UP RIGHT DOWN LEFT LEFT UP DOWN
Move Time Forward,e117791c,d7c77713,DOWN RIGHT UP DOWN RIGHT UP UP
Pause Time of Day,d5998d92,6ae016a0,DOWN RIGHT UP DOWN RIGHT UP LEFT
Cycle Weather,9b194b6f,676be3fa,DOWN RIGHT UP DOWN RIGHT UP RIGHT
Golden Hour,d32171b5,95f34935,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT UP UP
Powdered Sugar,a43f93f2,c77c2c46,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT UP RIGHT
Pinhole,b5fe376f,b0f97f25,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT UP DOWN
Neon Jungle,7ec5c8ff,9f3bdbaa,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT UP LEFT
Yesteryear,90676c42,8194a05c,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT RIGHT UP
Cataclysm,5b080184,7f9c9c6c,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT RIGHT RIGHT
Videotape,6cd2a519,6683ea3b,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT RIGHT DOWN
Dark Mirror,8053cbf3,5428c585,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT RIGHT LEFT
Migraine,91e96f1e,1bb8d4be,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT DOWN UP
Dollhouse,5b9e0288,38d30eda,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT DOWN RIGHT
Bubblegum,bb75eddf,54a75aa0,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT DOWN DOWN
Fast Forward,a8d04890,5ae6671e,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT DOWN LEFT
Fisheye,bb7eeded,303291b7,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT LEFT UP
Faded Glory,853f816f,4664be1b,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT LEFT RIGHT
Pixel Art,980126f2,fe29adb2,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT LEFT DOWN
Hellscape,f1bbda66,0bfc4957,DOWN DOWN UP RIGHT RIGHT UP LEFT LEFT LEFT LEFT
"""


def read_map():
    data = CHEAT_CSV.encode("utf-8")
    require(hashlib.sha256(data).hexdigest() == MAP_SHA, "This script’s built-in cheat map failed validation.")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    unlocks = {int(row["unlock_hash"], 16) for row in rows}
    trackers = {int(row["tracker_hash"], 16) for row in rows}
    require(len(unlocks) == len(trackers) == len(rows) == 62 and STORY not in unlocks, "Invalid cheat map.")
    return unlocks, trackers


def fields(text, pos):
    """Direct object members and their value spans. The input has already been JSON-validated."""
    require(text[pos] == "{", "Expected a save object.")
    pos = skip(text, pos + 1)
    seen = set()
    while text[pos] != "}":
        key, pos = DEC.raw_decode(text, pos)
        require(key not in seen, "Ambiguous duplicate field in an inspected record.")
        seen.add(key)
        pos = skip(text, pos)
        require(isinstance(key, str) and text[pos] == ":", "Invalid save object.")
        start = skip(text, pos + 1)
        _, end = DEC.raw_decode(text, start)
        yield key, start, end
        pos = skip(text, end)
        if text[pos] == "}":
            break
        require(text[pos] == ",", "Invalid save object separator.")
        pos = skip(text, pos + 1)


def items(text, pos):
    require(text[pos] == "[", "Expected a save array.")
    pos = skip(text, pos + 1)
    while text[pos] != "]":
        _, end = DEC.raw_decode(text, pos)
        yield pos, end
        pos = skip(text, end)
        if text[pos] == "]":
            break
        require(text[pos] == ",", "Invalid save array separator.")
        pos = skip(text, pos + 1)


def field(text, pos, key):
    matches = [(start, end) for name, start, end in fields(text, pos) if name == key]
    require(len(matches) == 1, "Missing expected field " + key)
    return matches[0]


def parse_json(data):
    # Real checkpoints contain duplicate keys in unrelated payloads. They are
    # copied verbatim. Check uniqueness when addressing an object with fields().
    return json.loads(data)


def layout(text):
    """Return (section ID, character start, character end) in index order."""
    root = skip(text, 0)
    sections = []
    counts = []
    for group, wrapper in GROUPS:
        start, _ = field(text, root, group)
        count = 0
        for a, b in items(text, start):
            members = list(fields(text, a))
            require(len(members) == 1 and members[0][0] == wrapper, "Unexpected section wrapper.")
            block = list(fields(text, members[0][1]))
            require(len(block) == 1 and HEX.fullmatch(block[0][0]), "Unexpected section identifier.")
            sections.append((int(block[0][0][3:], 16), a, b))
            count += 1
        counts.append(count)
    require(all(sections[i-1][2] <= sections[i][1] for i in range(1, len(sections))), "Unrecognized section order.")
    return counts, sections


def byte_layout(text, sections):
    result = []
    cursor = byte = 0
    for code, start, end in sections:
        byte += len(text[cursor:start].encode("utf-8"))
        length = len(text[start:end].encode("utf-8"))
        result.append((code, byte, length))
        cursor, byte = end, byte + length
    return result


def get_data(array, expected_type):
    require(isinstance(array, dict) and array.get("$content") == expected_type, "Unsupported unlock array type.")
    result = array.get("$data", [])
    require(isinstance(result, list), "Unsupported unlock array contents.")
    return result


def patch_text(text, unlocks, trackers):
    # The parsed document doubles as a structural oracle for the edited text.
    oracle = parse_json(text)
    require(isinstance(oracle, dict) and all(isinstance(oracle.get(k), list) for k, _ in GROUPS), "Expected a GTA VI story save.")
    counts, sections = layout(text)
    edits = []
    seen_unlocks, seen_trackers = set(), set()
    story_seen = False
    challenge_sets = unlock_changes = tracker_changes = 0

    def replace(a, b, value):
        new = json.dumps(value, ensure_ascii=True, separators=(",", ":"))
        # Keep the original index layout when possible. JSON allows trailing whitespace.
        pad = max(0, len(text[a:b].encode("utf-8")) - len(new))
        edits.append((a, b, new + " " * pad))

    for wrap, (code, start, _) in zip(oracle["CodeSaveBlocks"], sections):
        payload = wrap[GROUPS[0][1]]
        key = next(iter(payload))
        section = payload[key]
        if not isinstance(section, dict):
            continue
        objpos, _ = field(text, start, GROUPS[0][1])
        spos, _ = field(text, objpos, key)
        if IDS in section and STATES in section:
            ids = get_data(section[IDS], "int_array")
            states = get_data(section[STATES], "char_array")
            require(len(ids) == len(states), "Mismatched unlock IDs and states.")
            if not ids:
                continue
            require(all(type(h) is int and -(1<<31) <= h < (1<<32) for h in ids), "Invalid unlock IDs.")
            value_pos, _ = field(text, spos, STATES)
            arr_pos, _ = field(text, value_pos, "$data")
            for i, (a, b) in enumerate(items(text, arr_pos)):
                h = ids[i] & 0xffffffff
                if h != STORY and h not in unlocks:
                    continue
                if h == STORY:
                    require(not story_seen, "Story unlock marker occurs more than once.")
                    story_seen = True
                else:
                    require(h not in seen_unlocks, "A cheat unlock occurs more than once.")
                    seen_unlocks.add(h)
                old = states[i]
                require(type(old) is int and 0 <= old <= 255, "Unsupported cheat unlock state.")
                new = old | 2
                if old != new:
                    replace(a, b, new)
                    states[i] = new
                    unlock_changes += 1
        if key == CHALLENGES:
            def groups(node, pos):
                if isinstance(node, dict):
                    sid = node.get(SET_ID)
                    if isinstance(sid, dict) and str(sid.get("$data", "")).lower() == hex(CHEAT_SET):
                        yield node, pos
                        return
                    for k, a, _ in fields(text, pos):
                        if isinstance(node[k], (list, dict)):
                            yield from groups(node[k], a)
                elif isinstance(node, list):
                    for v, (a, _) in zip(node, items(text, pos)):
                        if isinstance(v, (list, dict)):
                            yield from groups(v, a)
            for group, pos in groups(section, spos):
                challenge_sets += 1
                records = group.get(RECORDS)
                require(isinstance(records, list), "Invalid cheat challenge group.")
                arr, _ = field(text, pos, RECORDS)
                for record, (a, _) in zip(records, items(text, arr)):
                    ident = record[TRACKER]["$data"]
                    require(isinstance(ident, str) and re.fullmatch(r"0x[\da-fA-F]{8}", ident), "Malformed challenge ID.")
                    h = int(ident, 16)
                    if h not in trackers:
                        continue
                    require(h not in seen_trackers, "A cheat challenge occurs twice.")
                    seen_trackers.add(h)
                    require(type(record[COMPLETE]) is bool and isinstance(record[PARAM], dict) and "$type" in record[PARAM], "Unsupported cheat challenge structure.")
                    # Completed records already satisfy the condition. Preserve their original parameters.
                    if record[COMPLETE]:
                        continue
                    tracker_changes += 1
                    for k, value in ((COMPLETE, True), (PARAM, EMPTY)):
                        if record[k] == value:
                            continue
                        first, last = field(text, a, k)
                        replace(first, last, value)
                        record[k] = value

    require(story_seen and challenge_sets == 1 and seen_unlocks == unlocks and seen_trackers == trackers,
            f"Unsupported checkpoint layout. Found {len(seen_unlocks)}/62 unlocks and {len(seen_trackers)}/62 cheat challenges.")
    cursor = 0
    chunks = []
    for a, b, repl in sorted(edits):
        require(cursor <= a <= b, "Overlapping save fields.")
        chunks.extend((text[cursor:a], repl))
        cursor = b
    chunks.append(text[cursor:])
    new_text = "".join(chunks)
    require(parse_json(new_text) == oracle, "Verification failed: unexpected gameplay data changed.")
    return new_text, (unlock_changes, tracker_changes)


def jsav_parts(data):
    require(len(data) >= 16, "Truncated JSAV header.")
    magic, version, nc, ns = struct.unpack_from("<4sIII", data)
    require(magic == b"JSAV" and version == 3, "Only JSAV v3 story saves are supported.")
    end_table = 16 + 20 * (nc + ns)
    require(end_table <= len(data), "Truncated JSAV index.")
    base = end_table
    while base < len(data) and data[base] == 0:
        base += 1
    end = len(data.rstrip(b"\0"))
    text = data[base:end].decode("utf-8")
    parse_json(text)
    counts, sections = layout(text)
    require(counts == [nc, ns], "Section count differs from JSAV index.")
    offsets = byte_layout(text, sections)
    for i, (key, p, size) in enumerate(offsets):
        h, _, _, o, n = struct.unpack_from("<5I", data, 16 + i*20)
        require((h, o, n) == (key, p + base, size), "Section hash, offset or length does not match the JSAV body.")
    return base, end, text


def patch_jsav(data, unlocks, trackers):
    base, end, text = jsav_parts(data)
    new_text, stats = patch_text(text, unlocks, trackers)
    if new_text == text:
        return data, stats
    body = new_text.encode("utf-8")
    head = bytearray(data[:base])
    _, sections = layout(new_text)
    for i, (_, o, n) in enumerate(byte_layout(new_text, sections)):
        struct.pack_into("<II", head, 16 + i*20 + 12, base+o, n)
    if len(body) == end-base:
        pad = len(data)-end
    else:
        require(len(data)%16 == 0 and 0 < len(data)-end <= 16, "Unknown JSAV padding format for a size-changing edit.")
        pad = 16-(base+len(body))%16
    result = bytes(head)+body+b"\0"*pad
    require(jsav_parts(result)[2] == new_text, "Rebuilt JSAV failed index verification.")
    return result, stats


def load_codec(path):
    path = Path(path)
    require(path.is_file(), "ASAV input needs the verified gta6_save_tool.py format helper. Run with internet access once or use --codec with the pinned file.")
    source = path.read_bytes()
    require(hashlib.sha256(source).hexdigest() == CODEC_SHA, "The ASAV format helper differs from the pinned revision. Select the exact helper named in this script.")
    # Execute the bytes that were hashed, avoiding a verify/reopen race or stale .pyc.
    namespace = {"__name__": "gta6_save_tool", "__file__": str(path)}
    exec(compile(source, str(path), "exec"), namespace)
    return namespace["decrypt_save"], namespace["encrypt_save"]


def codec_cache():
    if sys.platform == "darwin":
        base = Path.home()/"Library"/"Caches"
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home()/"AppData"/"Local")
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home()/".cache")
    return base/"GTA-VI-Early-Cheats"/("codec-" + CODEC_SHA + ".py")


def default_codec():
    adjacent = HERE/"gta6_save_tool.py"
    return adjacent if adjacent.is_file() else codec_cache()


def install_codec(target=None):
    """Explicit one-time setup. This function never receives a gameplay file."""
    from urllib.request import Request, urlopen
    target = codec_cache() if target is None else Path(target)
    if target.exists():
        require(hashlib.sha256(target.read_bytes()).hexdigest() == CODEC_SHA, "Cached codec differs from the verified version.")
        return target
    request = Request(CODEC_URL, headers={"User-Agent": "GTA-VI-Early-Cheats/1.0"})
    with urlopen(request, timeout=20) as response:
        data = response.read(1024 * 1024)
    require(hashlib.sha256(data).hexdigest() == CODEC_SHA, "ASAV support download failed verification.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def transform(data, codec_path=None):
    unlocks, trackers = read_map()
    if data.startswith(b"ASAV"):
        require(len(data) >= 0x170, "Truncated ASAV header.")
        require(struct.unpack_from("<III", data, 4) == (1, 1, 3), "Expected a PS5 ASAV v1 story checkpoint (kind 1, mode 3).")
        decode, encode = load_codec(codec_path or default_codec())
        plain, _, info = decode(data, log=lambda _: None)
        require(info.get("ok") and not info.get("index_bad"), "The source save failed integrity validation.")
        changed, stats = patch_jsav(plain, unlocks, trackers)
        if changed == plain:
            return data, stats
        result, ok = encode(changed, data, log=lambda _: None)
        restored, _, check = decode(result, log=lambda _: None)
        require(ok and check.get("ok") and restored == changed, "ASAV round-trip verification failed.")
        return result, stats
    if data.startswith(b"JSAV"):
        return patch_jsav(data, unlocks, trackers)
    if data.lstrip().startswith(b"{"):
        new, stats = patch_text(data.decode("utf-8"), unlocks, trackers)
        return new.encode("utf-8"), stats
    raise SaveError("Select the exported story data (ASAV, JSAV or decoded story JSON). A PS5 sdimg, backup ZIP or Patch Manager XML cannot be read here.")


def write_copy(input_file, destination=None, codec=None):
    src = Path(input_file).expanduser().resolve(strict=True)
    require(src.is_file(), "Choose a story save file.")
    result, stats = transform(src.read_bytes(), codec)
    parent = Path(destination).expanduser().resolve(strict=True) if destination else src.parent
    require(parent.is_dir(), "Choose an existing output folder.")
    folder = Path(tempfile.mkdtemp(prefix="GTA-VI-Early-Cheats-", dir=parent))
    target = folder/src.name
    try:
        with target.open("xb") as f:
            f.write(result)
            f.flush()
            os.fsync(f.fileno())
        require(target.read_bytes() == result, "The output file failed read-back verification.")
    except BaseException:
        target.unlink(missing_ok=True)
        folder.rmdir()
        raise
    return target, stats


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
    check(path.read_bytes() == data, "The local backup failed read-back verification.")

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
                after,stats=transform(before,codec)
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


def send_session_helper(address, get_binary):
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


# Published PS5Upload v12.6.31 release assets. Each cache entry is verified again before use.
RELEASE = "https://github.com/phantomptr/ps5upload/releases/download/v12.6.31/"
ENGINES = {
    ("linux", "arm64"): (117020032, "e989defb9b28535047ca016f046be6ea27f139b1bc70731f09451971c2bba99a"),
    ("linux", "x64"): (122724920, "1f63d72feed79d75ec8fe5ab18389fe01d038a55b60c107d7dd907a57246e658"),
    ("macos", "arm64"): (108849584, "d17e89fe230426c95c35e18509b9d9ece0c818545422fa882ad47ab84f258ffd"),
    ("macos", "x64"): (113490984, "1502f6aaf47ddca13ecf4234eef1600540e541460288dce3ccc503370beb8105"),
    ("windows", "arm64"): (94461440, "995a907922b748e6eb8facbe882662ea3c1b4b2ba761cb57f76c3ce46732a954"),
    ("windows", "x64"): (107629056, "6dabaf1361c00cb411060ada4ece6237978930027271bdbdfea51b480f9d3ed0"),
}
ELF_SIZE = 12246144


def on_android():
    return sys.platform == "android" or hasattr(sys, "getandroidapilevel") or (
        sys.platform.startswith("linux") and "/com.termux/" in str(sys.prefix)
    )


def host_asset():
    machine = platform.machine().lower()
    arch = {"arm64": "arm64", "aarch64": "arm64", "amd64": "x64", "x86_64": "x64"}.get(machine)
    system = "linux" if on_android() or sys.platform.startswith("linux") else {"win32":"windows", "darwin":"macos"}.get(sys.platform)
    if (system, arch) not in ENGINES or struct.calcsize("P") != 8:
        raise Problem(f"Live console mode needs 64-bit Python on x64 or ARM64. Detected {sys.platform}/{machine}. Exported saves can still be edited with --file.")
    suffix = ".exe" if system == "windows" else ""
    return (f"ps5upload-engine-12.6.31-{system}-{arch}{suffix}", *ENGINES[system, arch])


def appdata():
    if sys.platform == "darwin":
        return Path.home()/"Library"/"Application Support"/APP
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home()/"AppData"/"Local")/APP
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local"/"share")/APP


def hash_file(path):
    hasher = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def asset_file(name, size, fingerprint, executable=False, base_url=RELEASE):
    directory = appdata()/"Runtime"/fingerprint[:12]
    dest = directory/name
    if dest.is_file() and dest.stat().st_size == size and hash_file(dest) == fingerprint:
        return dest
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    print(f"Downloading {name} ({size / 1024**2:.0f} MiB) to this device…", file=sys.stderr, flush=True)
    request = Request(base_url + name, headers={"User-Agent": "GTA-VI-Early-Cheats-Python/1.0"})
    tmp = None
    try:
        with urlopen(request, timeout=40) as response, tempfile.NamedTemporaryFile(dir=directory, delete=False) as out:
            tmp = Path(out.name)
            digest = hashlib.sha256()
            count = 0
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                count += len(block)
                check(count <= size, "The release download exceeded the expected size.")
                out.write(block)
                digest.update(block)
            out.flush()
            os.fsync(out.fileno())
        check(count == size and digest.hexdigest() == fingerprint, "The release file failed its size or SHA-256 check.")
        tmp.chmod(0o700 if executable else 0o600)
        os.replace(tmp, dest)
        return dest
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def console_elf(version=DEFAULT_VERSION):
    size, fingerprint, _ = STOCK_HELPERS[version]
    base_url = "https://github.com/phantomptr/ps5upload/releases/download/v"+version+"/"
    return asset_file("ps5upload-"+version+".elf",size,fingerprint,base_url=base_url).read_bytes()


def termux_libs():
    return Path(os.environ.get("PREFIX") or sys.prefix)/"glibc"/"lib"


def termux_ready():
    lib = termux_libs()
    return (lib/"ld.so").is_file() and (lib/"libgcc_s.so.1").is_file()


def setup_termux():
    """Use Termux's own signed package repositories, only after the user's explicit choice."""
    import shutil
    pkg = shutil.which("pkg")
    check(on_android() and pkg, "This setup option is for the Termux Android app.")
    if termux_ready():
        print("Termux console support is ready.")
        return
    for packages in (["glibc-repo"], ["glibc", "gcc-libs-glibc"]):
        subprocess.run([pkg, "install", *packages], check=True)
    check(termux_ready(), "Termux installed the packages, but its glibc loader or libgcc could not be found.")


def get_codec():
    path = default_codec()
    if path.is_file():
        return path
    print("Downloading the verified ASAV format helper to this device…", file=sys.stderr, flush=True)
    return install_codec()


class Transport:
    def __init__(self):
        self.engine = None
        self.process = None

    def close(self):
        p, self.process = self.process, None
        self.engine = None
        if p is None:
            return
        if p.stdin:
            p.stdin.close()
        try:
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:
                p.wait(timeout=4)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

    def connect(self):
        if self.engine is not None and (self.process is None or self.process.poll() is None):
            return self.engine
        self.close()
        # A different Android app has a different private filesystem. Transfers
        # use device-local backup paths, so use our own engine under Termux.
        if not on_android():
            candidate = Engine()
            try:
                routes = candidate.call("openapi.json", timeout=2)["paths"]
                if all("/api/"+r in routes for r in ("ps5/saves/owner","ps5/fs/read-preview","ps5/saves/open","transfer/file")):
                    self.engine = candidate
                    return candidate
            except (OSError, ValueError, KeyError, Problem):
                pass
        name,size,fingerprint = host_asset()
        env = {k:v for k,v in os.environ.items() if not k.startswith("PS5UPLOAD_")}
        command = []
        if on_android():
            check(termux_ready(), "Enable live console support in Termux by running this script with --setup-termux, then reopen it.")
            lib = termux_libs()
            command = [str(lib/"ld.so"), "--library-path", str(lib)]
            # Bionic preload libraries cannot be loaded in the glibc child.
            env.pop("LD_PRELOAD", None)
            env.pop("LD_LIBRARY_PATH", None)
        binary = asset_file(name,size,fingerprint,executable=True)
        command.append(str(binary))
        with closing(socket.socket()) as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        env["PS5UPLOAD_ENGINE_PORT"]=str(port)
        try:
            self.process=subprocess.Popen(command,env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            candidate=Engine(port)
            for _ in range(120):
                if self.process.poll() is not None:
                    break
                try:
                    if candidate.call("version",timeout=1).get("version")=="12.6.31":
                        self.engine=candidate
                        return candidate
                except (OSError, ValueError, Problem):
                    pass
                time.sleep(.1)
            raise Problem("The verified connection engine did not start. Linux console mode needs a compatible glibc runtime; Termux users can run --setup-termux.")
        except BaseException:
            self.close()
            raise


PAGE_HTML = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>GTA VI Early Cheats</title>
<style>
:root{color-scheme:dark;font:17px/1.5 Inter,Arial,sans-serif;background:#14161a;color:#f5f3ed}*{box-sizing:border-box}main{width:min(100% - 2rem,55rem);margin:7vh auto}h1{margin:0;font-size:clamp(2.4rem,6vw,4.4rem);line-height:1.03;letter-spacing:-.055em}h2{font-size:1.4rem;letter-spacing:-.02em}h3{margin:.25rem 0;font-size:1rem}section{padding:1rem 0;border-top:1px solid #44494f}label{display:block;font-weight:650;margin:.65rem 0}button,input,select{min-height:2.8rem;border:1px solid #555f66;border-radius:8px;font:inherit}button{font-weight:650;padding:.5rem 1.1rem;cursor:pointer;background:#bae9bb;color:#14241b;border-color:transparent}input,select{background:#23272c;color:#fff;padding:.5rem .8rem}select{width:100%}button:disabled{opacity:.48;cursor:default}:focus-visible{outline:3px solid #f8e8b5;outline-offset:3px}.row{display:flex;gap:.65rem;flex-wrap:wrap;align-items:center}#ip{width:15rem;max-width:100%}#selection{border-left:3px solid #bae9bb;padding:.1rem 1rem;margin:1.1rem 0}small,.muted{color:#bdc6c8}#status{white-space:pre-wrap}#backup{overflow-wrap:anywhere}.quiet{background:#292e33;color:#eee}fieldset{margin:0;border:0;padding:0}footer{margin-top:1rem}[hidden]{display:none!important}
</style>
<main><h1>GTA VI Early Cheats</h1><p>Unlock all 62 controller cheats on a single story save.</p><p class="muted">Python edition · PS5 · PPSA38500 · 01.002.001 · App 1.0.1</p>
<section><p>Choose <strong>Send session helper</strong> after a reboot. It starts a stopped helper through elfldr and opens the profile picker. A running helper can also be used with <strong>Connect</strong>.</p>
<form id="connection"><label for="ip">PS5 IP address</label><div class="row"><input id="ip" placeholder="192.168.1.100" required autocomplete="off" spellcheck="false"><button id="connect">Connect</button><button type="button" class="quiet" id="send">Send session helper</button></div></form>
<details><summary>Session setup</summary><p>Start elfldr and FTP on the PS5. Send checks the Minion installation over FTP (2121), then loads a verified helper through elfldr (9021). For an installed Minion, Send verifies the stored helper’s release and launcher files. If the version is unknown or conflicts with the last startup, use your own helper. A new installation gets a no-tile preference. A full reboot ends the helper session.</p></details></section>
<section id="library" hidden><fieldset id="pickers"><label for="user">PS5 profile</label><select id="user"></select><label for="slot">GTA VI story slot</label><select id="slot"></select></fieldset>
<div id="selection" hidden><h3>Selected save</h3><strong id="summary"></strong><div id="meta" class="muted"></div></div>
<p id="hint" class="muted"></p><div id="confirm" hidden><p>The app will back up this slot before editing. The unlock sets a story-completion flag that can also expose some post-story menus.</p><button id="apply">Back up and unlock this slot</button></div></section>
<section aria-live="polite"><strong id="status">Enter the local address of the PS5 running the PS5Upload helper.</strong><p id="backup"></p></section>
<details><summary>Connection and backups</summary><p>Use the same local network and close GTA before applying. The script caches the verified transport on this device when needed. The first ASAV edit also downloads a verified format helper. The PS5 can stay offline.</p><p>The backup folder contains the original save image, the original inner story file and the profile and slot details. Each run gets a separate backup folder.</p></details>
<footer><button class="quiet" id="quit">Quit app</button></footer></main>
<script>
"use strict";
const el=id=>document.getElementById(id);
let token=location.hash.slice(1)||sessionStorage.getItem("earlyCheatsToken")||"";
if(location.hash){sessionStorage.setItem("earlyCheatsToken",token);history.replaceState(null,"",location.pathname);}
let profiles=[],revision="",running=false;
try{el("ip").value=localStorage.getItem("gtaPS5Address")||"";}catch{}
function option(text,val=""){return new Option(text,val);}
function stamp(s){if(!s)return "";const d=new Date(s);return Number.isNaN(d.valueOf())?s:d.toLocaleString();}
function pick(){const u=profiles.find(p=>p.id===el("user").value);return [u,u&&u.slots.find(s=>s.id===el("slot").value)];}
function refreshSlot(){const [u,s]=pick();el("selection").hidden=el("confirm").hidden=!s;
 if(s){el("summary").textContent=u.name+" → "+s.name;el("meta").textContent=[s.id,stamp(s.mtime)].filter(Boolean).join(" · ");}
 el("hint").textContent=u&&!u.slots.length?"This profile has no GTA VI story saves.":"";}
function refreshUser(){const [u]=pick();const sel=el("slot");sel.replaceChildren(option("Choose a story slot"));
 if(u)for(const s of u.slots)sel.add(option(s.name+" · "+s.id+(s.mtime?" · "+stamp(s.mtime):""),s.id));
 sel.disabled=!u||!u.slots.length;refreshSlot();}
el("user").onchange=refreshUser;el("slot").onchange=refreshSlot;
function busy(v){running=v;for(const id of ["connect","send","ip","pickers","apply","quit"])el(id).disabled=v;}
async function api(path,body){const opts={headers:{Authorization:"Bearer "+token}};
 if(body!==undefined){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.body=JSON.stringify(body);}
 const r=await fetch("/"+path,opts);if(!r.ok){let msg="Could not reach the local Python app.";try{msg=(await r.json()).error||msg;}catch{}throw Error(msg);}return r.json();}
function render(s){el("status").textContent=s.message;busy(s.stage==="busy");
 if(s.stage==="connected"&&revision!==s.revision){profiles=s.profiles;revision=s.revision;const sel=el("user");sel.replaceChildren(option("Choose a PS5 profile"));
 for(const u of profiles)sel.add(option(u.name+" · "+u.slots.length+" story slot"+(u.slots.length===1?"":"s"),u.id));refreshUser();el("library").hidden=false;}
 if(s.stage==="done"){const r=s.result;el("status").textContent=s.message+" "+r.profile+" → "+r.mission+" ("+r.slot+").";el("backup").textContent="Original backup · "+r.backup;el("confirm").hidden=true;}
}
async function run(path,body){if(running)return;busy(true);el("backup").textContent="";
 try{await api(path,body);let state;do{state=await api("state");render(state);if(state.stage==="busy")await new Promise(resolve=>setTimeout(resolve,450));}while(state.stage==="busy");}
 catch(e){busy(false);el("status").textContent=e.message;}}
el("connection").onsubmit=e=>{e.preventDefault();if(running)return;const addr=el("ip").value.trim();el("library").hidden=true;revision="";
 try{localStorage.setItem("gtaPS5Address",addr);}catch{}run("connect",{address:addr});};
el("send").onclick=()=>{if(running||!el("connection").reportValidity())return;el("library").hidden=true;revision="";run("stage-helper",{address:el("ip").value.trim()});};
el("apply").onclick=()=>{const [u,s]=pick();if(u&&s)run("unlock",{revision,user:u.id,slot:s.id});};
el("quit").onclick=async()=>{if(running)return;try{await api("quit",{});document.querySelector("main").replaceChildren("GTA VI Early Cheats is closed. You can close this tab.");}catch(e){el("status").textContent=e.message;}};
setInterval(()=>{if(!running)api("state").catch(()=>{});},45000);
(async()=>{try{let s;do{s=await api("state");render(s);if(s.stage==="busy")await new Promise(r=>setTimeout(r,450));}while(s.stage==="busy");}catch(e){el("status").textContent=e.message;}})();
</script></html>
"""


class Desktop:
    def __init__(self):
        self.token=secrets.token_urlsafe(32)
        self.lock=threading.RLock()
        self.worker=ThreadPoolExecutor(max_workers=1)
        self.transport=Transport()
        self.console=None
        self.profiles=[]
        self.revision=""
        self.status={"stage":"idle","message":"Enter your console’s IP address."}
        self.last_seen=time.monotonic()

    def state(self,stage,message,**extras):
        with self.lock:self.status={"stage":stage,"message":message,**extras}

    def dispatch(self,action,payload):
        with self.lock:
            check(self.status["stage"]!="busy","An operation is already running.")
            if action in ("connect","stage-helper"):
                self.profiles=[];self.revision="";self.console=None
            elif action=="unlock":
                check(self.console and self.revision and payload.get("revision")==self.revision,
                              "Connect again before selecting a slot.")
                uid,sid=payload.get("user"),payload.get("slot")
                check(any(u["id"]==uid and any(s["id"]==sid for s in u["slots"]) for u in self.profiles),
                              "Select a slot under the displayed profile.")
            else:raise Problem("Unknown action.")
            self.state("busy",{"connect":"Connecting to the PS5…","stage-helper":"Checking for an existing helper…","unlock":"Checking the selected slot…"}[action])
            self.worker.submit(self.work,action,payload)

    def work(self,action,payload):
        try:
            if action in ("connect","stage-helper"):
                notice = ""
                if action == "stage-helper":
                    address = Console(None,payload["address"]).addr
                    try:
                        notice = send_session_helper(address,console_elf)
                    except Exception as exc:
                        raise Problem(f"{exc} If needed, load your usual helper manually and choose Connect.") from exc
                device=Console(None,payload["address"])
                self.state("busy","Preparing the connection engine on this device…")
                device.engine=self.transport.connect()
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
                                raise Problem("The PS5 loader is available but the save helper did not answer. Choose Send session helper to start it.") from exc
                            raise Problem("The save service did not answer after Send. Check the helper notification on the PS5, then use Connect or load your normal helper manually.") from exc
                        if action == "stage-helper":
                            raise Problem(f"The helper did not provide a usable save connection. {reason} If needed, load the helper manually and choose Connect.") from exc
                        raise Problem(f"Could not read saves from {device.addr}. If the helper has stopped, choose Send session helper. {reason}") from exc
                with self.lock:
                    self.console=device;self.profiles=users;self.revision=secrets.token_hex(10)
                    # Return the IDs and human-readable PS5 metadata only.
                    public=[dict(id=u["id"],name=u["name"],slots=[{k:s[k] for k in ("id","name","mtime")} for s in u["slots"]]) for u in users]
                    self.state("connected",(notice+" " if notice else "")+"Connected. Choose a profile and a story slot.",profiles=public,revision=self.revision)
            else:
                self.state("busy","Preparing the verified save-format helper on this device…")
                codec=get_codec()
                original=next(s for u in self.profiles if u["id"]==payload["user"] for s in u["slots"] if s["id"]==payload["slot"])
                result=self.console.apply(payload["user"],payload["slot"],appdata()/"Backups",codec,
                        lambda msg:self.state("busy",msg),expected=(original["name"],original["mtime"]))
                self.state("done","All 62 cheats were already unlocked." if result["already"] else "All 62 cheat unlocks verified.",result=result)
        except Exception as exc:
            self.state("error",str(exc))

def serve(open_browser=True):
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
            if self.path=="/" and self.local():return self.send(200,"text/html; charset=utf-8",PAGE_HTML.encode("utf-8"))
            if self.path=="/state" and self.auth():
                with model.lock:
                    model.last_seen=time.monotonic();data=json.dumps(model.status).encode()
                return self.send(200,"application/json",data)
            self.send(404,"text/plain",b"Not found")
        def do_POST(self):
            if not self.auth():return self.send(403,"text/plain",b"Forbidden")
            try:
                n=int(self.headers.get("Content-Length","0"))
                check(0<n<=2048,"Invalid request.")
                payload=json.loads(self.rfile.read(n));action=self.path.removeprefix("/")
                if action=="quit":
                    with model.lock:check(model.status["stage"]!="busy","Wait for the current operation to finish.")
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                else:model.dispatch(action,payload)
                self.send(200,"application/json",b'{"ok":true}')
            except (ValueError,KeyError,TypeError,Problem) as exc:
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
    if open_browser:
        open_interface(url)
    else:
        print(url,flush=True)
    try:server.serve_forever()
    finally:
        model.worker.shutdown(wait=True)
        server.server_close()
        model.transport.close()


def open_interface(url):
    print(f"Open this private link on the same device:\n{url}", flush=True)
    if on_android():
        import shutil
        launcher = shutil.which("termux-open-url")
        if launcher:
            try:
                subprocess.run([launcher, url], timeout=10, check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.TimeoutExpired):
                pass
    else:
        try:
            webbrowser.open(url)
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser(description="GTA VI Early Cheats — one-file Python edition. Run with no options for the profile and slot picker.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list", metavar="PS5_IP", help="list profiles and story slots, read-only")
    modes.add_argument("--file", type=Path, metavar="SARC_FILE", help="unlock a separate copy of an exported story file")
    modes.add_argument("--setup-termux", action="store_true", help="install the Termux system libraries used for live PS5 access")
    modes.add_argument("--check", action="store_true", help="check the map and report the platform and expected connection engine, without downloading anything")
    parser.add_argument("--output-dir", type=Path, help="existing output directory for --file")
    parser.add_argument("--codec", type=Path, help="verified local ASAV format helper for --file")
    parser.add_argument("--no-browser", "--print-url", action="store_true", help="print the interface link without opening a browser")
    args=parser.parse_args()
    if (args.output_dir or args.codec) and not args.file:
        parser.error("--output-dir and --codec require --file")
    if args.check:
        print(f"{APP} 1.0.1: {len(read_map()[0])} built-in cheats, Python {platform.python_version()}, {sys.platform}/{platform.machine()}.")
        try:
            name,size,_=host_asset()
            print(f"Console engine: {name} ({size / 1024**2:.0f} MiB on first use).")
            if on_android(): print("Termux console libraries:", "ready" if termux_ready() else "run --setup-termux")
        except Problem as e:
            print(e)
        return
    if args.setup_termux:
        setup_termux()
        return
    if args.file:
        with args.file.open("rb") as f:
            fmt=f.read(4)
        codec=args.codec or (get_codec() if fmt==b"ASAV" else None)
        output,stats=write_copy(args.file,args.output_dir,codec)
        print("Verified all 62 cheats. Patched copy:",output)
        return
    if on_android() and not termux_ready() and sys.stdin.isatty():
        if input("Live PS5 access needs Termux's glibc libraries. Set them up now? [y/N] ").strip().lower() in ("y","yes"):
            setup_termux()
    if args.list:
        device=Console(None,args.list)
        transport=Transport()
        try:
            device.engine=transport.connect()
            for user in device.catalog():
                print(user["name"]+" · "+user["id"])
                if not user["slots"]: print("  (no GTA VI story slots)")
                for slot in user["slots"]: print("  "+slot["id"]+" · "+slot["name"]+" · "+slot["mtime"])
        finally:
            transport.close()
        return
    serve(open_browser=not args.no_browser)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nClosed.",file=sys.stderr)
    except (ValueError, OSError, Problem, subprocess.SubprocessError) as exc:
        print(f"{APP}: {exc}", file=sys.stderr)
        raise SystemExit(1)
