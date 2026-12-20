# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Extract install_workspace CLI and make 🕮/Installation.md executable from a single URL": https://github.com/dmitry-ai/gemini/issues/6
# 2026-12-20 "Exclude bytecode from staged skill_dir packages and split clone/prepare commands against PolicyEngine blocks": https://github.com/dmitry-ai/gemini/issues/7
# 2026-12-20 "Rename url-sanitizer-guard skill to df-url and support in-place skill renames during installation": https://github.com/dmitry-ai/gemini/issues/8
from __future__ import annotations
from pathlib import Path
import argparse
import importlib.util
import re
import shutil
import subprocess
import sys
CHAT_DIR_RE = re.compile('^c_[0-9a-f]{16}$')
CLONE_DIR_NAME = '.gemini-install'
DEFAULT_WD = Path('/working_dir')
IGNORE_PATTERNS = ('__pycache__', '*.pyc', '*.pyo')
SKILL_RENAMES = {'df-url': 'url-sanitizer-guard'}
# @used-by :func:`run_install()`
def _finalize_workspace(eff_wd: Path, eff_w: Path) -> list[str]:
	gc_path = eff_wd / '.df_gc' / 'gc_once.py'
	if not gc_path.is_file():
		raise FileNotFoundError(f'Missing {gc_path}')
	gc_mod = _load_module('gc_once_deployed', gc_path)
	seed_msg = gc_mod.run_gc(cwd=eff_w, argv=['--seed-existing'], wd=eff_wd)
	for rel in (CLONE_DIR_NAME, 'skills'):
		target = eff_w / rel
		if target.exists():
			shutil.rmtree(target)
	return [seed_msg]
# @used-by :func:`_finalize_workspace()`
def _load_module(name: str, path: Path):
	spec = importlib.util.spec_from_file_location(name, path)
	if None is spec or None is spec.loader:
		raise RuntimeError(f'Cannot load {path}')
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod
# @used-by :func:`main()`
def _parse_args(argv: list[str] | None=None) -> argparse.Namespace:
	p = argparse.ArgumentParser()
	g = p.add_mutually_exclusive_group(required=True)
	g.add_argument('--finalize', action='store_true')
	g.add_argument('--prepare', action='store_true')
	p.add_argument('--wd', default=str(DEFAULT_WD))
	p.add_argument('--workspace', default=None)
	return p.parse_args(argv)
# @used-by :func:`run_install()`
def _prepare_workspace(eff_w: Path) -> list[str]:
	clone_dir = eff_w / CLONE_DIR_NAME
	_verify_repo_tests(clone_dir)
	dst = eff_w / 'skills'
	if dst.exists():
		shutil.rmtree(dst)
	shutil.copytree(clone_dir / 'skills', dst, ignore=shutil.ignore_patterns(*IGNORE_PATTERNS))
	lines = [f'COMMIT\t{_read_short_sha(clone_dir)}']
	for sdir in sorted((p for p in dst.iterdir() if p.is_dir())):
		files = [f for f in sorted(sdir.rglob('*')) if f.is_file()]
		mode = 'skill_dir' if 1 < len(files) else 'content'
		path = sdir if 'skill_dir' == mode else sdir / 'SKILL.md'
		legacy = SKILL_RENAMES.get(sdir.name, '-')
		lines.append(f'SKILL\t{sdir.name}\t{mode}\t{path}\t{legacy}')
	lines.append(f'GC_SOURCE\t{clone_dir / "skills" / "df-autonomy" / "scripts" / "gc_once.py"}')
	return lines
# @used-by :func:`_prepare_workspace()`
def _read_short_sha(clone_dir: Path) -> str:
	r = 'unknown'
	if (clone_dir / '.git').exists():
		proc = subprocess.run(['git', '-C', str(clone_dir), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True, check=False)
		if 0 == proc.returncode and proc.stdout.strip():
			r = proc.stdout.strip()
	return r
# @used-by :func:`_prepare_workspace()`
def _verify_repo_tests(clone_dir: Path) -> None:
	tests_dir = clone_dir / 'tests'
	proc = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', str(tests_dir), '-p', 'test_*.py'], capture_output=True, text=True, check=False)
	if 0 != proc.returncode:
		raise RuntimeError(f'Unit tests failed:\n{proc.stderr}')
# @used-by 🕮/Installation.md
def main(argv: list[str] | None=None) -> int:
	args = _parse_args(argv)
	w_arg = Path.cwd() if None is args.workspace else Path(args.workspace)
	for line in run_install(finalize=bool(args.finalize), wd=Path(args.wd), workspace=w_arg):
		print(line)
	return 0
# @used-by :func:`main()`
# @used-by :meth:`tests.test_install_workspace.InstallWorkspaceTests.test_01_prepare_and_finalize_roundtrip()`
# @used-by :meth:`tests.test_install_workspace.InstallWorkspaceTests.test_02_rejects_invalid_workspace_and_missing_gc()`
def run_install(*, finalize: bool, wd: Path | None=None, workspace: Path | None=None) -> list[str]:
	eff_wd = (DEFAULT_WD if None is wd else Path(wd)).resolve()
	eff_w = (Path.cwd() if None is workspace else Path(workspace)).resolve()
	if eff_w.parent != eff_wd or None is CHAT_DIR_RE.fullmatch(eff_w.name):
		raise ValueError(f'Invalid workspace path: {eff_w}')
	return _finalize_workspace(eff_wd, eff_w) if finalize else _prepare_workspace(eff_w)
if '__main__' == __name__:
	raise SystemExit(main())
