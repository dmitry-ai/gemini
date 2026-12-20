# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Add Turn-1 new-chat workspace garbage collector and behavioral test suite": https://github.com/dmitry-ai/gemini/issues/3
from __future__ import annotations
from pathlib import Path
import importlib.util
import json
import os
import stat
import tempfile
import time
import unittest
# @used-by :meth:`GcOnceTests.test_01_seed_existing_registers_without_deleting()`
# @used-by :meth:`GcOnceTests.test_02_new_chat_birth_purges_intermediate_and_preserves_protected()`
# @used-by :meth:`GcOnceTests.test_03_blocks_followup_older_chat_and_invalid_cwd()`
def _load_gc_module():
	script_path = Path(__file__).resolve().parents[1] / 'skills' / 'df-autonomy' / 'scripts' / 'gc_once.py'
	spec = importlib.util.spec_from_file_location('gc_once', script_path)
	if None is spec or None is spec.loader:
		raise RuntimeError(f'Unable to load {script_path}')
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod
class GcOnceTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_seed_existing_registers_without_deleting(self) -> None:
		gc_mod = _load_gc_module()
		with tempfile.TemporaryDirectory() as tmp:
			wd = Path(tmp)
			old_chat = wd / 'c_1111111111111111'
			cur_chat = wd / 'c_2222222222222222'
			(old_chat / 'repos').mkdir(parents=True)
			(old_chat / 'repos' / 'blob.bin').write_bytes(b'x' * 4096)
			cur_chat.mkdir()
			res = gc_mod.run_gc(cwd=cur_chat, argv=['--seed-existing'], wd=wd)
			self.assertIn('SEEDED: 2 existing chats', res)
			self.assertTrue((old_chat / 'repos' / 'blob.bin').is_file())
			self.assertTrue((cur_chat / '.gc_initialized').is_file())
			self.assertEqual('SKIP: existing_or_non_newest_chat', gc_mod.run_gc(cwd=cur_chat, argv=[], wd=wd))
	# @used-by :mod:`unittest`
	def test_02_new_chat_birth_purges_intermediate_and_preserves_protected(self) -> None:
		gc_mod = _load_gc_module()
		with tempfile.TemporaryDirectory() as tmp:
			wd = Path(tmp)
			(wd / 'memory').mkdir()
			(wd / 'memory' / 'keep.txt').write_text('keep', encoding='utf-8')
			old_chat = wd / 'c_aaaaaaaaaaaaaaaa'
			pack_dir = old_chat / 'repos' / '.git' / 'objects' / 'pack'
			pack_dir.mkdir(parents=True)
			pack_file = pack_dir / 'pack-1.pack'
			pack_file.write_bytes(b'p' * 8192)
			os.chmod(pack_file, stat.S_IRUSR)
			os.chmod(pack_dir, stat.S_IRUSR | stat.S_IXUSR)
			(old_chat / 'user_uploaded_files').mkdir()
			(old_chat / 'user_uploaded_files' / 'in.txt').write_text('u', encoding='utf-8')
			out_dir = old_chat / 'artifacts' / 'file_generation' / 'ttl=63d' / 'output'
			inter_dir = old_chat / 'artifacts' / 'file_generation' / 'ttl=63d' / 'intermediate'
			out_dir.mkdir(parents=True)
			inter_dir.mkdir(parents=True)
			(out_dir / 'report.pdf').write_bytes(b'pdf')
			(inter_dir / 'draft.tmp').write_bytes(b'd' * 2048)
			gc_mod.run_gc(cwd=old_chat, argv=['--seed-existing'], wd=wd)
			time.sleep(0.02)
			new_chat = wd / 'c_bbbbbbbbbbbbbbbb'
			new_chat.mkdir()
			(new_chat / 'user_uploaded_files').mkdir()
			res = gc_mod.run_gc(cwd=new_chat, argv=[], wd=wd)
			self.assertTrue(res.startswith('GC_OK: cleaned_chats=1'))
			self.assertFalse((old_chat / 'repos').exists())
			self.assertFalse(inter_dir.exists())
			self.assertTrue((old_chat / 'user_uploaded_files' / 'in.txt').is_file())
			self.assertTrue((out_dir / 'report.pdf').is_file())
			self.assertTrue((old_chat / '.gc_initialized').is_file())
			self.assertTrue((wd / 'memory' / 'keep.txt').is_file())
	# @used-by :mod:`unittest`
	def test_03_blocks_followup_older_chat_and_invalid_cwd(self) -> None:
		gc_mod = _load_gc_module()
		with tempfile.TemporaryDirectory() as tmp:
			wd = Path(tmp)
			chat_a = wd / 'c_000000000000000a'
			chat_a.mkdir()
			time.sleep(0.02)
			chat_b = wd / 'c_000000000000000b'
			(chat_b / 'repos').mkdir(parents=True)
			(chat_b / 'repos' / 'active.txt').write_text('live', encoding='utf-8')
			self.assertEqual('SKIP: existing_or_non_newest_chat', gc_mod.run_gc(cwd=chat_a, argv=[], wd=wd))
			self.assertTrue((chat_b / 'repos' / 'active.txt').is_file())
			chat_c = wd / 'c_000000000000000c'
			time.sleep(0.02)
			(chat_c / 'repos').mkdir(parents=True)
			self.assertEqual('SKIP: existing_or_non_newest_chat', gc_mod.run_gc(cwd=chat_c, argv=[], wd=wd))
			self.assertEqual('SKIP: invalid_cwd', gc_mod.run_gc(cwd=wd / 'not_a_chat', argv=[], wd=wd))
			state = json.loads((wd / '.df_gc' / 'state.json').read_text(encoding='utf-8'))
			self.assertIn('c_000000000000000a', state['seen_chats'])
if '__main__' == __name__:
	unittest.main()
