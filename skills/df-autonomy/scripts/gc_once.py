# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Add Turn-1 new-chat workspace garbage collector and behavioral test suite": https://github.com/dmitry-ai/gemini/issues/3
# 2026-12-20 "Run live Turn-1 workspace cleanup during installation finalize and report actual GC and free disk metrics": https://github.com/dmitry-ai/gemini/issues/9
from __future__ import annotations
from pathlib import Path
import fcntl
import json
import os
import re
import shutil
import stat
import sys
import time
CHAT_DIR_RE = re.compile('^c_[0-9a-f]{16}$')
DEFAULT_WD = Path('/working_dir')
GC_DIR_NAME = '.df_gc'
LOCK_NAME = 'gc.lock'
PRESERVE_TOP = frozenset(('.gc_initialized', 'user_uploaded_files'))
SENTINEL_NAME = '.gc_initialized'
STATE_NAME = 'state.json'
# @used-by :func:`_execute_locked_gc()`
def _collect_chats(wd: Path) -> dict[str, int]:
	r: dict[str, int] = {}
	for entry in wd.iterdir():
		if None is not CHAT_DIR_RE.fullmatch(entry.name) and entry.is_dir() and (not entry.is_symlink()):
			try:
				r[entry.name] = entry.lstat().st_ctime_ns
			except OSError:
				pass
	return r
# @used-by :func:`run_gc()`
def _execute_locked_gc(eff_wd: Path, eff_cwd: Path, state_file: Path, bootstrap: bool) -> str:
	all_chats = _collect_chats(eff_wd)
	state = _load_state(state_file, all_chats, bootstrap)
	sentinel = eff_cwd / SENTINEL_NAME
	if bootstrap:
		r = _seed_existing(state_file, state, all_chats, sentinel)
	else:
		r = _run_birth_check_and_sweep(eff_wd, eff_cwd, state_file, state, all_chats, sentinel)
	return r
# @used-by :func:`_remove_path()`
def _force_writable_remove(func, path, _exc_info) -> None:
	try:
		parent = os.path.dirname(path)
		if parent:
			os.chmod(parent, stat.S_IRWXU)
		if not os.path.islink(path) and os.path.exists(path):
			os.chmod(path, stat.S_IRWXU)
		func(path)
	except OSError:
		pass
# @used-by :func:`_run_birth_check_and_sweep()`
def _is_new_birth(cwd: Path, all_chats: dict[str, int], seen: set[str], max_seen_ns: int) -> bool:
	cur_ns = all_chats.get(cwd.name, 0)
	max_sib_ns = max((ns for cid, ns in all_chats.items() if cid != cwd.name), default=0)
	existing_children = {p.name for p in cwd.iterdir()} - {'user_uploaded_files'}
	return (not (cwd / SENTINEL_NAME).exists()) and (cwd.name not in seen) and (cur_ns >= max_sib_ns) and (cur_ns >= max_seen_ns) and (not existing_children)
# @used-by :func:`_execute_locked_gc()`
def _load_state(state_file: Path, all_chats: dict[str, int], is_bootstrap: bool) -> dict:
	r: dict | None = None
	if state_file.is_file():
		try:
			loaded = json.loads(state_file.read_text(encoding='utf-8'))
			r = loaded if dict == type(loaded) else None
		except (OSError, ValueError):
			r = None
	if None is r:
		seeded = sorted(all_chats) if is_bootstrap else []
		max_ns = max(all_chats.values(), default=0) if is_bootstrap else 0
		r = {'last_gc_chat': None, 'max_ctime_ns': max_ns, 'seen_chats': seeded}
		_write_state(state_file, r)
	return r
# @used-by :func:`_purge_intermediate_in_chat()`
def _purge_artifacts_dir(art_dir: Path) -> int:
	out_dir = art_dir / 'file_generation' / 'ttl=63d' / 'output'
	if not (out_dir.is_dir() and any(out_dir.iterdir())):
		r = _remove_path(art_dir)
	else:
		r = 0
		for sub in (art_dir / 'file_generation' / 'ttl=63d' / 'intermediate', art_dir / 'planner'):
			if sub.exists():
				r += _remove_path(sub)
	return r
# @used-by :func:`_sweep_siblings()`
def _purge_intermediate_in_chat(chat_dir: Path) -> int:
	r = 0
	for child in list(chat_dir.iterdir()):
		if child.name in PRESERVE_TOP:
			continue
		if 'artifacts' == child.name and child.is_dir() and (not child.is_symlink()):
			r += _purge_artifacts_dir(child)
		else:
			r += _remove_path(child)
	return r
# @used-by :func:`_run_birth_check_and_sweep()`
def _record_sweep_stats(state: dict, cid: str, cleaned: int, freed: int) -> None:
	state['last_gc_at_utc'] = int(time.time())
	state['last_gc_chat'] = cid
	state['last_gc_cleaned_chats'] = cleaned
	state['last_gc_freed_mb'] = round(freed / (1024 * 1024), 2)
# @used-by :func:`_purge_artifacts_dir()`
# @used-by :func:`_purge_intermediate_in_chat()`
def _remove_path(target: Path) -> int:
	r = 0
	try:
		if target.is_symlink() or (not target.is_dir()):
			r = target.lstat().st_size
			target.unlink(missing_ok=True)
		else:
			r = _walk_writable_bytes(target)
			shutil.rmtree(target, onerror=_force_writable_remove)
	except OSError:
		pass
	return r
# @used-by :func:`_execute_locked_gc()`
def _run_birth_check_and_sweep(eff_wd: Path, eff_cwd: Path, state_file: Path, state: dict, all_chats: dict[str, int], sentinel: Path) -> str:
	seen = set(state.get('seen_chats') or ())
	max_seen_ns = int(state.get('max_ctime_ns') or 0)
	new_birth = _is_new_birth(eff_cwd, all_chats, seen, max_seen_ns)
	seen.update(all_chats)
	state['max_ctime_ns'] = max([max_seen_ns, *all_chats.values()])
	state['seen_chats'] = sorted(seen)
	sentinel.touch(exist_ok=True)
	if not new_birth:
		_write_state(state_file, state)
		r = 'SKIP: existing_or_non_newest_chat'
	else:
		cleaned, freed = _sweep_siblings(eff_wd, all_chats, eff_cwd.name)
		_record_sweep_stats(state, eff_cwd.name, cleaned, freed)
		_write_state(state_file, state)
		r = f'GC_OK: cleaned_chats={cleaned} freed_mb={freed / (1024 * 1024):.2f}'
	return r
# @used-by :func:`_execute_locked_gc()`
def _seed_existing(state_file: Path, state: dict, all_chats: dict[str, int], sentinel: Path) -> str:
	merged = sorted(set(state.get('seen_chats') or ()) | set(all_chats))
	max_ns = max([int(state.get('max_ctime_ns') or 0), *all_chats.values()])
	state['max_ctime_ns'] = max_ns
	state['seen_chats'] = merged
	_write_state(state_file, state)
	sentinel.touch(exist_ok=True)
	return f'SEEDED: {len(merged)} existing chats registered without cleanup'
# @used-by :func:`_run_birth_check_and_sweep()`
def _sweep_siblings(wd: Path, all_chats: dict[str, int], active_cid: str) -> tuple[int, int]:
	cleaned = 0
	freed = 0
	for cid in sorted(all_chats):
		if cid != active_cid:
			sib_dir = wd / cid
			df = _purge_intermediate_in_chat(sib_dir)
			if 0 < df:
				cleaned += 1
				freed += df
			(sib_dir / SENTINEL_NAME).touch(exist_ok=True)
	return (cleaned, freed)
# @used-by :func:`_remove_path()`
def _walk_writable_bytes(target: Path) -> int:
	r = 0
	os.chmod(target, stat.S_IRWXU)
	for root, dirs, files in os.walk(target):
		for dn in dirs:
			dp = os.path.join(root, dn)
			if not os.path.islink(dp):
				os.chmod(dp, stat.S_IRWXU)
		for fn in files:
			try:
				r += os.lstat(os.path.join(root, fn)).st_size
			except OSError:
				pass
	return r
# @used-by :func:`_load_state()`
# @used-by :func:`_run_birth_check_and_sweep()`
# @used-by :func:`_seed_existing()`
def _write_state(state_file: Path, state: dict) -> None:
	state_file.write_text(json.dumps(state, ensure_ascii=False, indent='\t', sort_keys=True), encoding='utf-8')
# @used-by skills/df-autonomy/SKILL.md
def main() -> int:
	msg = run_gc()
	print(msg)
	return 0
# @used-by :func:`main()`
# @used-by :meth:`tests.test_gc_once.GcOnceTests.test_01_seed_existing_registers_without_deleting()`
# @used-by :meth:`tests.test_gc_once.GcOnceTests.test_02_new_chat_birth_purges_intermediate_and_preserves_protected()`
# @used-by :meth:`tests.test_gc_once.GcOnceTests.test_03_blocks_followup_older_chat_and_invalid_cwd()`
def run_gc(*, cwd: Path | None=None, argv: list[str] | None=None, wd: Path | None=None) -> str:
	eff_wd = (DEFAULT_WD if None is wd else Path(wd)).resolve()
	eff_cwd = (Path.cwd() if None is cwd else Path(cwd)).resolve()
	eff_args = sys.argv[1:] if None is argv else list(argv)
	if eff_cwd.parent != eff_wd or None is CHAT_DIR_RE.fullmatch(eff_cwd.name):
		r = 'SKIP: invalid_cwd'
	else:
		gc_dir = eff_wd / GC_DIR_NAME
		gc_dir.mkdir(mode=0o755, exist_ok=True)
		with open(gc_dir / LOCK_NAME, 'a+', encoding='utf-8') as lock_fp:
			fcntl.flock(lock_fp.fileno(), fcntl.LOCK_EX)
			r = _execute_locked_gc(eff_wd, eff_cwd, gc_dir / STATE_NAME, '--seed-existing' in eff_args)
	return r
if '__main__' == __name__:
	raise SystemExit(main())
