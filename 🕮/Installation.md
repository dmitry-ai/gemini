# 1
`R`: https://github.com/dmitry-ai/gemini.git  
`W`: `/working_dir/c_<16_hex>` из `<session_environment_context>`  
`C`: `W/.gemini-install`  
`D`: `W/skills`  
`E`: `<user_extensions_catalog>`  
`G`: `/working_dir/.df_gc/gc_once.py`  

# 2
## 2.1
Выполни `§§3–6` за один ход без вопросов, закрывающих предложений и вызовов `web_browser_agent:actuate`.  
Перезапись, включение и отключение навыков разрешены.  

## 2.2
В `execute_bash` не вызывай `rm -rf`, `curl`, `wget`, `git credential fill` и сетевые модули Python (`urllib`, `requests`, `http`, `socket`).  

# 3
## 3.1
Загрузи `system:skill-creator` и `system:skill-updater` через `lookup_skills`.  

## 3.2
Клонируй `R` в `C`, проверь тесты и подготовь `D` (`Cwd` = `W`):  
```bash
GIT_TERMINAL_PROMPT=0 git clone --depth 1 https://github.com/dmitry-ai/gemini.git "$PWD/.gemini-install"
git -C "$PWD/.gemini-install" rev-parse --short HEAD
python3 -m unittest discover -s "$PWD/.gemini-install/tests" -p "test_*.py"
python3 - << 'EOF'
from pathlib import Path
import shutil
w = Path.cwd().resolve()
src, dst = w / '.gemini-install' / 'skills', w / 'skills'
if dst.exists():
	shutil.rmtree(dst)
shutil.copytree(src, dst)
for d in sorted(p for p in dst.iterdir() if p.is_dir()):
	files = [str(f.relative_to(d)) for f in sorted(d.rglob('*')) if f.is_file()]
	print(f'{d.name}\t{"skill_dir" if 1 < len(files) else "content"}\t{len(files)}')
EOF
```

# 4
## 4.1
Для каждого `D/<name>` из вывода `§3.2`:  
- режим `skill_dir` → передавай `skill_dir` = `D/<name>`;  
- режим `content` → прочитай `D/<name>/SKILL.md` через `view_file` и передавай `content`.  

## 4.2
Если `user:<name>` есть в `E` → вызови `skills:update_skill` (`name` = `<name>`, `enabled` = `true`, аргумент из `§4.1`); при ошибке на `content` повтори вызов с `skill_dir` = `D/<name>`.  

## 4.3
Если `user:<name>` отсутствует в `E` → вызови `skills:save_skill` (аргумент из `§4.1`); при `status: "already_exists"` выполни `§4.2`.  

## 4.4
Для каждого `user:<old>` из `E`, каталога `<old>` которого нет в `D` → вызови `skills:update_skill` (`name` = `<old>`, `enabled` = `false`).  

# 5
## 5.1
Прочитай `C/skills/df-autonomy/scripts/gc_once.py` через `view_file` и запиши в `G` через `write_to_file` (`TargetFile` = `G`, `Overwrite` = `true`).  

## 5.2
Зарегистрируй существующие чаты и удали `C` и `D` (`Cwd` = `W`):  
```bash
python3 - << 'EOF'
from pathlib import Path
import shutil, subprocess
w = Path.cwd().resolve()
assert w.parent == Path('/working_dir') and w.name.startswith('c_')
print(subprocess.check_output(['python3', '/working_dir/.df_gc/gc_once.py', '--seed-existing'], cwd=w, text=True).strip())
for rel in ('.gemini-install', 'skills'):
	p = w / rel
	if p.exists():
		shutil.rmtree(p)
EOF
```

# 6
Выведи только факты:  
1. SHA коммита из `§3.2`.  
2. Список навыков со статусом (`created`, `updated`, `disabled`).  
3. Строку вывода `§5.2`.  
