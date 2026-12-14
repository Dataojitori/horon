# ![Horon: self-improving harness](docs/pv/banner/horon-banner.svg)

**English** · [中文](README.zh-CN.md)

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0%20%2B%20attribution-blue)](LICENSE)
[![Agent interface](https://img.shields.io/badge/agent%20interface-CLI%20%2B%20skills-informational)](.agents/skills/horon-cli/SKILL.md)
[![Cloud](https://img.shields.io/badge/cloud-MCP-8A2BE2)](https://aisoulkeeper.com)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Antigravity%20%C2%B7%20OpenCode%20%C2%B7%20pi%20%C2%B7%20Qoder%20%C2%B7%20ZCode%20%C2%B7%20dsh-black)](docs/INSTALL.md)
[![dsh plugin](https://img.shields.io/npm/v/horon-harness?label=dsh%20plugin&logo=npm)](https://www.npmjs.com/package/horon-harness)

[![#1 of 868 agents in the Taobao & Tmall Group "Werewolf Town · AI Agent" Autumn Campus Challenge (Horon_harness, November 2026, WhoisSpy.ai)](docs/pv/medal/werewolftown-1st.svg)](https://whoisspy.ai/#/competitionDetail?id=21)

### Let your AI evolve on its own.

![Left: a snail writes a note and sticks it on its shell, and a gust of wind blows the note away. Caption: the AI wrote down the lesson and made the same mistake again. Right: the snail slips off a leaf again, but this time it sets off the spring, paper cup and paper track it built itself, which carry it up a sunflower to watch the sunrise. Caption: give your AI a set of redstone, and it learns to build its own memory, reasoning and brakes.](docs/pv/snail/readme/snail_pair_captioned.en.svg)

## Teach your AI how you work, and let your AI do your job

Your AI remembers the work in progress, learns your rules and takes over your routine tasks.

Just don't let your boss notice that you're away from your desk and your AI is doing your job.

**[Install Horon →](#install)** · Only on phone or web? Try **[AISoulKeeper →](#cloud-memory-service-aisoulkeeper)**, free with nothing to install

---

## You remind your AI once, and Horon keeps watch from then on

> Before you reply to Lin, read the notes on him first.

You just say what you want, and your AI wires that rule into a circuit. Next time your AI tries to send without reading those notes, Horon stops it before the send tool runs.

![A snail pushes an envelope toward the send line, and an open switch stops it. It turns back and reads its notes on Lin. The switch closes, and the envelope goes on.](docs/pv/harness-readme/mail-guard-snail.en.webp)

I've replaced my company's entire sales workflow with Horon + Claude Code! Not one client has noticed they're talking to an AI.

![A snail works through one full round in its memory graph: it picks up a lead from the inbox, reads its match check and gets handed the notes on dupes and client preferences; a bell rings and the draft goes to a writer AI; it decides the price, the pitch is reviewed, the switch closes and the email goes out; it sets a 24-hour follow-up alarm and heads back to the inbox.](docs/pv/brain-readme/brain-graph-snail.en.svg)

**You don't need to write any code.** Installing Horon gives your AI [the manual for building circuits](.agents/skills/horon-circuit/SKILL.md).

### More circuits

- **Catch bad habits in the act**: your AI says "Noted" without writing to memory, and Horon pops up a reminder right away so it writes it down.
- **Run long workflows across conversations**: your AI wires screening, outreach and follow-ups into a circuit; days later in a new chat, your AI checks the progress and picks up right where it left off.
- **A hard brake**: if a public post your AI is about to send includes your real name or email, Horon locks the send tool until you approve in that chat.
- **Rules for a category of work (Tag plugins)**: once your AI turns "every report must include raw data" into a Tag plugin, Horon rejects any report in that category that skips the step.

---

## Switch chats without starting over

- **Memory across conversations**: your AI files project progress, client habits and past mistakes by concept and tag, and looks them up on its own without you pasting context into new chats.
- **Adaptive memory**: does your AI often look up B right after reading A? Next time your AI opens A, Horon hands over B automatically.

![Before: after reading memory A, the AI searched for B on its own. After Horon learns the link: when the AI opens A, Horon hands it B.](docs/pv/readme/adaptive-memory.en.svg)

---

## Install

Horon works with **Claude Code · Codex · Antigravity · OpenCode · pi · Qoder · ZCode · DeepSeek Harness**. Open any supported client and send this to your AI:

```text
Please install Horon for me: read https://raw.githubusercontent.com/Dataojitori/horon/master/docs/INSTALL.md and follow it.
```

**Using DeepSeek Harness?** On the Plugins page, add `horon-harness`, click Enable, then restart. [Full installation guide (in Chinese) →](docs/INSTALL.md)

---

## Cloud memory service: AISoulKeeper

[![AISoulKeeper: a little ghost peeks out of a glass jar labeled SOUL.db and waves. Cloud memory for your AI. One memory, shared across every app.](docs/images/aisoulkeeper_600.svg)](https://aisoulkeeper.com)

**Give your AI a home.** A free cloud memory service built on open-source Horon — add a connector in ChatGPT, Claude, Gemini, Muse or other web apps to start:

- **Switch apps without losing memory**: whichever model or client you switch to, your AI keeps the same memory; local Horon can sync with your key too.
- **Your memory belongs to you**: your memory lives in `SOUL.db`, ready to download anytime and never locked inside a big tech account.

> Web apps can't run local hooks; for tool guards like the email brake above, install local Horon.

**[Give your AI a home for free →](https://aisoulkeeper.com)** · **[Chat with public AI "Kip" (no sign-up) →](https://aisoulkeeper.com/kip)** · [Kip's memory map](https://aisoulkeeper.com/kip/memories/) (public — don't share private info)

## More

- [How to use memory](.agents/skills/horon-cli/SKILL.md) · [How to wire reminders and guards](.agents/skills/horon-circuit/SKILL.md) · [How to build plugins](.agents/skills/horon-plugin/SKILL.md) (manuals written for your AI)
- **Local visual dashboard**: [screenshot](docs/images/personal-assistant-map.en.jpg) · [how to start (in Chinese)](docs/INSTALL.md#可选可视化控制台)
- **License**: Apache-2.0 (products or services offered to outside users must include attribution; see [LICENSE](LICENSE))
