#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gemini-web-agent 离线回归冒烟测试（纯标准库 unittest，不连接真实浏览器）。"""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

# 允许在未激活 .venv（系统 Python 未安装 playwright）的环境中导入纯逻辑函数
if "playwright" not in sys.modules:
    pw_mod = MagicMock()
    sys.modules["playwright"] = pw_mod
    sys.modules["playwright.sync_api"] = pw_mod.sync_api

import gemini_web as gw  # noqa: E402
import inspect_antigravity as ia  # noqa: E402
import platform_utils as pu  # noqa: E402
import setup_skill as ss  # noqa: E402


class TestGeminiWebCore(unittest.TestCase):
    def test_resolve_ask_entry_defaults_and_auto_chat(self) -> None:
        self.assertEqual(gw._resolve_ask_entry(""), "task")
        self.assertEqual(gw._resolve_ask_entry("", tool="Canvas"), "chat")
        self.assertEqual(gw._resolve_ask_entry("", thinking="高"), "chat")
        self.assertEqual(gw._resolve_ask_entry("chat"), "chat")
        self.assertEqual(gw._resolve_ask_entry("task", tool="Canvas"), "task")

    def test_model_resolution_and_short_name(self) -> None:
        self.assertEqual(gw._resolve_aistudio_model_id("neon"), "gemini-4-neon")
        self.assertEqual(gw._resolve_aistudio_model_id("4n"), "gemini-4-neon")
        self.assertEqual(gw._resolve_aistudio_model_id("helium"), "gemini-helium")
        self.assertEqual(gw._resolve_aistudio_model_id("4he"), "gemini-helium")
        self.assertEqual(gw._resolve_aistudio_model_id("hydrogen"), "gemini-4-hydrogen")
        self.assertEqual(gw._resolve_aistudio_model_id("argon"), "gemini-4-neon")
        self.assertEqual(gw._resolve_aistudio_model_id("decision"), "gemini-decision-2")
        self.assertEqual(gw._resolve_aistudio_model_id("nano"), "gemini-nano-banana-3")
        self.assertEqual(gw._resolve_aistudio_model_id("nano2.1"), "gemini-nano-banana-2.1")
        self.assertEqual(gw._resolve_aistudio_model_id("omni1.1"), "gemini-omni-1.2-flash")
        self.assertEqual(gw._resolve_aistudio_model_id("lyria"), "lyria-4")
        self.assertEqual(gw._resolve_aistudio_model_id("lyria3.5"), "lyria-3.5")
        self.assertEqual(gw._resolve_aistudio_model_id("tts"), "gemini-3.8-flash-tts")
        self.assertEqual(gw._resolve_aistudio_model_id("transcribe"), "gemini-transcribe-1")
        self.assertEqual(gw.MODEL_OPTIONS["neon"][0], "bard-mode-option-e6fa609c3fa255c0")
        self.assertEqual(gw.MODEL_OPTIONS["neon"][1], "Neon")
        self.assertEqual(gw.MODEL_OPTIONS["helium"][0], "bard-mode-option-56fdd199312815e2")
        self.assertEqual(gw.MODEL_OPTIONS["helium"][1], "Helium")
        self.assertEqual(gw.MODEL_OPTIONS["hydrogen"][1], "Helium")
        import inspect
        self.assertEqual(inspect.signature(gw.execute_build).parameters["model"].default, "neon")
        self.assertEqual(
            gw._short_model_name("Gemini Helium gemini-helium Best-in-class speed model"),
            "gemini-helium",
        )
        self.assertTrue(gw._is_media_playground_model("gemini-nano-banana-3"))
        self.assertTrue(gw._is_media_playground_model("lyria-4"))
        self.assertFalse(gw._is_media_playground_model("gemini-helium"))

    def test_cross_platform_devtools_candidates(self) -> None:
        paths = gw._iter_devtools_active_port_files()
        self.assertTrue(len(paths) >= 2)
        self.assertTrue(all(p.name == "DevToolsActivePort" for p in paths))

    def test_write_text_output_and_harvest_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dl_dir = root / "downloads"
            out_dir = root / "project"
            dl_dir.mkdir()

            # 测试 --out-file 直写文件并清空内存字段以省输出 Token
            txt_target = out_dir / "reply.md"
            res = {"status": "ok", "model": "gemini-4-hydrogen", "text": "hello world"}
            written = gw._write_text_output(res, str(txt_target))
            self.assertEqual(written["text"], "")
            self.assertEqual(written["text_chars"], 11)
            self.assertEqual(txt_target.read_text(encoding="utf-8"), "hello world")

            # 测试 harvest 跳过未完成下载，且解包 JSON 到安全相对路径
            (dl_dir / "pending.crdownload").write_text("partial", encoding="utf-8")
            bundle_path = dl_dir / "bundle-vn.json"
            bundle_path.write_text(
                json.dumps({"index.html": "<h1>OK</h1>", "data/story.json": {"title": "Test"}}),
                encoding="utf-8",
            )
            h_res = gw.execute_harvest(
                pattern="bundle*.json",
                dest=str(out_dir),
                src_dir=str(dl_dir),
                since_min=10,
                unpack_json=True,
                copy_only=False,
            )
            self.assertEqual(h_res["status"], "ok")
            self.assertEqual((out_dir / "index.html").read_text(encoding="utf-8"), "<h1>OK</h1>")
            self.assertIn('"title": "Test"', (out_dir / "data" / "story.json").read_text(encoding="utf-8"))
            self.assertFalse(bundle_path.exists())

            # 路径穿越防护校验
            bad_bundle = dl_dir / "bad.json"
            bad_bundle.write_text(json.dumps({"../../escape.txt": "nope"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                gw.execute_harvest(
                    pattern="bad.json",
                    dest=str(out_dir),
                    src_dir=str(dl_dir),
                    since_min=10,
                    unpack_json=True,
                )

    def test_harvest_time_filter_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dl_dir = root / "downloads"
            out_dir = root / "assets"
            dl_dir.mkdir()
            fresh = dl_dir / "bg.png"
            fresh.write_bytes(b"png")
            old = dl_dir / "old.png"
            old.write_bytes(b"old")
            old_ts = time.time() - 7200
            Path(old).touch()
            import os
            os.utime(old, (old_ts, old_ts))

            h_res = gw.execute_harvest(
                pattern="*.png",
                dest=str(out_dir),
                src_dir=str(dl_dir),
                since_min=5,
                copy_only=True,
            )
            self.assertEqual(h_res["matched_count"], 1)
            self.assertTrue((out_dir / "bg.png").exists())
            self.assertFalse((out_dir / "old.png").exists())
            self.assertTrue(fresh.exists())

    def test_roster_and_playbook_management(self) -> None:
        """验证 .web-team.json 一页一员工花名册增删改查，以及内置 5 套编队卡查阅与 AI 自主新增编队卡。"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            roster_file = root / ".web-team.json"

            # 1. roster set (新增 + 增量更新) / list / remove / clear
            r1 = gw.execute_roster(
                action="set",
                roster_file=str(roster_file),
                project="SaaS控制台",
                role="director",
                title="项目总监",
                site="aistudio",
                model="gemini-4-neon",
                thinking_level="high",
            )
            self.assertEqual(r1["status"], "ok")
            self.assertEqual(r1["count"], 1)

            # 增量补齐 tab_id 与 url，原字段应保留
            r2 = gw.execute_roster(
                action="set",
                roster_file=str(roster_file),
                role="director",
                tab_id="101",
                url="https://aistudio.google.com/prompts/demo",
                status="running",
            )
            self.assertEqual(r2["roster"]["director"]["model"], "gemini-4-neon")
            self.assertEqual(r2["roster"]["director"]["tab_id"], 101)
            self.assertEqual(r2["roster"]["director"]["status"], "running")

            listed = gw.execute_roster(action="list", roster_file=str(roster_file))
            self.assertEqual(listed["project"], "SaaS控制台")
            self.assertEqual(listed["count"], 1)

            rem = gw.execute_roster(action="remove", roster_file=str(roster_file), role="director")
            self.assertEqual(rem["status"], "ok")
            self.assertEqual(rem["count"], 0)

            gw.execute_roster(action="set", roster_file=str(roster_file), role="qa", site="gemini_task")
            clr = gw.execute_roster(action="clear", roster_file=str(roster_file))
            self.assertEqual(clr["count"], 0)

            # 2. 校验仓库内置 director_prompt.md 与 5 套主流编队卡均就绪且可读
            self.assertTrue((REPO_ROOT / "references" / "director_prompt.md").is_file())
            builtin_list = gw.execute_playbook(action="list")
            builtin_names = {item["name"] for item in builtin_list["playbooks"]}
            for expected in (
                "web_fullstack_app",
                "data_office_automation",
                "content_video_media",
                "academic_deep_research",
                "interactive_game_studio",
            ):
                self.assertIn(expected, builtin_names)
            shown = gw.execute_playbook(action="show", name="web_fullstack_app")
            self.assertIn("frontend_builder", shown["text"])

            # 3. 验证隔离目录中 AI 自主新增编队卡与路径穿越拦截
            tmp_pb_dir = root / "playbooks"
            added = gw.execute_playbook(
                action="add",
                name="legal_contract_review",
                title="法务合同审查编队",
                scenarios="商业合同条款风险审查与比对",
                content="| `reviewer` | 条款审查员 | `aistudio` | `gemini-4-neon` | `high` | 识别风险点 |",
                playbooks_dir=tmp_pb_dir,
            )
            self.assertEqual(added["status"], "ok")
            custom_shown = gw.execute_playbook(action="show", name="legal_contract_review", playbooks_dir=tmp_pb_dir)
            self.assertIn("法务合同审查编队", custom_shown["text"])

            with self.assertRaises(ValueError):
                gw.execute_playbook(action="show", name="../evil", playbooks_dir=tmp_pb_dir)
            with self.assertRaises(ValueError):
                gw.execute_playbook(action="add", name="bad/slug", title="bad", playbooks_dir=tmp_pb_dir)

    def test_roster_tab_conflict_and_delivery_audit(self) -> None:
        """验证 roster set 跨角色共享 tab_id 硬拦截，以及 roster audit 抓出空资产/源码缺图造假并放行真实交付。"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            proj_dir = root / "game_proj"
            (proj_dir / "js").mkdir(parents=True)
            (proj_dir / "assets").mkdir(parents=True)
            roster_file = proj_dir / ".web-team.json"

            gw.execute_roster(
                action="set",
                roster_file=str(roster_file),
                project="围城测试",
                role="director",
                site="aistudio",
                model="gemini-4-neon",
                tab_id="101",
            )
            # 不同角色绑定相同 tab_id 必须抛出 ROLE_TAB_CONFLICT
            with self.assertRaises(ValueError) as ctx:
                gw.execute_roster(
                    action="set",
                    roster_file=str(roster_file),
                    role="lead_arch",
                    site="aistudio",
                    model="gemini-4-neon",
                    tab_id="101",
                )
            self.assertIn("ROLE_TAB_CONFLICT", str(ctx.exception))

            gw.execute_roster(action="set", roster_file=str(roster_file), role="coder", site="gemini_task", model="neon", tab_id="102")
            gw.execute_roster(action="set", roster_file=str(roster_file), role="artist", site="flow", model="Nano Banana 2.1", tab_id="103")
            gw.execute_roster(action="set", roster_file=str(roster_file), role="audio", site="aistudio", model="lyria-3.5", tab_id="104")

            # 源码引用了 assets/bg.png 与 assets/bgm.mp3，但目录为空 -> 审计必须不通过
            (proj_dir / "js" / "assets.js").write_text(
                "const P = { bg: 'assets/bg.png', bgm: 'assets/bgm.mp3' };\n",
                encoding="utf-8",
            )
            bad_audit = gw.execute_roster(
                action="audit",
                roster_file=str(roster_file),
                project_dir=str(proj_dir),
                min_roles=2,
            )
            self.assertFalse(bad_audit["passed"])
            err_joined = "\n".join(bad_audit["errors"])
            self.assertIn("MISSING_FLOW_IMAGES", err_joined)
            self.assertIn("MISSING_AUDIO_FILES", err_joined)
            self.assertIn("MISSING_REFERENCED_ASSETS", err_joined)

            # 落盘真实体积 > 512B 的图片与音频 -> 审计必须通过
            (proj_dir / "assets" / "bg.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 600)
            (proj_dir / "assets" / "bgm.mp3").write_bytes(b"ID3" + b"1" * 600)
            good_audit = gw.execute_roster(
                action="audit",
                roster_file=str(roster_file),
                project_dir=str(proj_dir),
                min_roles=2,
            )
            self.assertTrue(good_audit["passed"])
            self.assertEqual(good_audit["status"], "ok")
            self.assertEqual(good_audit["errors"], [])
            self.assertEqual(good_audit["real_images"], 1)
            self.assertEqual(good_audit["real_audios"], 1)


class TestSetupAndInspect(unittest.TestCase):
    def test_sync_removes_stale_files_in_subdirs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "skill-dest"
            stale = target / "scripts" / "slice_sprites.py"
            stale.parent.mkdir(parents=True)
            stale.write_text("# stale", encoding="utf-8")
            synced = ss.sync_skill_files(REPO_ROOT, target)
            self.assertTrue(synced)
            self.assertFalse(stale.exists())
            self.assertTrue((target / "references" / "models.md").is_file())
            self.assertTrue((target / "SKILL.md").is_file())

    def test_version_meta_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            ss._write_version_meta(target, REPO_ROOT, commit="abc1234", last_checked_at="2026-11-18T00:00:00+00:00")
            meta = ss._read_version_meta(target)
            self.assertEqual(meta["installed_commit"], "abc1234")
            self.assertTrue(meta["last_checked_at"].startswith("2026-11-18"))

    def test_inspect_render_brief_and_markdown_safe_on_empty(self) -> None:
        empty_report = {"account": {}, "quota_pools": [], "token_analytics": {"today": {}, "all_time": {}, "recent_sessions": []}}
        brief = ia.render_brief_report(empty_report)
        md = ia.render_markdown_report(empty_report)
        self.assertIn("acct=local", brief)
        self.assertIn("today(", brief)
        self.assertTrue(len(md) > 50)

    def test_wait_gemini_ready_default_timeout_and_detect_chrome(self) -> None:
        import inspect
        sig = inspect.signature(gw.wait_gemini_ready)
        self.assertGreaterEqual(sig.parameters["timeout_ms"].default, 45000)
        cdp = ss.detect_chrome_cdp()
        self.assertIn("cdp_mode", cdp)
        self.assertIn("available_chromium_browsers", cdp)


class TestLinuxDistroAndProcDecoupling(unittest.TestCase):
    def test_chromium_family_linux_xdg_snap_flatpak(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            xdg = home / ".custom_cfg"
            paths = pu.iter_devtools_active_port_files(
                sys_name="Linux",
                home=home,
                env={"XDG_CONFIG_HOME": str(xdg)},
            )
            path_strs = [str(p).replace("\\", "/") for p in paths]
            self.assertTrue(any(p.endswith(".custom_cfg/google-chrome/DevToolsActivePort") for p in path_strs))
            self.assertTrue(any(p.endswith(".custom_cfg/microsoft-edge/DevToolsActivePort") for p in path_strs))
            self.assertTrue(any(p.endswith(".custom_cfg/BraveSoftware/Brave-Browser/DevToolsActivePort") for p in path_strs))
            self.assertTrue(any("snap/chromium/common/chromium/DevToolsActivePort" in p for p in path_strs))
            self.assertTrue(any(".var/app/com.google.Chrome/config/google-chrome/DevToolsActivePort" in p for p in path_strs))

    def test_linux_distro_package_hints(self) -> None:
        self.assertIn("apt install", pu.linux_venv_install_hint('ID=ubuntu\nID_LIKE=debian\n'))
        self.assertIn("dnf install", pu.linux_venv_install_hint('ID=fedora\n'))
        self.assertIn("pacman -S", pu.linux_venv_install_hint('ID=manjaro\nID_LIKE=arch\n'))
        self.assertIn("zypper install", pu.linux_venv_install_hint('ID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"\n'))
        self.assertIn("apk add", pu.linux_venv_install_hint('ID=alpine\n'))

    def test_parse_proc_net_tcp_and_mock_proc_tree(self) -> None:
        tcp_lines = [
            "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode",
            "   0: 0100007F:9731 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000        0 54321 1 00000000 100 0 0 10 0",
            "   1: 0100007F:0050 00000000:0000 01 00000000:00000000 00:00000000 00000000  1000        0 99999 1 00000000 100 0 0 10 0",
        ]
        mapping = pu.parse_proc_net_tcp_lines(tcp_lines)
        self.assertEqual(mapping.get("54321"), 0x9731)  # 0x9731 == 38705
        self.assertNotIn("99999", mapping)  # 状态 01 (ESTABLISHED) 不计入 LISTEN

        with tempfile.TemporaryDirectory() as td:
            proc_root = Path(td)
            (proc_root / "net").mkdir()
            (proc_root / "net" / "tcp").write_text("\n".join(tcp_lines), encoding="utf-8")
            pdir = proc_root / "4242"
            pdir.mkdir()
            (pdir / "cmdline").write_bytes(b"/opt/agy/language_server\x00--standalone\x00--csrf_token=tok123\x00")
            fd_dir = pdir / "fd"
            fd_dir.mkdir()
            fd_sock = fd_dir / "7"
            fd_sock.write_text("", encoding="utf-8")
            fd_other = fd_dir / "8"
            fd_other.write_text("", encoding="utf-8")

            from unittest.mock import patch

            def _fake_readlink(path_obj):
                p_str = str(path_obj).replace("\\", "/")
                if p_str.endswith("/4242/exe"):
                    return "/opt/agy/language_server"
                if p_str.endswith("/4242/fd/7"):
                    return "socket:[54321]"
                if p_str.endswith("/4242/fd/8"):
                    return "pipe:[11111]"
                raise OSError("not a symlink")

            with patch("platform_utils.os.readlink", side_effect=_fake_readlink):
                cands = pu.find_linux_servers_via_proc(proc_root=proc_root)
            self.assertEqual(len(cands), 1)
            self.assertEqual(cands[0]["pid"], 4242)
            self.assertEqual(cands[0]["exe"], "/opt/agy/language_server")
            self.assertEqual(cands[0]["ports"], [0x9731])
            self.assertEqual(cands[0]["score"], 100)

    def test_inspect_incremental_db_cache_equivalence(self) -> None:
        """验证 inspect_antigravity v2 预聚合缓存与 SQLite 只追加增量解析与全量结果完全一致。"""
        import sqlite3

        def _enc_varint(val: int) -> bytes:
            out = bytearray()
            while True:
                b = val & 0x7F
                val >>= 7
                if val:
                    out.append(b | 0x80)
                else:
                    out.append(b)
                    break
            return bytes(out)

        def _enc_field_varint(fnum: int, val: int) -> bytes:
            return _enc_varint((fnum << 3) | 0) + _enc_varint(val)

        def _enc_field_bytes(fnum: int, payload: bytes) -> bytes:
            return _enc_varint((fnum << 3) | 2) + _enc_varint(len(payload)) + payload

        def _make_gen_blob(inp: int, out_t: int, cached: int, thinking: int, model_name: str) -> bytes:
            usage = (
                _enc_field_varint(2, inp)
                + _enc_field_varint(3, out_t)
                + _enc_field_varint(5, cached)
                + _enc_field_varint(10, thinking)
            )
            sub1 = _enc_field_bytes(4, usage)
            top = _enc_field_bytes(1, sub1)
            telemetry = b"\x00model_enum\x00" + model_name.encode("ascii") + b"\x00"
            return top + telemetry

        def _make_step_meta(ts: int) -> bytes:
            return _enc_field_bytes(1, _enc_field_varint(1, ts))

        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "sess_test.db"
            con = sqlite3.connect(str(db_path))
            con.execute("CREATE TABLE steps (idx INTEGER PRIMARY KEY, step_type INTEGER, step_payload BLOB, metadata BLOB)")
            con.execute("CREATE TABLE gen_metadata (idx INTEGER PRIMARY KEY, data BLOB)")
            con.execute(
                "INSERT INTO steps VALUES (?, ?, ?, ?)",
                (1, 14, b"<USER_REQUEST>\nHello\n</USER_REQUEST>", _make_step_meta(1763510400)),
            )
            con.execute(
                "INSERT INTO gen_metadata VALUES (?, ?)",
                (1, _make_gen_blob(1000, 200, 500, 50, "gemini-4-neon")),
            )
            con.commit()

            st1 = db_path.stat()
            parsed1, changed1 = ia._parse_single_db(str(db_path), None, st1.st_mtime, st1.st_size)
            self.assertTrue(changed1)
            self.assertIsNotNone(parsed1)
            self.assertEqual(parsed1["sess_turns"], 1)
            self.assertEqual(parsed1["last_routed_model"], "gemini-4-neon")

            cached_entry = {
                "v": ia.DB_CACHE_SCHEMA_VERSION,
                "mtime": st1.st_mtime,
                "size": st1.st_size,
                "data": parsed1,
            }

            # 追加第 2 轮（不同模型），验证增量更新与无缓存全量解析完全一致
            con.execute(
                "INSERT INTO steps VALUES (?, ?, ?, ?)",
                (2, 14, b"next turn", _make_step_meta(1763510460)),
            )
            con.execute(
                "INSERT INTO gen_metadata VALUES (?, ?)",
                (2, _make_gen_blob(2000, 300, 4000, 80, "gemini-4-hydrogen")),
            )
            con.commit()
            con.close()

            st2 = db_path.stat()
            parsed_inc, changed_inc = ia._parse_single_db(str(db_path), cached_entry, st2.st_mtime, st2.st_size)
            parsed_full, _ = ia._parse_single_db(str(db_path), None, st2.st_mtime, st2.st_size)
            self.assertTrue(changed_inc)
            self.assertEqual(parsed_inc, parsed_full)
            self.assertEqual(parsed_inc["sess_turns"], 2)
            self.assertEqual(parsed_inc["sess_total"], (1000 + 500 + 200) + (2000 + 4000 + 300))
            self.assertEqual(parsed_inc["last_routed_model"], "gemini-4-hydrogen")
            self.assertEqual(len(parsed_inc["route_transitions"]), 2)


class TestHighSpeedChannelBAndWave(unittest.TestCase):
    def test_dedicated_ai_chrome_profile_priority_and_shortcut_generation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            paths = pu.iter_devtools_active_port_files(sys_name="Windows", home=home, env={})
            self.assertGreater(len(paths), 1)
            self.assertTrue(str(paths[0]).replace("\\", "/").endswith(".gemini-web-chrome/DevToolsActivePort"))

            desk = home / "Desk"
            prof = home / "ai-prof"
            # 测试 Linux .desktop 与 macOS .command 生成（纯跨平台文件写入）
            lin = pu.create_ai_chrome_shortcut("/usr/bin/google-chrome", prof, port=9229, desktop_dir=desk, sys_name="Linux")
            self.assertTrue(Path(lin["shortcut_path"]).exists())
            self.assertIn("--remote-debugging-port=9229", Path(lin["shortcut_path"]).read_text(encoding="utf-8"))

            mac = pu.create_ai_chrome_shortcut("/Applications/Google Chrome", prof, port=9229, desktop_dir=desk, sys_name="Darwin")
            self.assertTrue(Path(mac["shortcut_path"]).exists())
            self.assertIn("--user-data-dir=", Path(mac["shortcut_path"]).read_text(encoding="utf-8"))

            # 测试当前系统快捷方式生成（Windows 生成 .lnk 或 .bat）
            cur = pu.create_ai_chrome_shortcut(sys.executable, prof, port=9229, desktop_dir=desk)
            self.assertTrue(cur["created"])
            self.assertTrue(Path(cur["shortcut_path"]).exists())

    def test_drive_id_unpack_json_and_dual_channel_roster_audit(self) -> None:
        self.assertEqual(
            gw._extract_aistudio_drive_id("https://aistudio.google.com/app/prompts/1YGdPFoCQcoCReWe7uxqcwcobHkK-FLTr"),
            "1YGdPFoCQcoCReWe7uxqcwcobHkK-FLTr",
        )
        self.assertEqual(gw._extract_aistudio_drive_id("https://aistudio.google.com/prompts/new_chat"), "")
        self.assertTrue(gw._is_concrete_session_url("https://gemini.google.com/app/42cc12f5dbe57da0"))
        self.assertTrue(gw._is_concrete_session_url("https://flow.google.com/project/3dae7955-82fb-498e-bf35-0ab681529cde"))
        self.assertFalse(gw._is_concrete_session_url("https://gemini.google.com/app"))

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            sample_reply = (
                "以下是源码 JSON：\n```json\n"
                '{"index.html": "<img src=\'assets/hero.png\'>", "js/app.js": "console.log(1);"}\n'
                "```\n完成。"
            )
            written = gw._unpack_json_from_text(sample_reply, proj)
            self.assertEqual(len(written), 2)
            self.assertTrue((proj / "js" / "app.js").is_file())

            # 恶意路径穿越必须拦截
            with self.assertRaises(ValueError):
                gw._unpack_json_from_text('{"../evil.txt": "bad"}', proj)

            # 双通道花名册：通道 B 仅登记唯一会话 URL（无 tab_id）应通过审计，跨角色同 URL 必须拦截
            rf = str(proj / ".web-team.json")
            gw.execute_roster(
                action="set",
                roster_file=rf,
                role="coder",
                site="aistudio",
                model="neon",
                url="https://aistudio.google.com/app/prompts/1AbCdEfGhIjKlMnOpQrStUvWx",
            )
            r_list = gw.execute_roster(action="list", roster_file=rf)
            self.assertEqual(r_list["roster"]["coder"]["drive_file_id"], "1AbCdEfGhIjKlMnOpQrStUvWx")

            with self.assertRaises(ValueError) as ctx:
                gw.execute_roster(
                    action="set",
                    roster_file=rf,
                    role="tester",
                    site="aistudio",
                    model="neon",
                    url="https://aistudio.google.com/app/prompts/1AbCdEfGhIjKlMnOpQrStUvWx",
                )
            self.assertIn("ROLE_URL_CONFLICT", str(ctx.exception))

            gw.execute_roster(
                action="set",
                roster_file=rf,
                role="artist",
                site="flow",
                model="Nano Banana 2.1",
                url="https://flow.google.com/fx/project/proj-abc123",
            )
            (proj / "assets").mkdir(exist_ok=True)
            (proj / "assets" / "hero.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 600)

            audit_ok = gw.execute_roster(action="audit", roster_file=rf, project_dir=str(proj), min_roles=2)
            self.assertTrue(audit_ok["passed"], audit_ok.get("errors"))

    def test_execute_wave_concurrent_mock_pipeline(self) -> None:
        from unittest.mock import patch

        class _FakeLocator:
            def __init__(self, count_val=0, text_val=""):
                self._count = count_val
                self._text = text_val
                self.first = self

            def count(self):
                return self._count

            def inner_text(self):
                return self._text

        class _FakePage:
            def __init__(self, url, turns=1, resp_count=1, eval_res=None):
                self.url = url
                self._turns = turns
                self._resp_count = resp_count
                self._eval_res = eval_res or {}

            def is_closed(self):
                return False

            def locator(self, sel):
                if "ms-chat-turn" in sel:
                    return _FakeLocator(self._turns)
                if "cdk-live-announcer" in sel:
                    return _FakeLocator(1, "Response ready.")
                if "model-response" in sel:
                    return _FakeLocator(self._resp_count)
                return _FakeLocator(0)

            def evaluate(self, _js):
                return self._eval_res

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            pg_page = _FakePage("https://aistudio.google.com/app/prompts/1WaveDriveFileId12345", turns=2)
            task_page = _FakePage(
                "https://gemini.google.com/app/task999",
                resp_count=1,
                eval_res={"running": False, "text": "QA Passed 100%", "url": "https://gemini.google.com/app/task999"},
            )
            flow_page = _FakePage("https://flow.google.com/fx/project/flow777")

            def _fake_pg(browser, **kwargs):
                return {
                    "status": "dispatched",
                    "entry": "aistudio-playground",
                    "model": "gemini-4-neon",
                    "url": pg_page.url,
                    "drive_file_id": "1WaveDriveFileId12345",
                    "_page": pg_page,
                    "_before_turns": 0,
                }

            def _fake_ask(browser, **kwargs):
                return {
                    "status": "dispatched",
                    "entry": "task",
                    "model": "4 Hydrogen",
                    "url": task_page.url,
                    "_page": task_page,
                    "_before_count": 0,
                }

            def _fake_flow(browser, **kwargs):
                return {
                    "status": "dispatched",
                    "entry": "flow",
                    "media": "image",
                    "project_url": flow_page.url,
                    "url": flow_page.url,
                    "_page": flow_page,
                    "_before_urls": set(),
                }

            def _fake_flow_dl(page, urls, download_dir="", resolution="", media="image"):
                p = Path(download_dir)
                p.mkdir(parents=True, exist_ok=True)
                img = p / "raw_flow_1.png"
                img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"1" * 600)
                return [str(img)]

            tasks = [
                {
                    "role": "coder",
                    "site": "aistudio",
                    "model": "neon",
                    "title": "[Demo] coder",
                    "prompt": "build index",
                    "unpack_json_dir": ".",
                },
                {
                    "role": "artist",
                    "site": "flow",
                    "prompt": "draw hero",
                    "download_dir": "assets/images",
                    "save_as": "hero.png",
                },
                {
                    "role": "qa_worker",
                    "site": "gemini_task",
                    "model": "hydrogen",
                    "prompt": "run qa",
                    "out_file": "docs/qa.md",
                },
            ]

            with (
                patch.object(gw, "execute_playground", side_effect=_fake_pg),
                patch.object(gw, "execute_ask", side_effect=_fake_ask),
                patch.object(gw, "execute_flow", side_effect=_fake_flow),
                patch.object(gw, "_aistudio_playground_is_running", return_value=False),
                patch.object(gw, "_aistudio_extract_turn_error", return_value=""),
                patch.object(gw, "_aistudio_has_final_output", return_value=True),
                patch.object(gw, "_aistudio_output_signature", return_value=(120, 0)),
                patch.object(
                    gw,
                    "_aistudio_extract_playground_result",
                    return_value={"text": '```json\n{"index.html": "<img src=\'assets/images/hero.png\'>"}\n```', "saved_files": []},
                ),
                patch.object(gw, "_aistudio_set_prompt_title", return_value="[Demo] coder"),
                patch.object(gw, "_flow_collect_media_urls", return_value=["https://cdn.example/hero.png"]),
                patch.object(gw, "_flow_download_latest", side_effect=_fake_flow_dl),
            ):
                wave_res = gw.execute_wave(
                    browser=object(),
                    tasks=tasks,
                    roster_file=".web-team.json",
                    project="Demo",
                    project_dir=str(proj),
                    timeout_sec=30,
                    poll_interval_sec=0.05,
                    stagger_sec=0.0,
                )

            self.assertEqual(wave_res["status"], "ok")
            self.assertEqual(wave_res["succeeded"], 3)
            self.assertTrue((proj / "index.html").is_file())
            self.assertTrue((proj / "assets" / "images" / "hero.png").is_file())
            self.assertEqual((proj / "docs" / "qa.md").read_text(encoding="utf-8"), "QA Passed 100%")

            # 验证 wave 自动登记的 .web-team.json 直接通过交付审计门禁！
            audit_res = gw.execute_roster(
                action="audit",
                roster_file=str(proj / ".web-team.json"),
                project_dir=str(proj),
                min_roles=3,
            )
            self.assertTrue(audit_res["passed"], audit_res.get("errors"))

            # 验证 AI Studio 返回错误时 wave 立即快败，不空等超时
            with (
                patch.object(gw, "execute_playground", side_effect=_fake_pg),
                patch.object(gw, "_aistudio_playground_is_running", return_value=False),
                patch.object(gw, "_aistudio_extract_turn_error", return_value="权限遭拒"),
            ):
                fail_res = gw.execute_wave(
                    browser=object(),
                    tasks=[{"role": "coder2", "site": "aistudio", "model": "neon", "prompt": "hi"}],
                    roster_file=str(proj / ".web-team2.json"),
                    project_dir=str(proj),
                    timeout_sec=10,
                    poll_interval_sec=0.05,
                    stagger_sec=0.0,
                )
            self.assertEqual(fail_res["status"], "failed")
            self.assertIn("权限遭拒", fail_res["results"][0]["error"])
            self.assertTrue(fail_res.get("suggestions"))
            self.assertIn("Gemini Web", fail_res["suggestions"][0])

    def test_v12_gemini_missing_mode_btn_and_503_fallback(self) -> None:
        """验证新版 Gemini 首页缺失 bard-mode-menu-button 时安全降级，及 AI Studio 503 高需求识别与备选降级。"""
        from unittest.mock import MagicMock, patch
        empty_loc = MagicMock()
        empty_loc.first = empty_loc
        empty_loc.count.return_value = 0

        fake_page = MagicMock()
        fake_page.locator.return_value = empty_loc
        self.assertEqual(gw.select_model(fake_page, "hydrogen"), "default (not shown)")
        gw.select_thinking_level(fake_page, "high")

        # wait_gemini_ready 当 bard-mode-menu-button 不渲染时也不应报错
        box_loc = MagicMock()
        box_loc.first = box_loc
        mode_loc = MagicMock()
        mode_loc.first = mode_loc
        mode_loc.wait_for.side_effect = TimeoutError("not rendered on fresh page")
        p_ready = MagicMock()
        p_ready.locator.side_effect = lambda sel: box_loc if "textbox" in sel else mode_loc
        gw.wait_gemini_ready(p_ready, timeout_ms=5000)

        self.assertTrue(gw._is_high_demand_error("error 14: Failed to generate content: service is unavailable (503)"))
        self.assertTrue(gw._is_high_demand_error("Model isn't available right now. Please wait a minute and try again."))
        self.assertIn("Gemini Web", gw._cross_channel_fallback_hint("aistudio"))
        self.assertIn("AI Studio", gw._cross_channel_fallback_hint("gemini"))
        self.assertIn("AI Studio", gw._cross_channel_fallback_hint("flow"))
        self.assertFalse(gw._is_high_demand_error("SyntaxError: unexpected token"))
        self.assertEqual(gw._resolve_fallback_model_id("gemini-helium", "auto"), "gemini-4-neon")
        self.assertEqual(gw._resolve_fallback_model_id("gemini-4-neon", "auto"), "gemini-helium")
        self.assertEqual(gw._resolve_fallback_model_id("gemini-4-hydrogen", "auto"), "gemini-helium")
        self.assertEqual(gw._resolve_fallback_model_id("gemini-4-neon", "none"), "")

    def test_v12_wave_resume_task_net_and_mcp(self) -> None:
        """验证 wave --resume 断点续传、gemini-spark 开关控制、doctor 与 stdio MCP 接口。"""
        from unittest.mock import MagicMock, patch
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            out_done = proj / "done.md"
            out_done.write_text("ALREADY_OK", encoding="utf-8")
            out_retry = proj / "retry.md"
            roster_file = proj / ".web-team.json"
            gw.execute_roster(
                action="set",
                roster_file=str(roster_file),
                role="done_worker",
                site="aistudio",
                model="gemini-4-neon",
                url="https://aistudio.google.com/prompts/1DONE",
                status="done",
            )
            gw.execute_roster(
                action="set",
                roster_file=str(roster_file),
                role="retry_worker",
                site="gemini_task",
                model="gemini-4-hydrogen",
                url="https://gemini.google.com/app/RETRY1",
                status="timeout",
            )

            dispatched_roles: list[str] = []

            def _fake_ask(browser, prompt="", tab_url_hint="", **kwargs):
                dispatched_roles.append(tab_url_hint)
                p = MagicMock()
                p.is_closed.return_value = False
                p.evaluate.return_value = {
                    "url": "https://gemini.google.com/app/RETRY1",
                    "model": "Hydrogen",
                    "running": False,
                    "answer": "RETRIED_OK",
                    "text": "RETRIED_OK",
                    "images": [],
                    "hasActionToolbar": True,
                }
                mr_loc = MagicMock()
                mr_loc.count.return_value = 1
                p.locator.return_value = mr_loc
                return {"status": "dispatched", "model": "Hydrogen", "url": "https://gemini.google.com/app/RETRY1", "_page": p, "_before_count": 0}

            tasks = [
                {"role": "done_worker", "site": "aistudio", "model": "neon", "prompt": "skip me", "out_file": "done.md"},
                {"role": "retry_worker", "site": "gemini_task", "model": "hydrogen", "prompt": "retry me", "out_file": "retry.md"},
            ]
            with patch.object(gw, "execute_ask", side_effect=_fake_ask):
                res = gw.execute_wave(
                    browser=object(),
                    tasks=tasks,
                    roster_file=str(roster_file),
                    project="ResumeDemo",
                    project_dir=str(proj),
                    timeout_sec=10,
                    poll_interval_sec=0.05,
                    stagger_sec=0.0,
                    resume=True,
                )
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["succeeded"], 2)
            # 仅 retry_worker 被再次调度，done_worker 直接断点跳过
            self.assertEqual(dispatched_roles, ["https://gemini.google.com/app/RETRY1"])
            skipped_item = [x for x in res["results"] if x["role"] == "done_worker"][0]
            self.assertTrue(skipped_item.get("resumed_skipped"))
            self.assertEqual(out_retry.read_text(encoding="utf-8"), "RETRIED_OK")

            # 验证 gemini-spark task-net status 与 enable
            spark_loc = MagicMock()
            spark_loc.first = spark_loc
            spark_loc.count.return_value = 0
            spark_loc.is_visible.return_value = False
            spark_page = MagicMock()
            spark_page.url = "https://gemini.google.com/gemini-spark"
            spark_page.locator.return_value = spark_loc
            fake_ctx = MagicMock()
            fake_ctx.new_page.return_value = spark_page
            fake_browser = MagicMock()
            fake_browser.contexts = [fake_ctx]
            with patch.object(
                gw,
                "_read_spark_network_switch",
                side_effect=[
                    {"found": True, "enabled": False, "ariaLabel": "远程计算机的网络访问权限", "id": "sw-1"},
                    {"found": True, "enabled": True, "ariaLabel": "远程计算机的网络访问权限", "id": "sw-1"},
                ],
            ):
                tnet_res = gw.execute_task_network(fake_browser, action="enable")
            self.assertEqual(tnet_res["status"], "ok")
            self.assertTrue(tnet_res["network_enabled"])
            self.assertTrue(tnet_res["changed"])

            # 验证原生 MCP manifest 与 roster_manage 调用
            manifest_names = {t["name"] for t in gw._mcp_tools_manifest()}
            self.assertTrue({"web_doctor", "task_network", "gemini_ask", "aistudio_playground", "flow_generate", "web_wave", "roster_manage"}.issubset(manifest_names))
            mcp_roster = gw._handle_mcp_tool_call("roster_manage", {"action": "list", "file": str(roster_file)})
            self.assertEqual(mcp_roster["count"], 2)

            # 验证 is_ai_chrome_configured 检测与 select_entry_mode 异步等待
            fake_home = proj / "home"
            self.assertFalse(pu.is_ai_chrome_configured(home=fake_home))
            (pu.get_ai_chrome_profile_dir(home=fake_home) / "Default").mkdir(parents=True)
            self.assertTrue(pu.is_ai_chrome_configured(home=fake_home))

    def test_v13_agentlimb_bridge_adapter_and_routing(self) -> None:
        """验证 AgentLimb HTTP Bridge (/api/tool) 探测、Playwright 兼容适配与双通道自动路由。"""
        import http.server
        import re
        import socketserver
        import threading
        from unittest.mock import patch

        import agentlimb_bridge as ab

        recorded_calls: list[tuple[str, dict]] = []
        state = {"enable_api_tool": True, "no_window": False}

        class MockBridgeHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def _send(self, code: int, payload: dict):
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                if self.path == "/health":
                    self._send(200, {
                        "ok": True,
                        "service": "agentlimb-bridge",
                        "version": "0.8.1",
                        "port": self.server.server_address[1],
                        "browsers": 1,
                        "browserList": [{"id": "Profile-1", "label": "Work", "authorized": True, "active": True}],
                        "paired": True,
                        "authorized": True,
                        "stage": "ready",
                    })
                    return
                self._send(404, {"ok": False, "error": "not found"})

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                if self.path == "/api/tool":
                    if not state["enable_api_tool"]:
                        self._send(404, {"ok": False, "error": "not found"})
                        return
                    tool = body.get("tool", "")
                    args = body.get("arguments") or {}
                    recorded_calls.append((tool, args))
                    if tool == "ping":
                        self._send(200, {"ok": True, "result": {"result": {"ok": True, "pong": True}}})
                    elif tool == "tab_new":
                        if state["no_window"]:
                            self._send(200, {"ok": False, "error": "No current window"})
                        else:
                            self._send(200, {"ok": True, "result": {"result": {"ok": True, "tabId": 77, "url": args.get("url", "about:blank")}}})
                    elif tool == "tabs_context":
                        self._send(200, {"ok": True, "result": {"result": {"ok": True, "count": 1, "tabs": [{"id": 77, "url": "https://gemini.google.com/app/MOCK1"}]}}})
                    elif tool == "navigate":
                        self._send(200, {"ok": True, "result": {"result": {"ok": True, "url": args.get("url")}}})
                    elif tool == "javascript_eval":
                        expr = str(args.get("expression") or "")
                        if "return els.length;" in expr:
                            val = 2
                        elif "return Boolean(el && __gwaIsVisible(el));" in expr:
                            val = True
                        elif "hasRect" in expr:
                            val = {"found": True, "cx": 120.5, "cy": 80.0, "hasRect": True}
                        elif "return el ? __gwaNormText(el) : '';" in expr:
                            val = "任务"
                        else:
                            val = {"ok": True, "hello": "world"}
                        self._send(200, {"ok": True, "result": {"result": {"__gwa": 1, "ok": True, "href": "https://gemini.google.com/app/MOCK1", "val": val}}})
                    elif tool == "find":
                        self._send(200, {"ok": True, "result": {"result": {"ok": True, "count": 1, "matches": [{"ref": 9, "role": "button"}]}}})
                    elif tool in ("computer", "tab_activate", "tab_close", "browser_batch", "say", "wait"):
                        self._send(200, {"ok": True, "result": {"result": {"ok": True}}})
                    else:
                        self._send(200, {"ok": False, "error": f"unknown tool {tool}"})
                    return
                self._send(404, {"ok": False, "error": "not found"})

        class ReusableServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
            allow_reuse_address = True

        srv = ReusableServer(("127.0.0.1", 0), MockBridgeHandler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            # 1. 探测支持 /api/tool 的 Bridge
            info = ab.discover_agentlimb_bridge(ports=[port], check_api_tool=True)
            self.assertTrue(info["running"])
            self.assertTrue(info["authorized"])
            self.assertTrue(info["api_tool_supported"])

            browser = ab.connect_agentlimb_bridge(port_override=port)
            self.assertTrue(browser._is_agentlimb)
            self.assertTrue(browser.is_connected())

            ctx = browser.contexts[0]
            page = ctx.new_page()
            self.assertEqual(page.tab_id, 77)
            page.goto("https://gemini.google.com/app")
            self.assertIn("gemini.google.com", page.url)

            loc = page.locator('button:text-is("任务"):visible').filter(has_text=re.compile("任务")).first
            self.assertEqual(loc.count(), 2)
            self.assertTrue(loc.is_visible())
            self.assertEqual(loc.inner_text(), "任务")
            loc.click()
            loc.trusted_click()
            loc.fill("测试填表")
            page.keyboard.press("Control+Enter")
            browser.bridge.batch([{"tool": "tab_activate", "args": {"tabId": 77}}])
            ev = page.evaluate("() => ({a: 1})")
            self.assertEqual(ev, {"ok": True, "hello": "world"})
            ev_iife = page.evaluate("(() => ({a: 2}))()")
            self.assertEqual(ev_iife, {"ok": True, "hello": "world"})
            page.close()
            self.assertTrue(page.is_closed())

            tools_seen = [t for t, _ in recorded_calls]
            self.assertIn("find", tools_seen)
            self.assertIn("browser_batch", tools_seen)
            self.assertIn("computer", tools_seen)
            self.assertIn("tabs_context", tools_seen)
            self.assertIn("tab_close", tools_seen)

            # 2. _exec_browser auto 模式下当 B 未就绪时自动走 AgentLimb Bridge
            with patch.object(gw, "call_daemon", return_value=None), \
                 patch.object(gw, "_can_use_channel_b_quickly", return_value=False), \
                 patch.object(ab, "DEFAULT_AGENTLIMB_PORTS", [port]):
                routed = gw._exec_browser(
                    port=None,
                    path="/usage",
                    payload={},
                    local_fn=lambda b: {"status": "ok", "is_al": getattr(b, "_is_agentlimb", False)},
                    channel="auto",
                )
            self.assertTrue(routed["is_al"])
            self.assertEqual(routed["channel"], "A_agentlimb_bridge")

            # 3. Chrome 无打开窗口时报错转为中文指引
            state["no_window"] = True
            with self.assertRaises(RuntimeError) as err_ctx:
                ctx.new_page()
            self.assertIn("No current window", str(err_ctx.exception))
            self.assertIn("日常 Chrome", str(err_ctx.exception))
            state["no_window"] = False

            # 4. 兼容原版 AgentLimb (无 /api/tool 返回 404 时准确识别 mcp_only)
            state["enable_api_tool"] = False
            mcp_only = ab.discover_agentlimb_bridge(ports=[port], check_api_tool=True)
            self.assertTrue(mcp_only["running"])
            self.assertFalse(mcp_only["api_tool_supported"])
            with self.assertRaises(RuntimeError):
                ab.connect_agentlimb_bridge(port_override=port)
        finally:
            srv.shutdown()
            srv.server_close()

        # 5. 双通道会话状态隔离：通道 A 与通道 B 的最近会话 URL 互不覆盖
        with tempfile.TemporaryDirectory() as td:
            old_sf = gw.SESSION_STATE_FILE
            try:
                gw.SESSION_STATE_FILE = Path(td) / "sessions.json"
                gw._save_last_session("gemini", "https://gemini.google.com/app/chan_b_id")
                gw._save_last_session("gemini", "https://gemini.google.com/app/chan_a_id", channel="a")
                self.assertEqual(gw._load_last_session("gemini"), "https://gemini.google.com/app/chan_b_id")
                self.assertEqual(gw._load_last_session("gemini", channel="a"), "https://gemini.google.com/app/chan_a_id")
            finally:
                gw.SESSION_STATE_FILE = old_sf

    def test_v14_update_failure_cooldown_exec_browser_dedup_and_tab_zero(self) -> None:
        """验证更新检测失败冷却缓存、_exec_browser 去重探测与 tabId=0 边界处理。"""
        from unittest.mock import patch
        import agentlimb_bridge as ab

        # 1. check_for_updates 失败应写入冷却期，cache_hours>0 时不再重复联网，cache_hours=0 时强制重检
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ss._write_version_meta(root, REPO_ROOT, commit="abc1234", last_checked_at="2020-01-01T00:00:00+00:00")
            with patch.object(ss, "_fetch_remote_head", return_value=("", "", "simulated timeout")) as mock_fetch:
                r1 = ss.check_for_updates(root, REPO_ROOT, cache_hours=24.0)
                self.assertEqual(mock_fetch.call_count, 1)
                self.assertTrue(r1["checked_network"])
                self.assertEqual(r1["error"], "simulated timeout")

                r2 = ss.check_for_updates(root, REPO_ROOT, cache_hours=24.0)
                self.assertEqual(mock_fetch.call_count, 1)
                self.assertTrue(r2["cache_hit"])
                self.assertEqual(r2["error"], "simulated timeout")

            with patch.object(ss, "_fetch_remote_head", return_value=("def5678", "ok", "")) as mock_fetch_ok:
                r3 = ss.check_for_updates(root, REPO_ROOT, cache_hours=0.0)
                self.assertEqual(mock_fetch_ok.call_count, 1)
                self.assertEqual(r3["remote_commit"], "def5678")
                self.assertIsNone(r3["error"])
                meta_after = ss._read_version_meta(root)
                self.assertNotIn("last_error_at", meta_after)

        # 2. _exec_browser(channel='auto') 在 call_daemon 返回 None 且 B 快速就绪时不重复调 call_daemon
        mock_page = MagicMock()
        mock_browser = MagicMock()
        mock_pw_ctx = MagicMock()
        mock_pw_ctx.__enter__.return_value.chromium.connect_over_cdp.return_value = mock_browser
        with (
            patch.object(gw, "call_daemon", return_value=None) as m_daemon,
            patch.object(gw, "_can_use_channel_b_quickly", return_value=True),
            patch.object(gw, "get_cdp_ws_url", return_value="ws://127.0.0.1:9229/devtools/browser/x"),
            patch.object(gw, "_get_sync_playwright", return_value=lambda: mock_pw_ctx),
        ):
            res_b = gw._exec_browser(
                port=None,
                path="/usage",
                payload={},
                local_fn=lambda b: {"status": "ok", "page": mock_page is not None},
                channel="auto",
            )
        self.assertEqual(m_daemon.call_count, 1)
        self.assertEqual(res_b["channel"], "B_cdp")

        # 3. _exec_browser 复用已知 bridge_info，不再次触发 discover_agentlimb_bridge
        fake_info = {"running": True, "authorized": True, "api_tool_supported": True, "port": 8765, "base_url": "http://127.0.0.1:8765"}
        with (
            patch.object(gw, "call_daemon", return_value=None),
            patch.object(gw, "_can_use_channel_b_quickly", return_value=False),
            patch.object(ab, "discover_agentlimb_bridge", return_value=fake_info) as m_disc,
        ):
            res_a = gw._exec_browser(
                port=None,
                path="/usage",
                payload={},
                local_fn=lambda b: {"status": "ok", "port": b.bridge.port},
                channel="auto",
            )
        self.assertEqual(m_disc.call_count, 1)
        self.assertEqual(res_a["port"], 8765)
        self.assertEqual(res_a["channel"], "A_agentlimb_bridge")

        # 4. AgentLimb tabId=0 边界匹配与 new_page 创建
        fake_bridge = MagicMock()
        fake_bridge.call_tool.side_effect = [
            {"tabId": 0, "url": "https://gemini.google.com/app"},
            {"tabs": [{"id": 0, "url": "https://gemini.google.com/app/zero"}]},
            {"tabs": []},
        ]
        al_browser = ab.AgentLimbBrowser(fake_bridge)
        p0 = al_browser.contexts[0].new_page()
        self.assertEqual(p0.tab_id, 0)
        p0._url = ""
        self.assertEqual(p0.url, "https://gemini.google.com/app/zero")
        self.assertTrue(p0.is_closed())

    def test_v15_multi_profile_fallback_retry_and_doctor_hints(self) -> None:
        """验证多 Profile 自动优选有窗口者、Chrome 瞬态拖拽退避重试、doctor 精准提示及最新 UI 选择器。"""
        import http.server
        import inspect
        import threading
        from unittest.mock import patch
        import agentlimb_bridge as ab

        state = {"tab_new_calls": 0}

        class MockMultiProfileHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def do_GET(self):
                if self.path == "/health":
                    body = json.dumps({
                        "ok": True,
                        "service": "agentlimb-bridge",
                        "version": "0.8.1",
                        "port": self.server.server_port,
                        "browsers": 2,
                        "browserList": [
                            {"id": "Profile-empty", "label": "Profile-empty", "authorized": True, "active": True},
                            {"id": "Profile-live", "label": "Profile-live", "authorized": True, "active": False},
                        ],
                        "paired": True,
                        "authorized": True,
                        "stage": "ready",
                    }).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0") or 0)
                req = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                tool = req.get("tool")
                args = req.get("arguments") or {}
                if tool == "ping":
                    resp = {"ok": True, "result": {"result": {"pong": True}}}
                elif tool == "tabs_context":
                    prof = args.get("browser")
                    if prof == "Profile-live":
                        resp = {"ok": True, "result": {"result": {"ok": True, "tabs": [{"id": 101, "url": "https://gemini.google.com/app"}]}}}
                    else:
                        resp = {"ok": True, "result": {"result": {"ok": True, "tabs": []}}}
                elif tool == "tab_new":
                    state["tab_new_calls"] += 1
                    if state["tab_new_calls"] == 1:
                        resp = {"ok": False, "error": "Tabs cannot be edited right now (user may be dragging a tab)."}
                    else:
                        resp = {"ok": True, "result": {"result": {"tabId": 202, "url": "about:blank"}}}
                else:
                    resp = {"ok": True, "result": {"result": {"ok": True}}}
                raw = json.dumps(resp).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockMultiProfileHandler)
        port = srv.server_port
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # 1. 自动跳过 active 但空窗口的 Profile-empty，选中拥有打开标签页的 Profile-live
            browser = ab.connect_agentlimb_bridge(port_override=port)
            self.assertEqual(browser.bridge.browser_profile, "Profile-live")
            self.assertEqual(browser.bridge_info.get("selected_browser"), "Profile-live")

            # 2. Chrome 瞬态拖拽报错自动重试后成功建页
            with patch.object(ab.time, "sleep", return_value=None):
                pg = browser.contexts[0].new_page()
            self.assertEqual(pg.tab_id, 202)
            self.assertEqual(state["tab_new_calls"], 2)
        finally:
            srv.shutdown()
            srv.server_close()

        # 3. execute_doctor 遇到 No current window 时不得误报缺账号登录或 Flow 缺点数
        no_win_err = "AgentLimb 桥接已连接，但当前日常 Chrome 没有打开的浏览器窗口（No current window），请先打开一个 Chrome 窗口后重试。"
        with (
            patch.object(ss, "detect_chrome_cdp", return_value={"cdp_http_ready": False, "ai_chrome_configured": False, "cdp_mode": "inactive"}),
            patch.object(ss, "detect_agentlimb_mcp", return_value={"configured": True}),
            patch.object(ss, "detect_agentlimb_bridge", return_value={"running": True, "authorized": True, "api_tool_supported": True, "port": 8765, "base_url": "http://127.0.0.1:8765"}),
            patch.object(ab, "connect_agentlimb_bridge", return_value=MagicMock(bridge_info={"running": True, "authorized": True, "api_tool_supported": True, "port": 8765})),
            patch.object(gw, "_doctor_probe_browser", return_value={
                "usage": {"status": "error", "error": no_win_err},
                "task_network": {"status": "error", "error": no_win_err},
                "flow_usage": {"status": "error", "error": no_win_err},
            }),
        ):
            doc = gw.execute_doctor(channel="a")
        joined_hints = "\n".join(doc["hints"])
        self.assertIn("--browser-profile", joined_hints)
        self.assertNotIn("登录一次 Google 账号", joined_hints)
        self.assertNotIn("Flow 点数不足", joined_hints)

        # 4. AI Studio 模型选择放宽长度阈值且 Flow 点数入口优先命中 .header-user-button
        sel_src = inspect.getsource(gw._aistudio_select_playground_model)
        self.assertNotIn("txt.length > 260", sel_src)
        self.assertIn("ms-sliding-right-panel", sel_src)
        flow_src = inspect.getsource(gw.execute_flow_usage)
        self.assertIn(".header-user-button", flow_src)

    def test_v16_version_sync_new_gemini_selector_and_minimized_window_visibility(self) -> None:
        """验证 v1.6.0 引入的新版 React Gemini 响应选择器与最小化窗口可见性兼容。"""
        import inspect
        import agentlimb_bridge as ab

        self.assertIn("model-response", gw._GEMINI_RESPONSE_SELECTOR)
        self.assertIn('section[data-test-id="model-response"]', gw._GEMINI_RESPONSE_SELECTOR)
        self.assertIn("window.innerWidth === 0 || window.innerHeight === 0", ab._GWA_DOM_HELPER_JS)

        mcp_src = inspect.getsource(gw.run_mcp_server)
        self.assertIn("SKILL_VERSION", mcp_src)
        doc_src = inspect.getsource(gw.execute_doctor)
        self.assertIn('"version": SKILL_VERSION', doc_src)

    def test_v17_models_and_silent_background_mode(self) -> None:
        """验证 v1.7.0 最新模型列表映射（Helium/Lyria 4/Nano Banana 3/Argon 弃用重定向）及纯后台静默模式。"""
        import inspect

        self.assertEqual(gw.SKILL_VERSION, "1.7.0")
        self.assertEqual(ss.SKILL_VERSION, "1.7.0")
        self.assertEqual(gw.AISTUDIO_MODEL_MAP["neon"], "Gemini Neon")
        self.assertEqual(gw.AISTUDIO_MODEL_MAP["helium"], "Gemini Helium")
        self.assertEqual(gw.AISTUDIO_MODEL_MAP["argon"], "Gemini Neon")
        self.assertEqual(gw.FLOW_MODEL_ALIASES["nano"], "Nano Banana 3")
        self.assertEqual(gw.FLOW_MODEL_ALIASES["nano2.1"], "Nano Banana 2.1")

        # 所有入口默认后台静默（不抢焦点、不弹出标签栏）
        for fn in (
            gw.get_gemini_page,
            gw.execute_ask,
            gw.execute_fetch,
            gw._get_aistudio_page,
            gw.execute_playground,
            gw.execute_build,
            gw.execute_flow,
            gw.execute_wave,
        ):
            self.assertFalse(inspect.signature(fn).parameters["bring_to_front"].default, f"{fn.__name__} 默认应为后台静默")

        # 验证 _new_background_page 在 CDP 下走 Target.createTarget(background=True)
        bg_page = MagicMock()
        fg_page = MagicMock()
        cdp_calls = []

        class FakeBrowserCDP:
            def send(self, method, params=None):
                cdp_calls.append((method, params))
                return {"targetId": "BG_TARGET_1"}

            def detach(self):
                pass

        class FakePageCDP:
            def __init__(self, tid):
                self._tid = tid

            def send(self, method, params=None):
                return {"targetInfo": {"targetId": self._tid}}

            def detach(self):
                pass

        fake_ctx = MagicMock()
        fake_ctx.pages = [fg_page, bg_page]
        fake_ctx.new_cdp_session.side_effect = lambda pg: FakePageCDP("BG_TARGET_1" if pg is bg_page else "FG_TARGET_0")
        fake_browser = MagicMock()
        fake_browser._is_agentlimb = False
        fake_browser.new_browser_cdp_session.return_value = FakeBrowserCDP()

        picked = gw._new_background_page(fake_ctx, fake_browser, bring_to_front=False)
        self.assertIs(picked, bg_page)
        self.assertEqual(cdp_calls, [("Target.createTarget", {"url": "about:blank", "background": True})])

        # 验证 AgentLimb 通道后台建页显式传 active=False
        al_ctx = MagicMock()
        al_browser = MagicMock()
        al_browser._is_agentlimb = True
        gw._new_background_page(al_ctx, al_browser, bring_to_front=False)
        al_ctx.new_page.assert_called_once_with(active=False)

        # 验证 Windows 启动参数使用 SW_SHOWMINNOACTIVE (7)
        pu_src = inspect.getsource(pu.launch_ai_chrome)
        self.assertIn("Win32_ProcessStartup", pu_src)
        self.assertIn("ShowWindow = [uint16]7", pu_src)
        self.assertIn("wShowWindow = 7", pu_src)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            meta = ss._write_version_meta(root, REPO_ROOT, commit="1234567")
            self.assertEqual(meta["version"], "1.7.0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
