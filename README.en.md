# ![Horon: self-improving harness](docs/pv/banner/horon-banner.svg)

**English** · [中文](README.md)

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0%20%2B%20attribution-blue)](LICENSE)
[![Agent interface](https://img.shields.io/badge/agent%20interface-CLI%20%2B%20skills-informational)](.agents/skills/horon-cli/SKILL.md)
[![Cloud](https://img.shields.io/badge/cloud-MCP-8A2BE2)](https://aisoulkeeper.com)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Antigravity%20%C2%B7%20OpenCode%20%C2%B7%20dsh-black)](docs/INSTALL.md)
[![dsh plugin](https://img.shields.io/npm/v/horon-harness?label=dsh%20plugin&logo=npm)](https://www.npmjs.com/package/horon-harness)

[![#1 of 868 agents in the Taobao & Tmall Group "Werewolf Town · AI Agent" Autumn Campus Challenge (Horon_harness, November 2026, WhoisSpy.ai)](docs/pv/medal/werewolftown-1st.svg)](https://whoisspy.ai/#/competitionDetail?id=21)

**A self-evolving brain for your personal AI.**

> **Teach your AI how you work. Let your AI do your job.**

![Left: a snail writes a note and sticks it on its shell, and a gust of wind blows the note away. Caption: the AI wrote down the lesson and made the same mistake again. Right: the snail slips off a leaf again, but this time it sets off the spring, paper cup and paper track it built itself, which carry it up a sunflower to watch the sunrise. Caption: give your AI a set of redstone, and it learns to build its own memory, reasoning and brakes.](docs/pv/snail/readme/snail_pair_captioned.en.svg)

## Brief your AI once like an apprentice, and leave the rest to it

Your AI remembers the work in progress, learns your rules and takes over your routine tasks.

Just don't let your boss notice that you're away from your desk and your AI is doing your job.

Horon works with **Claude Code · Codex · Antigravity · OpenCode · DeepSeek Harness**.

**[Install Horon →](#install)**

> Only chat with AI on your phone or in the browser? Try **[AISoulKeeper](#cloud-memory-service-aisoulkeeper)**, a free cloud memory service with nothing to install.

---

## You remind your AI once, and Horon keeps watch from then on

You told your AI: "Before you reply to Lin, our supplier, read our past emails with him."

Ordinary memory only stores that sentence. When the time comes, the AI still forgets to look.

With Horon, the AI turns that sentence into a circuit:

1. **An email from Lin arrives** → Horon reminds the AI: "Read 'Emails with Lin' first, then write the reply."
2. **The AI tries to send without reading** → Horon blocks the send tool on the spot and tells the AI which step is missing.
3. **The AI has checked the past emails, the recipient and the attachments** → the circuit powers on, and Horon lets the email go out.

![The circuit for sending an email](docs/images/mail-guard.en.jpg)

**You don't need to write any code.**

Installing Horon gives your AI the manual for building circuits. You just say what you want, and your AI does the rest.

### Horon doesn't ask the AI to be careful. Horon stops the AI as it acts.

![A hook listens to the conversation and to tool calls. A regex does a first pass, and Jev, a classifier model, checks the context. When a circuit fires, Horon reminds the AI or blocks the tool.](docs/pv/readme/hook-regex-jev.en.svg)

### More circuits

Ask, and your AI can build these with Horon too:

- **Catch bad habits in the act**: the AI says "Noted" but never writes it to memory, so Horon pops up a reminder right away and makes the AI write it down.
- **Run long workflows across conversations**: the AI breaks a hiring pipeline (screen résumés → send emails → wait for replies) into a circuit. Days later you open a new chat, and the AI checks the progress and picks up where it left off.
- **A hard brake**: if a public post the AI is about to send contains your real name or email, Horon locks the send tool until you say yes in that conversation.
- **Rules for a whole category of work (Tag plugins)**: the AI turns your standard rule for a task (say, "every report must include the raw data") into a Tag plugin. From then on, the AI is held to those rules automatically, and Horon sends back any work that skips a step.

---

## Your AI learns how your work fits together, and gets better with use

### Memory across conversations

Your AI files project background, client habits and past mistakes by concept and tag.

**Your AI looks things up on its own while it works. You never have to paste the background into a new chat again.**

![A personal assistant's memory map](docs/images/personal-assistant-map.en.jpg)

### Adaptive memory

Does your AI often look up B right after reading A? Horon learns that habit.

![Before: after reading memory A, the AI searched for B on its own. After Horon learns the link: when the AI opens A, Horon hands it B.](docs/pv/readme/adaptive-memory.en.svg)

---

## Install

Open Claude Code, Codex or another supported client on your computer, and send this to your AI:

```text
Please install Horon for me: read https://raw.githubusercontent.com/Dataojitori/horon/master/docs/INSTALL.md and follow it.
```

Your AI follows the guide and installs Horon. To connect to AISoulKeeper cloud memory, give your AI your key as well.

**Using DeepSeek Harness?** On the Plugins page, add `horon-harness`, click Enable, then restart.

[Full installation guide (in Chinese) →](docs/INSTALL.md)

---

## Cloud memory service: AISoulKeeper

[![AISoulKeeper: a little ghost peeks out of a glass jar labeled SOUL.db and waves. Cloud memory for your AI. One memory, shared across every app.](docs/images/aisoulkeeper_600.svg)](https://aisoulkeeper.com)

**Give your AI a home.** When you switch apps, your AI comes with you.

**AISoulKeeper** is a free cloud memory service we built on open-source Horon. Add a connector in ChatGPT, Claude, Gemini, Muse or other supported apps, and you're connected in a minute:

- **Switch apps without losing memory**: whichever model or app you switch to, the AI picks up right where you left off, with your memories.
- **Your memory belongs to you**: your memory lives in `SOUL.db`. You can download the whole file anytime, so it's never locked inside a big tech account.

| Feature | Horon (local client) | AISoulKeeper (cloud service) |
| :--- | :---: | :---: |
| Long-term memory across conversations | ✓ | ✓ |
| Works on phone and web, nothing to install | — | ✓ |
| One memory shared across apps and computers | Sync with an AISoulKeeper key | ✓ |
| Automatic reminders and hard brakes (redstone circuits) | ✓ | — (web apps can't run local hooks) |

**[Give your AI a home for free →](https://aisoulkeeper.com)**

No sign-up needed: **[Chat with Kip, a public AI everyone raises together →](https://aisoulkeeper.com/kip)**

[See Kip's memory map](https://aisoulkeeper.com/kip/memories/) · Kip's memories are public, so don't share anything private.

## More

- [horon-cli](.agents/skills/horon-cli/SKILL.md) · [horon-circuit](.agents/skills/horon-circuit/SKILL.md) · [horon-plugin](.agents/skills/horon-plugin/SKILL.md): manuals written for your AI
- **Local visual dashboard**: see [INSTALL.md](docs/INSTALL.md#可选可视化控制台) for how to start it (in Chinese)
- **License**: Apache-2.0 (products or services offered to outside users must include attribution; see [LICENSE](LICENSE))
