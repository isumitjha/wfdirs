# Changelog

Notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0]

### Added

- A GitHub Action that runs `wfdirs check` and shows each problem as an annotation on its file and line. It installs nothing, uses no other action and needs no token.
- `wfdirs check --github` prints problems and warnings as GitHub annotations.
- Include files: a line `# wfdirs: include FILE` inserts the lines of `.github/workflows-include/FILE` below it, at its indentation, so that workflows can share steps, jobs or settings. References in them are rewritten, and `check` reports every workflow that includes a changed file as out of date.
- `build` writes `.github/workflows/.gitattributes`, which marks the generated workflows as `linguist-generated`, so that GitHub collapses them in pull request diffs. `mark_generated = false` in `wfdirs.toml` turns it off; a `.gitattributes` there that wfdirs did not write is left alone with a warning. After upgrading, run `wfdirs build` once to add the file, or `check` reports it as missing.

## [0.1.0]

### Added

- `wfdirs build` compiles every workflow in `.github/workflows-src`, in folders nested as deep as you like, into `.github/workflows`: `deploy/api.yml` becomes `deploy--api.yml`. Each generated file is its source byte for byte, line endings and byte order mark included, under a two-line header that names the source and records a hash.
- Calls to reusable workflows in the same repository (`uses: ./.github/workflows-src/…`) are rewritten to the generated names, keeping quotes and comments. A reference to a missing source, with `..`, or with `@ref`, and a `./.github/workflows/…` reference to a file that does not exist, are errors. References to other repositories, actions and Docker images are left alone.
- YAML is read line by line, never reformatted. The text of block scalars and of quoted or plain values over several lines is never rewritten; a reference that wfdirs cannot read gets a warning. Files with line breaks other than `\n` and `\r\n` are refused.
- `wfdirs check` changes nothing and exits with 1 when a generated file is missing, out of date, edited by hand or left without a source, when two sources compile to one file (also to names that differ only in case or accent encoding), when a source would replace a hand-written workflow, or when a reference cannot be resolved.
- `build` removes generated files whose source is gone, never touches files it did not generate, and writes nothing while any source has a problem or while a generated file has hand edits, unless `--force` is given. Files are replaced in one step.
- `wfdirs adopt` shows how it would move the hand-written workflows in `.github/workflows` into folders by the first word of their names, and with `--write` moves them, rewrites the calls between them and builds.
- The separator is set in `.github/workflows-src/wfdirs.toml`.
- A pre-commit hook, `wfdirs-check`, that runs `wfdirs check`.
- Symbolic links are never followed: links in `.github/workflows-src`, linked `.github` folders and a link where a generated file would go are errors.
- Exit codes for scripts: 0 when everything is up to date or written, 1 when `check` finds a problem, 2 on errors.
