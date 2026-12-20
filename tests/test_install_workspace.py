# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Extract install_workspace CLI and make 🕮/Installation.md executable from a single URL": https://github.com/dmitry-ai/gemini/issues/6
# 2026-12-20 "Exclude bytecode from staged skill_dir packages and split clone/prepare commands against PolicyEngine blocks": https://github.com/dmitry-ai/gemini/issues/7
# 2026-12-20 "Rename url-sanitizer-guard skill to df-url and support in-place skill renames during installation": https://github.com/dmitry-ai/gemini/issues/8
# 2026-12-20 "Run live Turn-1 workspace cleanup during installation finalize and report actual GC and free disk metrics": https://github.com/dmitry-ai/gemini/issues/9
from __future__ import annotations
from pathlib import Path
import importlib.util
import shutil
import tempfile
import time
import unittest
# @used-by :meth:`InstallWorkspaceTests.test_01_new_chat_finalize_sweeps_previous_chats_and_reports_disk()`
# @used-by :meth:`InstallWorkspaceTests.test_02_turn1_already_swept_and_existing_chat_skip()`
# @used-by :meth:`InstallWorkspaceTests.test_03_rejects_invalid_workspace_and_missing_gc()`
def _load_installer():
	script_path = Path(__file__).resolve().parents[1] / 'scripts' / 'install_workspace.py'
	spec = importlib.util.spec_from_file_location('install_workspace', script_path)
	if None is spec or None is spec.loader:
		raise RuntimeError(f'Unable to load {script_path}')
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod
class InstallWorkspaceTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_new_chat_finalize_sweeps_previous_chats_and_reports_disk(self) -> None:
		inst = _load_installer()
		repo_root = Path(__file__).resolve().parents[1]
		with tempfile.TemporaryDirectory() as tmp:
			wd = Path(tmp)
			old_chat = wd / 'c_1111111111111111'
			(old_chat / 'repos').mkdir(parents=True)
			(old_chat / 'repos' / 'data.bin').write_bytes(b'z' * 8192)
			time.sleep(0.02)
			w = wd / 'c_2222222222222222'
			(w / 'repos' / 'gemini').mkdir(parents=True)
			clone_dir = w / '.gemini-install'
			shutil.copytree(repo_root / 'skills', clone_dir / 'skills')
			pycache = clone_dir / 'skills' / 'df-autonomy' / 'scripts' / '__pycache__'
			pycache.mkdir(parents=True, exist_ok=True)
			(pycache / 'gc_once.cpython-311.pyc').write_bytes(b'\x00\x01')
			(clone_dir / 'tests').mkdir(parents=True)
			shutil.copy2(repo_root / 'tests' / 'test_gc_once.py', clone_dir / 'tests' / 'test_gc_once.py')
			prep = inst.run_install(finalize=False, wd=wd, workspace=w)
			self.assertTrue(any((ln.startswith('SKILL\tdf-url\tcontent\t') and ln.endswith('\turl-sanitizer-guard') for ln in prep)))
			self.assertEqual([], list((w / 'skills').rglob('*.pyc')))
			gc_dst = wd / '.df_gc' / 'gc_once.py'
			gc_dst.parent.mkdir(parents=True, exist_ok=True)
			shutil.copy2(clone_dir / 'skills' / 'df-autonomy' / 'scripts' / 'gc_once.py', gc_dst)
			fin = inst.run_install(finalize=True, wd=wd, workspace=w)
			self.assertEqual(2, len(fin))
			self.assertTrue(fin[0].startswith('GC_OK: cleaned_chats=1'))
			self.assertTrue(fin[1].startswith('DISK_MB\tfree='))
			self.assertFalse((old_chat / 'repos').exists())
			self.assertFalse(clone_dir.exists())
			self.assertFalse((w / 'repos').exists())
	# @used-by :mod:`unittest`
	def test_02_turn1_already_swept_and_existing_chat_skip(self) -> None:
		inst = _load_installer()
		repo_root = Path(__file__).resolve().parents[1]
		with tempfile.TemporaryDirectory() as tmp:
			wd = Path(tmp)
			old_chat = wd / 'c_aaaaaaaaaaaaaaaa'
			(old_chat / 'repos').mkdir(parents=True)
			(old_chat / 'repos' / 'data.bin').write_bytes(b'x' * 4096)
			time.sleep(0.02)
			new_chat = wd / 'c_bbbbbbbbbbbbbbbb'
			new_chat.mkdir()
			gc_dst = wd / '.df_gc' / 'gc_once.py'
			gc_dst.parent.mkdir(parents=True, exist_ok=True)
			shutil.copy2(repo_root / 'skills' / 'df-autonomy' / 'scripts' / 'gc_once.py', gc_dst)
			gc_mod = inst._load_module('gc_turn1', gc_dst)
			gc_mod.run_gc(cwd=new_chat, argv=[], wd=wd)
			(new_chat / '.gemini-install').mkdir()
			fin = inst.run_install(finalize=True, wd=wd, workspace=new_chat)
			self.assertIn('(turn1)', fin[0])
			self.assertIn('cleaned_chats=1', fin[0])
			time.sleep(0.02)
			existing = wd / 'c_cccccccccccccccc'
			(existing / 'repos' / 'other').mkdir(parents=True)
			(existing / 'repos' / 'other' / 'keep.txt').write_text('k', encoding='utf-8')
			fin2 = inst.run_install(finalize=True, wd=wd, workspace=existing)
			self.assertEqual('SKIP: existing_or_non_newest_chat', fin2[0])
			self.assertTrue((existing / 'repos' / 'other' / 'keep.txt').is_file())
	# @used-by :mod:`unittest`
	def test_03_rejects_invalid_workspace_and_missing_gc(self) -> None:
		inst = _load_installer()
		with tempfile.TemporaryDirectory() as tmp:
			wd = Path(tmp)
			bad = wd / 'bad_name'
			bad.mkdir()
			with self.assertRaises(ValueError):
				inst.run_install(finalize=False, wd=wd, workspace=bad)
			w = wd / 'c_3333333333333333'
			w.mkdir()
			with self.assertRaises(FileNotFoundError):
				inst.run_install(finalize=True, wd=wd, workspace=w)
if '__main__' == __name__:
	unittest.main()
