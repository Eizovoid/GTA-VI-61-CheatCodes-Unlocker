"""Regression tests for the session sender's installation-state decisions."""
import hashlib
from pathlib import PurePosixPath
import tempfile
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

import helper_setup as helper


class Files:
    def __init__(self):
        self.files = {}
        self.dirs = {"/data", "/user/app", "/user/appmeta", "/system_data/priv/appmeta", "/system_data/priv/mms"}

    def nlst(self, path):
        return [PurePosixPath(k).name for k in self.files.keys() | self.dirs if str(PurePosixPath(k).parent) == path]

    def voidcmd(self, command):
        assert command == "TYPE I"

    def size(self, path):
        return len(self.files[path])

    def retrbinary(self, command, receive, blocksize, rest=None):
        receive(self.files[command.removeprefix("RETR ")][rest or 0:])

    def storbinary(self, command, stream, blocksize=8192):
        self.files[command.removeprefix("STOR ")] = stream.read()

    def mkd(self, path):
        if path in self.dirs:
            raise FileExistsError(path)
        self.dirs.add(path)

    def rmd(self, path):
        assert not self.nlst(path)
        self.dirs.remove(path)

    def delete(self, path):
        del self.files[path]

    def rename(self, src, dst):
        if src in self.files:
            self.files[dst] = self.files.pop(src)
        else:
            assert dst not in self.dirs
            self.dirs.remove(src)
            self.dirs.add(dst)
            for k in list(self.files):
                if k.startswith(src + "/"):
                    self.files[dst + k[len(src):]] = self.files.pop(k)


class RebootSetup(unittest.TestCase):
    def setUp(self):
        self.ftp = Files()
        self.v = helper.DEFAULT_VERSION
        self.elf = b"fixture release"
        digest = lambda b: hashlib.sha256(b).hexdigest()
        for override in [
            patch.object(helper, "STOCK_HELPERS", {self.v: (len(self.elf), digest(self.elf), digest(b"icon"))}),
            patch.object(helper, "TILE_PARAM_SHA", digest(b"param")),
            patch.object(helper, "TILE_EBOOT_SHA", digest(b"launcher")),
        ]:
            override.start()
            self.addCleanup(override.stop)

    def prepare(self):
        return helper.prepare(self.ftp, lambda v: self.elf)

    def create_registered_tile(self):
        self.ftp.dirs.update({"/data/ps5upload", "/user/app/"+helper.TILE, "/user/appmeta/"+helper.TILE})
        self.ftp.files.update({
            "/data/ps5upload.elf": self.elf,
            "/data/ps5upload/startup.log": b"1795920000.010 pid=123 v12.6.31 WEBUI_STARTED\n",
            "/data/ps5upload/webui.json": b'{"lan":true,"enabled":true,"tile":true}',
            "/user/app/"+helper.TILE+"/ps5upload.lnk": helper.TILE_SOURCE.encode(),
            helper.TILE_SOURCE+"/sce_sys/icon0.png": b"icon",
            helper.TILE_SOURCE+"/sce_sys/param.json": b"param",
            helper.TILE_SOURCE+"/eboot.bin": b"launcher",
        })
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"app.db"
            db = sqlite3.connect(p)
            db.execute("CREATE TABLE tbl_contentinfo (titleId text, metaDataPath text)")
            db.execute("INSERT INTO tbl_contentinfo VALUES (?,?)", (helper.TILE, "/user/appmeta/"+helper.TILE))
            db.commit();db.close()
            self.ftp.files["/system_data/priv/mms/app.db"] = p.read_bytes()

    def test_installed_and_stopped_is_sendable(self):
        self.create_registered_tile()
        before = self.ftp.files.copy()
        self.assertEqual(self.prepare(), self.elf)
        self.assertEqual(self.ftp.files, before)

    def test_stock_defaults_for_existing_tile(self):
        self.create_registered_tile()
        del self.ftp.files["/data/ps5upload/webui.json"]
        before = self.ftp.files.copy()
        self.assertEqual(self.prepare(), self.elf)
        self.assertEqual(self.ftp.files, before)

    def test_new_and_leftover_folder(self):
        for existing_folder in (False,True):
            with self.subTest(existing_folder=existing_folder):
                self.ftp=Files()
                if existing_folder:
                    self.ftp.dirs.add("/data/ps5upload")
                    self.ftp.files["/data/ps5upload/log.txt"]=b"keep"
                before=self.ftp.files.copy()
                self.assertEqual(self.prepare(), self.elf)
                self.assertEqual(self.prepare(), self.elf)
                self.assertEqual(self.ftp.files, dict(before, **{"/data/ps5upload/webui.json":helper.SETTINGS}))

    def test_conflict_does_not_replace_or_remove_existing_tile(self):
        self.create_registered_tile()
        self.ftp.files["/data/ps5upload/webui.json"] = helper.SETTINGS
        before = self.ftp.files.copy()
        with self.assertRaisesRegex(ValueError,"remove"):
            self.prepare()
        self.assertEqual(self.ftp.files,before)

    def test_unknown_artwork_is_preserved(self):
        self.create_registered_tile()
        self.ftp.files[helper.TILE_SOURCE+"/sce_sys/icon0.png"] = b"custom"
        before = self.ftp.files.copy()
        with self.assertRaisesRegex(ValueError,"artwork"):
            self.prepare()
        self.assertEqual(self.ftp.files,before)

    def test_verified_newer_release_uses_its_own_bytes(self):
        self.create_registered_tile()
        new_elf=b"official newer binary"
        newer="13.0.3"
        self.ftp.files["/data/ps5upload.elf"]=new_elf
        self.ftp.files["/data/ps5upload/startup.log"]=b"1795924012.001 pid=153 v13.0.3 WEBUI_STARTED\n"
        self.ftp.files[helper.TILE_SOURCE+"/sce_sys/icon0.png"]=b"new icon"
        spec=(len(new_elf),hashlib.sha256(new_elf).hexdigest(),hashlib.sha256(b"new icon").hexdigest())
        seen=[]
        def binary(version):
            seen.append(version)
            return new_elf
        with patch.dict(helper.STOCK_HELPERS,{newer:spec}):
            self.assertEqual(helper.prepare(self.ftp,binary),new_elf)
        self.assertEqual(seen,[newer])

    def test_future_stored_binary_is_not_downgraded_even_with_old_filename_and_same_icon(self):
        self.create_registered_tile()
        self.ftp.files["/data/ps5upload.elf"] = b"future release"
        before=self.ftp.files.copy()
        with self.assertRaisesRegex(ValueError,"unrecognized"):
            helper.prepare(self.ftp,lambda _: self.fail("substituted bundled helper"))
        self.assertEqual(before,self.ftp.files)

    def test_future_last_started_version_is_not_downgraded(self):
        self.create_registered_tile()
        self.ftp.files["/data/ps5upload/startup.log"] += b"1795924000.100 pid=424 v19.7.0 WEBUI_STARTED\n"
        before=self.ftp.files.copy()
        with self.assertRaisesRegex(ValueError,"19.7.0"):
            helper.prepare(self.ftp,lambda _: self.fail("substituted bundled helper"))
        self.assertEqual(before,self.ftp.files)

    def test_installed_tile_without_authoritative_stored_copy_cannot_select_by_artwork(self):
        self.create_registered_tile()
        del self.ftp.files["/data/ps5upload.elf"]
        with self.assertRaisesRegex(ValueError,"binary could not be verified"):
            helper.prepare(self.ftp,lambda _: self.fail("selected release by icon"))

    def test_wrong_elf_cannot_seed_new_preferences(self):
        with self.assertRaisesRegex(ValueError,"official release"):
            helper.prepare(self.ftp,lambda _: b"other")
        self.assertFalse(self.ftp.files)

    def test_already_running_reuses_without_ftp_or_load(self):
        with patch.object(helper,"helper_listening",return_value=True),patch.object(helper,"FTP",side_effect=AssertionError):
            self.assertIn("Reused",helper.send("192.0.2.1",lambda _: self.fail("unexpected load")))

class PackagedHelper(unittest.TestCase):
    def test_rebranded_file_is_used_offline_in_both_desktop_layouts(self):
        data = b"verified test helper"
        release = (len(data), hashlib.sha256(data).hexdigest(), "")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(helper.STOCK_HELPERS, {helper.DEFAULT_VERSION: release}):
            root = Path(tmp)
            folder = root / "PS5 Helper"
            folder.mkdir()
            (folder / "GTA-VI-Early-Cheats-Session-Helper-12.6.31.elf").write_bytes(data)
            for executable, assets in (
                (root / "runtime/pythonw.exe", root / "runtime"),
                (root / "Game.app/Contents/MacOS/Game", root / "Game.app/Contents/Resources"),
            ):
                with self.subTest(executable=executable), patch("urllib.request.urlopen", side_effect=AssertionError):
                    self.assertEqual(helper.local_helper(executable, assets), data)


if __name__=="__main__":
    unittest.main()
