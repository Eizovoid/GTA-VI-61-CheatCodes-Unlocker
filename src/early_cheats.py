"""GTA VI story-mode cheat unlocks. Local files only."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import sys
import tempfile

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


def read_map():
    data = (HERE / "cheats.csv").read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(data).hexdigest() == MAP_SHA, "The included cheats.csv is missing or changed.")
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
    require(path.is_file(), "ASAV input requires the optional gta6_save_tool.py. See README.md, or select your decoded JSAV file.")
    source = path.read_bytes()
    require(hashlib.sha256(source).hexdigest() == CODEC_SHA, "This is not the verified version of the optional ASAV codec. See README.md.")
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
        try:
            os.link(tmp, target)
        except FileExistsError:
            require(hashlib.sha256(target.read_bytes()).hexdigest() == CODEC_SHA, "Another installation differs from this version.")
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


def gui():
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox
    except ImportError:
        raise SaveError("The graphical launcher needs tkinter. Install Python from python.org or use the command-line form in README.md.")
    root = tk.Tk()
    root.withdraw()
    try:
        filename = filedialog.askopenfilename(title="Choose your exported GTA VI story save")
        if not filename:
            return 0
        with open(filename, "rb") as f:
            kind = f.read(4)
        codec = default_codec()
        if kind == b"ASAV" and not codec.is_file():
            choice = messagebox.askyesnocancel(APP,
                "This save uses the ASAV format. Download the verified file-format helper from alfizari’s GitHub project? "
                "Your save stays on your computer.\n\nChoose Yes to download it once, or No to select your own copy of gta6_save_tool.py.")
            if choice is None:
                return 0
            if choice:
                try:
                    codec = install_codec()
                except (OSError, SaveError) as exc:
                    messagebox.showerror(APP, str(exc))
                    return 1
            else:
                codec = filedialog.askopenfilename(title="Select the optional ASAV codec", filetypes=[("Python source", "*.py")])
                if not codec:
                    return 0
        if not messagebox.askokcancel(APP, "Make a new copy with all 62 story cheats unlocked? This also sets the story-complete unlock marker and can expose other post-story menus."):
            return 0
        d = filedialog.askdirectory(title="Choose where to save the new copy", initialdir=str(Path(filename).parent))
        if not d:
            return 0
        try:
            path, _ = write_copy(filename, d, codec)
            messagebox.showinfo(APP, "Verified all 62 entries. Your patched copy is here:\n\n"+str(path))
        except Exception as exc:
            messagebox.showerror(APP, str(exc))
            return 1
    finally:
        root.destroy()
    return 0


def main():
    parser = argparse.ArgumentParser(description="Unlock the 62 built-in GTA VI story cheats in a separate copy of your exported save.")
    parser.add_argument("save", nargs="?", help="exported ASAV, decoded JSAV or story JSON")
    parser.add_argument("--output-dir", help="existing parent directory for the new copy")
    parser.add_argument("--codec", help="path to the verified optional gta6_save_tool.py (ASAV only)")
    parser.add_argument("--setup-asav", action="store_true", help="download and verify optional ASAV support, then exit")
    args = parser.parse_args()
    if args.setup_asav and (args.save or args.output_dir or args.codec):
        parser.error("use --setup-asav by itself")
    if not args.save and (args.output_dir or args.codec):
        parser.error("supply the save file when using command-line options")
    try:
        if args.setup_asav:
            print("Verified ASAV support:", install_codec())
            return 0
        if not args.save:
            return gui()
        path, (states, challenges) = write_copy(args.save, args.output_dir, args.codec)
        print(f"Verified 62 cheats. Updated {states} unlock-state values (including the story marker) and {challenges} cheat challenges.")
        print(path)
        return 0
    except Exception as exc:
        print(f"{APP}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
