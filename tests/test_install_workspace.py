# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Extract install_workspace CLI and make 🕮/Installation.md executable from a single URL": https://github.com/dmitry-ai/gemini/issues/6
# 2026-12-20 "Exclude bytecode from staged skill_dir packages and split clone/prepare commands against PolicyEngine blocks": https://github.com/dmitry-ai/gemini/issues/7
# 2026-12-20 "Rename url-sanitizer-guard skill to df-url and support in-place skill renames during installation": https://github.com/dmitry-ai/gemini/issues/8
from __future__ import annotations
from pathlib import Path
import importlib.util
import shutil
import tempfile
import unittest
# @used-by :meth:`InstallWorkspaceTests.test_01_prepare_and_finalize_roundtrip()`
# @used-by :meth:`InstallWorkspaceTests.test_02_rejects_invalid_workspace_and_missing_gc()`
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
	def test_01_prepare_and_finalize_roundtrip(self) -> None:
		inst = _load_installer()
		repo_root = Path(__file__).resolve().parents[1]
		with tempfile.TemporaryDirectory() as tmp:
			wd = Path(tmp)
			old_chat = wd / 'c_1111111111111111'
			(old_chat / 'repos').mkdir(parents=True)
			(old_chat / 'repos' / 'data.bin').write_bytes(b'z' * 1024)
			w = wd / 'c_2222222222222222'
			clone_dir = w / '.gemini-install'
			shutil.copytree(repo_root / 'skills', clone_dir / 'skills')
			pycache = clone_dir / 'skills' / 'df-autonomy' / 'scripts' / '__pycache__'
			pycache.mkdir(parents=True, exist_ok=True)
			(pycache / 'gc_once.cpython-311.pyc').write_bytes(b'\x00\x01')
			(clone_dir / 'tests').mkdir(parents=True)
			shutil.copy2(repo_root / 'tests' / 'test_gc_once.py', clone_dir / 'tests' / 'test_gc_once.py')
			prep = inst.run_install(finalize=False, wd=wd, workspace=w)
			self.assertTrue(any((ln.startswith('SKILL\tdf-autonomy\tskill_dir\t') and ln.endswith('\t-') for ln in prep)))
			self.assertTrue(any((ln.startswith('SKILL\tdf-github\tcontent\t') and ln.endswith('\t-') for ln in prep)))
			self.assertTrue(any((ln.startswith('SKILL\tdf-url\tcontent\t') and ln.endswith('\turl-sanitizer-guard') for ln in prep)))
			self.assertFalse(any((ln.startswith('SKILL\turl-sanitizer-guard\t') for ln in prep)))
			self.assertEqual([], list((w / 'skills').rglob('*.pyc')))
			self.assertEqual([], list((w / 'skills').rglob('__pycache__')))
			gc_dst = wd / '.df_gc' / 'gc_once.py'
			gc_dst.parent.mkdir(parents=True, exist_ok=True)
			shutil.copy2(clone_dir / 'skills' / 'df-autonomy' / 'scripts' / 'gc_once.py', gc_dst)
			fin = inst.run_install(finalize=True, wd=wd, workspace=w)
			self.assertEqual(1, len(fin))
			self.assertIn('SEEDED: 2 existing chats', fin[0])
			self.assertFalse(clone_dir.exists())
			self.assertFalse((w / 'skills').exists())
			self.assertTrue((old_chat / 'repos' / 'data.bin').is_file())
	# @used-by :mod:`unittest`
	def test_02_rejects_invalid_workspace_and_missing_gc(self) -> None:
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
