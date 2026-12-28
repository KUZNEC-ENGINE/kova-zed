# Kova for Zed

Kova, Kova Object Notation (KON), and KUZNEC project support for [Zed](https://zed.dev), maintained by KUZNEC ENGINE.

**This extension follows Kova's release version.** Version 0.3.2 targets the [official Kova v0.3.2 release](https://github.com/kovalang-org/kova/releases/tag/v0.3.2). KON's reference notation remains at version 0.1.0.

## Features

| File | Language | Features |
| --- | --- | --- |
| `.kova` | Kova | Structural Tree-sitter highlighting, outline, bracket pairs, folding and text objects, snippets, run/test gutter buttons, build/check/run/test tasks |
| `.kon` | Kova Object Notation | Typed-tag highlighting, outline, snippets, reference-parser diagnostics and formatting, context-sensitive scene field suggestions and hover |
| `.kuznec` | KUZNEC project | TOML syntax, folding, indentation, KUZNEC icon |

Kova uses the official `kova lsp`: live diagnostics, code actions, format, definition, references, rename, workspace symbols, completion (including import edits), hover and signature help. The optional Python 3.10+ bridge adds inferred local-type inlay hints, semantic highlighting for native symbols and resolved calls, and incoming/outgoing call hierarchy. It forwards standard requests to the compiler unmodified. Call hierarchy covers named functions/methods in available source files. Semantic token classification is intentionally bounded; Tree-sitter remains active for other tokens.

KON uses the **reference parser written in Kova**, not a JSON approximation. It checks unsaved buffers without modifying the source, reports UTF-16 LSP ranges from parser byte offsets, and offers formatting. KUZNEC scene conventions add warnings for duplicate entity IDs and invalid known tuple arity/types. Custom tags and fields remain legal.

## Install

1. Install Zed and [Kova](https://kovalang.org). Use Kova 0.3.2 with this release.
2. Install Python 3.10+ (on PATH) for KON LSP and the additional Kova LSP features.
3. Clone this repository, then use **zed: install dev extension** in Zed and select the cloned directory. Zed builds its Rust WASM component and the pinned Tree-sitter grammars. This is a GitHub release; listing in the Zed extension gallery is a separate submission.
4. Choose **VSCode Icons for Zed (Dark + Kova)** in the icon theme picker for the Kova/KON and KUZNEC icons. Light and other variants are available.
5. The extension downloads the matching official compiler if no compiler override is configured. The KON reference executable is downloaded from the matching GitHub release when `kon` is absent from PATH; alternatively build it locally:

```sh
cd server/kon-reference
kova test --release
kova build --release
```

Add the resulting `kova-out/release` directory to PATH or set the parser override. The Kova build/run/check/test tasks use the `kova` command on PATH, so keep that compiler version aligned.

## Settings

Enable semantic tokens and inlay hints if desired:

```json
{
  "languages": {
    "Kova": {
      "semantic_tokens": "combined",
      "inlay_hints": { "enabled": true }
    }
  }
}
```

To override the compiler or KON executable, set \`lsp.kova-lsp.settings.compiler_path\` or \`lsp.kon-lsp.settings.parser_path\` to an absolute path. Python bridges can also be started explicitly using Zed binary path/arguments.\n\nFor Kova projects that need C dependencies, keep the compiler's C include, library and toolchain environment in the server configuration; see `kova doc cli#editors`. Only open trusted Kova projects: the official server can invoke the C compiler and read local dependencies. All KON validation uses a temporary buffer file; data is not executed.

### Native debugging

Kova's development build is the appropriate starting point for native debugging. For an executable containing source-level debug information, use Zed's LLDB debug adapter with a launch configuration targeting that executable. An example configuration is provided in `examples/debug.json`. On Windows, v0.3.2's tested PE executable had no debug directory/DWARF line table and LLDB could not resolve a source breakpoint. Source-level Kova stepping is compiler/platform dependent; the extension does not claim support for Windows source breakpoints.

## Development

- `grammars/kova`: error-tolerant structural grammar for declarations, receivers, fields, generic types, parameters, blocks and literals; the compiler LSP is the syntax/type authority.
- `grammars/kon`: strict notation grammar.
- `server/kon-reference`: reference KON parser, CLI and tests.
- `server/kova_proxy.py`, `server/kon_lsp.py`: standard LSP services.
- `languages`, `snippets`, `icon_themes`: Zed integration.

Run `cargo build --release --target wasm32-wasip2`, `tree-sitter generate` from each grammar, and `python tests/lsp_smoke.py /path/to/kova /path/to/kon`. Native KON parser tests run with `kova test --release` in `server/kon-reference`.

Use `python scripts/sync_version.py <Kova release version>` to align the manifest, Cargo crate, lockfile and grammar metadata with a new upstream Kova release; verify all tests and refresh the grammar commit pins when changing grammar sources. Release tags are exactly `v<version>`; CI builds and tests the compiler-matched reference parser on Windows, Linux and macOS.

## Credits and licensing

Extension code and KON reference sources are MIT licensed. VSCode Icons theme and icons are derived from [vscode-icons-zed](https://github.com/vscode-icons/vscode-icons-zed) and [vscode-icons](https://github.com/vscode-icons/vscode-icons), with attribution and license texts in `licenses/`. TOML queries are derived from [zed-extensions/toml](https://github.com/zed-extensions/toml); the grammar is pinned to [tree-sitter-toml](https://github.com/tree-sitter/tree-sitter-toml). Kova and KUZNEC logos identify their respective projects.

