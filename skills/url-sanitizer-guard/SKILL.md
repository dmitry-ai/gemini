---
name: url-sanitizer-guard
description: Prevents Gemini Web post-processor URL-sanitizer from mangling filenames, dotted identifiers, and unverified links into invalid URL tokens or Google Search wrappers. Use whenever formatting chat responses that mention filenames with extensions (.py, .md, .rs, .sh, .lk, .io, .json), dotted class or module attributes (Class.method, module.attr), or URLs and GitHub links obtained via git clone, bash, or uploaded files rather than google:search or google:browse.
---
# url-sanitizer-guard

Protects Markdown responses in Gemini Web from post-processing corruption where ungrounded links are rewritten to Google Search URLs and dotted tokens (`Foo.py`, `388.md`, `Model.build`, `msvcrt.LK`) are stripped as invalid domain names into `[invalid URL]`.

## When to Use

- Writing any chat response that references code files, reports, scripts, or configuration filenames with extensions.
- Referencing GitHub repository files, commits, tags, or issues inspected via `git clone`, `execute_bash`, or user-uploaded files.
- Naming dotted class methods, module attributes, or C/Python constants in prose, headings, lists, or Markdown tables.

## Steps

1. Guard Markdown hyperlinks: never emit `[label](https://...)` for any URL (including GitHub `blob` or `issues` URLs) unless that exact URL was returned by `google:search` or opened via `google:browse` in the current conversation. When a source was read via `git clone`, `execute_bash`, or uploaded files, either open the exact URL with `google:browse` first or place full URLs and file paths strictly inside multi-line fenced `text` code blocks (` ```text `).
2. Eliminate bare dotted tokens outside multi-line code fences: never write `<name>.<ext>` or `<ident>.<attr>` without underscores in prose, headings, list items, table cells, or inline backticks (for example `Foo.py`, `388.md`, `module.rs`, `script.sh`, `msvcrt.LK`, `Graph.build`, `harness.py`), because the Gemini Web post-processor parses TLD-like suffixes (`.py`, `.md`, `.lk`, `.rs`, `.sh`, `.io`, `.build`, `.run`) as unverified URLs and replaces them with `[invalid URL]`.
3. Format prose references safely: in normal text, tables, headings, and UI component props/bodies, refer to artifacts by role and bare identifier without a dot-extension or dot-method (for example: `отчёт 388`, `ответ 4`, `класс DfAnalysisValidator (строки 56-58)`, `класс Model (метод build_repo_index)`).
4. Group exact paths and URLs in multi-line fenced blocks: place exact filenames with extensions, dotted symbol paths, and unbrowsed URLs inside multi-line ` ```text ` blocks where the URL-sanitizer does not rewrite tokens.

## Gotchas

- Inline single-backtick code spans (like `` `Foo.py` `` or `` `388.md` ``) do NOT protect against the Gemini Web URL-sanitizer; only multi-line fenced code blocks (` ```text `) prevent `[invalid URL]` replacement.
- ICANN gTLDs include method-like words such as `.build`, `.run`, `.check`, `.dev`, `.app`, and `.io`, as well as country TLDs `.py`, `.md`, `.rs`, `.sh`, and `.lk`. Avoid all `<word>.<word>` patterns without underscores outside multi-line fenced blocks.
- Check LMDX component attributes (`title`, `subtitle`, `label`, `query`, `message`) as well: never place `<name>.<ext>` or `<Class>.<method>` inside component props or body prose.
