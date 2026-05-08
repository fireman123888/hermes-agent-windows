<p align="center">
  <img src="assets/banner.png" alt="Hermes Agent" width="100%">
</p>

# Hermes Agent — Windows Compatible Fork

<p align="center">
  <a href="https://hermes-agent.nousresearch.com/docs/"><img src="https://img.shields.io/badge/Docs-hermes--agent.nousresearch.com-FFD700?style=for-the-badge" alt="Documentation"></a>
  <a href="https://discord.gg/NousResearch"><img src="https://img.shields.io/badge/Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Discord"></a>
  <a href="https://github.com/NousResearch/hermes-agent/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License: MIT"></a>
  <a href="https://nousresearch.com"><img src="https://img.shields.io/badge/Built%20by-Nous%20Research-blueviolet?style=for-the-badge" alt="Built by Nous Research"></a>
</p>

**Windows-compatible fork of [Hermes Agent](https://github.com/NousResearch/hermes-agent) by [Nous Research](https://nousresearch.com).** All upstream features + native Windows support (no WSL2 required).

### Windows Fixes Included

| Category | Fixes |
|----------|-------|
| **Terminal** | `_safe_pt_print()` wrapper for NoConsoleScreenBufferError, symlink fallback |
| **Networking** | MSG_DONTWAIT compatibility, socket flag guards |
| **Filesystem** | Windows ACL/DACL permissions, secure file permissions via `_copy2` |
| **Security** | 6× `shell=True` → list-based subprocess calls, API key masking (last-4 only), transcription injection fix, tirith world-executable fix, TTS fd leak fix |
| **Bugs** | Empty LIKE search guard, compression persistence cursor clamp, duplicate code removal |
| **Tests** | 9 test files fixed with `db.close()` for Windows file handle semantics |

---

## Quick Install

```bash
git clone https://github.com/fireman123888/hermes-agent-windows.git
cd hermes-agent-windows
pip install -e ".[all]"
hermes
```

---

## What is Hermes Agent?

**The self-improving AI agent with a built-in learning loop** — it creates skills from experience, improves them during use, nudges itself to persist knowledge, searches its own past conversations, and builds a deepening model of who you are across sessions.

Use any model — [Nous Portal](https://portal.nousresearch.com), [OpenRouter](https://openrouter.ai), [NVIDIA NIM](https://build.nvidia.com), [Xiaomi MiMo](https://platform.xiaomimimo.com), [z.ai/GLM](https://z.ai), [Kimi/Moonshot](https://platform.moonshot.ai), [MiniMax](https://www.minimax.io), [Hugging Face](https://huggingface.co), OpenAI, or your own endpoint.

| Feature | Description |
|---------|-------------|
| **Terminal TUI** | Multiline editing, slash-command autocomplete, conversation history, interrupt-and-redirect |
| **Messaging** | Telegram, Discord, Slack, WhatsApp, Signal, CLI — single gateway process |
| **Learning loop** | Auto skill creation, self-improving skills, FTS5 session search, Honcho user modeling |
| **Cron scheduler** | Natural language scheduled tasks with platform delivery |
| **Subagents** | Isolated parallel workstreams, Python→RPC tool scripts |
| **7 backends** | Local, Docker, SSH, Singularity, Modal, Daytona, Vercel Sandbox |
| **Research** | Batch trajectory generation, Atropos RL, trajectory compression |

---

## Commands

```bash
hermes              # Start chatting
hermes model        # Choose provider and model
hermes tools        # Configure tools
hermes gateway      # Start messaging gateway
hermes setup        # Full setup wizard
hermes update       # Update to latest
hermes doctor       # Diagnose issues
```

📖 **[Full documentation →](https://hermes-agent.nousresearch.com/docs/)**

---

## Upstream

This fork tracks [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) with Windows compatibility patches applied. All credit for the agent itself goes to the Nous Research team.

---

## License

MIT — see [LICENSE](LICENSE).

Built by [Nous Research](https://nousresearch.com).
