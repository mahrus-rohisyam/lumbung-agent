# Third-party skills and plugins

These come from their own upstream, not copied into Lumbung. They ship CLIs, binaries and hooks, so a copy here would drift. This file records what is installed, at which pin, how, and what had to be patched or switched off. Each one also has a `REGISTRY.md` row so the guard and other sessions know it exists.

Rules:

- Vet before installing or bumping (`dependency-check` / `dependency-auditor`). Record the vetted version in the **Pin** column.
- Pin every install to the commit in the table. Upstream install commands (`/plugin marketplace add owner/repo`, `npx skills add`, `npx …@latest`) track the default branch or the newest release, so don't use them. Don't turn on marketplace auto-update.
- Pins were vetted on 2026-12-01 with a 14-day minimum release age. OSV showed no known vulnerabilities for any of them.

## Summary

| Name | Use it for | Pin | Needs |
|---|---|---|---|
| impeccable | Design vocabulary, critique and anti-pattern detection for UI | 4.9.2, `bba37e8`; engine 0.1.25 | nothing extra (engine is a binary) |
| hallmark | Themed web page builds and redesigns (50 themes) with a slop linter | 2.0.0, `04977e1` (no tags) | Node 18+; puppeteer-core + Chrome for `--render` checks |
| hyperframes | HTML to MP4 video, built for agents | 0.9.58, `725d13b` | Node 22.19+, FFmpeg, headless Chrome |
| modern-web-guidance | Chrome team's guides on current web platform APIs, searched locally | 1.0.1, `64a6d70` | Node 22+ |
| earshot | Sound effects, listening checks and soundtracks; CLI + MCP | v0.4.1, `4ac3d2a` | Python 3.10+, ffmpeg; 1.1 GB of models |

Speech is not on this list: `voice-tts` in this kit covers voice (Gemini TTS). earshot covers non-speech sound.

Impeccable and hallmark overlap. Both are installed so you can render the same brief two ways and compare. When only one design direction is wanted, say which skill to use.

## Install on a machine

### 1. Environment

Set these for the user (Linux: `~/.profile`; Windows: user environment variables) and in `~/.claude/settings.json` under `env`:

```bash
DO_NOT_TRACK=1                    # impeccable
DISABLE_TELEMETRY=1               # modern-web-guidance (it ignores DO_NOT_TRACK)
HYPERFRAMES_NO_TELEMETRY=1
IMPECCABLE_LIVE_COPY_AGENT=chat   # stops live-mode Apply from spawning a permission-bypassing agent
EARSHOT_OFFLINE=1                 # after the models are fetched once
IMPECCABLE_BIN=<path to the verified engine, see impeccable below>
```

### 2. Pinned checkouts

Check each repo out at its pinned commit into `~/.local/share/agent-plugins/<name>`:

```bash
fetch() { mkdir -p "$1" && git -C "$1" init -q && git -C "$1" remote add origin "$2" \
  && git -C "$1" fetch -q --depth 1 origin "$3" && git -C "$1" checkout -q FETCH_HEAD; }
fetch impeccable          https://github.com/pbakaus/impeccable                bba37e8ff05a099ae8f72db929453b31c82bef20
fetch hallmark            https://github.com/Nutlope/hallmark                  04977e15f3dfd6ee4b74c887dac3eb52665d6c92
fetch hyperframes         https://github.com/heygen-com/hyperframes            725d13bb1d25e99c4b4f007f40bd213aff08f80a
fetch modern-web-guidance https://github.com/GoogleChrome/modern-web-guidance  64a6d708f5a43f2cd3fde5d4d7db3905ba1bdf65
fetch earshot             https://github.com/Leonxlnx/earshot                  4ac3d2ac2b151e1c23376f9ce7f3047a17050013
```

Then apply the patches in each tool's section below before installing.

### 3. Plugins

Claude Code reads a local marketplace in place, so patches to the checkout apply:

```bash
cd ~/.local/share/agent-plugins
for n in impeccable hallmark hyperframes modern-web-guidance; do claude plugin marketplace add ./$n; done
claude plugin install impeccable@impeccable
claude plugin install hallmark@hallmark
claude plugin install hyperframes@hyperframes
claude plugin install modern-web-guidance@googlechrome
```

Antigravity copies the plugin into `~/.gemini/config/plugins/` and converts Claude-format plugins on install. Patch first, and re-install after any later patch:

```bash
agy plugin install ./impeccable/plugin
agy plugin install ./hallmark
agy plugin install ./hyperframes
agy plugin install ./modern-web-guidance
```

## impeccable

- Source: https://github.com/pbakaus/impeccable (Apache-2.0)
- Engine: every skill verb and hook runs a closed engine binary. At this pin the launcher asks for engine 0.1.25 but `engine-checksums.txt` only lists 0.1.24, so it refuses both the download and any cached copy. Get 0.1.25 from npm instead, which checks the registry's integrity hash: `npm pack @impeccable/cli-linux-x64@0.1.25` (or `-win32-x64`), check that `sha512` matches `npm view … dist.integrity`, put `package/bin/impeccable` at `~/.impeccable/bin/0.1.25/impeccable`, and set `IMPECCABLE_BIN` to it.
- Antigravity may not see `IMPECCABLE_BIN`. Also copy the binary to `~/.gemini/config/plugins/impeccable/skills/impeccable/scripts/bin/linux-x64/impeccable`. The launcher accepts a sibling binary whose version matches `VERSION`.
- Telemetry: on by default. `DO_NOT_TRACK=1` turns it off. Each new design still fetches visual directions from impeccable.style.
- Hooks: SessionStart, PostToolUse (Edit|Write) and Stop run the engine, even when you deny the model's own commands.
- **Live mode "Apply"** runs `claude --permission-mode bypassPermissions` or `codex --dangerously-bypass-approvals-and-sandbox` when no chat session is polling. Keep `IMPECCABLE_LIVE_COPY_AGENT=chat`.

## hallmark

- Source: https://github.com/Nutlope/hallmark (MIT)
- No patches. No telemetry and no binaries found. Young repo (created 2026-04) with no release tags, so the pin is a commit SHA.
- Optional: puppeteer-core at an exact version for `--render` checks. Image generation calls api.together.xyz only if `TOGETHER_API_KEY` is set; leave it unset.

## hyperframes

- Source: https://github.com/heygen-com/hyperframes (Apache-2.0)
- The skills call `npx hyperframes` hundreds of times, and `npx` fetches the newest release unless the CLI is installed. Install the pinned CLI globally, skipping install scripts, then run esbuild's postinstall by hand (the only one it needs):

  ```bash
  npm i -g --ignore-scripts hyperframes@0.9.58
  (cd "$(npm root -g)/hyperframes/node_modules/esbuild" && node install.js)
  ```

- Patch: replace `hyperframes@latest` with `hyperframes@0.9.58` in the checkout's `.md` and `.json` files.
- Telemetry: on by default (PostHog, includes your HeyGen email once signed in). `HYPERFRAMES_NO_TELEMETRY=1`.
- Runtime downloads: Chrome for Testing (no checksum check seen) and ML models (pinned with sha256). Don't let agents run `hyperframes update --yes` or `upgrade`, which the skill suggests.
- Overlaps with the Remotion setup in the marketing workspace. Pick per project and don't mix the two in one video.

## modern-web-guidance

- Source: https://github.com/GoogleChrome/modern-web-guidance (code Apache-2.0, guides CC-BY-4.0)
- The skill tells the agent to run `npx -y modern-web-guidance@latest` on every call (212 places). Install the pinned CLI with `npm i -g --ignore-scripts modern-web-guidance@1.0.1`, and patch the checkout: replace `modern-web-guidance@latest` with `modern-web-guidance@1.0.1`. The `@latest` strings left afterwards are CDN examples inside the guides, not tool calls.
- Telemetry: on by default (Google Clearcut, through a detached child process). Only `DISABLE_TELEMETRY=1` turns it off.

## earshot

- Source: https://github.com/Leonxlnx/earshot (MIT; bundled sounds are public domain / CC0)
- v0.4.1 has no Claude plugin (that came in v1.0.0), so it goes in as a tool, an MCP server and two skills (`earshot`, `real-sound`).
- **Don't run `pip install earshot`**: that PyPI name is pykeio's voice-activity library. Install from git into its own venv:

  ```bash
  python3 -m venv ~/.local/share/earshot-venv
  ~/.local/share/earshot-venv/bin/pip install "earshot[mcp] @ git+https://github.com/Leonxlnx/earshot@4ac3d2ac2b151e1c23376f9ce7f3047a17050013"
  ln -s ~/.local/share/earshot-venv/bin/earshot ~/.local/bin/earshot
  env -u EARSHOT_OFFLINE earshot doctor --fetch   # 1.1 GB of models, pinned revisions, once
  ```

- The venv pulls torch with CUDA (about 4 GB of `nvidia` and `triton`) even on a CPU-only machine. On a machine without a GPU, install the CPU build of torch first to save the space.
- Claude Code: `claude mcp add earshot --scope user -e EARSHOT_THREADS=3 -e EARSHOT_OFFLINE=1 -- ~/.local/share/earshot-venv/bin/earshot mcp`, and symlink `skills/earshot` and `skills/real-sound` from the checkout into `~/.claude/skills/`.
- Antigravity: add the same command as an `earshot` entry in `~/.gemini/config/mcp_config.json`. For the skills, make a folder with `skills/` copied from the checkout plus `.claude-plugin/plugin.json` (`{"name": "earshot", "version": "0.4.1"}`), then `agy plugin install` it.
- `earshot llm` sends audio to Gemini if `GEMINI_API_KEY` or `GOOGLE_API_KEY` is set. Keep both out of the earshot MCP environment.
- No telemetry found. Young, single-author repo (created 2026-10).

## Update

Re-vet the new version, move the checkout to the new commit, re-apply the patches, then `claude plugin marketplace update <name>` and `agy plugin install` again. Update the **Pin** column in the same change.
