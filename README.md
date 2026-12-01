# ![Horon: self-improving harness](docs/pv/banner/horon-banner.svg)

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0%20%2B%20attribution-blue)](LICENSE)
[![Agent interface](https://img.shields.io/badge/agent%20interface-CLI%20%2B%20skills-informational)](.agents/skills/horon-cli/SKILL.md)
[![Cloud](https://img.shields.io/badge/cloud-MCP-8A2BE2)](https://aisoulkeeper.com)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Antigravity%20%C2%B7%20OpenCode%20%C2%B7%20dsh-black)](docs/INSTALL.md)
[![dsh plugin](https://img.shields.io/npm/v/horon-harness?label=dsh%20plugin&logo=npm)](https://www.npmjs.com/package/horon-harness)

<a href="https://whoisspy.ai/#/competitionDetail?id=21"><img src="docs/pv/medal/werewolftown-1st.svg" width="240" alt="淘天集团「狼人镇·AI Agent」秋季校园挑战赛 868 个 Agent 中第 1 名（Horon_harness，2026 年 11 月，WhoisSpy.ai）"></a>

**Executable memory for personal AI agents.**

> **让 AI 把吃过的亏，搭成会拦住自己的红石电路。**

![左：蜗牛写下纸条贴在壳上，一阵风就把纸条吹走了；配字：AI 记下了教训，下次照样犯。右：蜗牛又从叶子上踩空，却触发了自己搭的弹簧、纸杯和纸轨道，一路被送上向日葵看日出；配字：给 AI 一套红石：让它自己学会拼装记忆、思路和刹车。](docs/pv/snail/readme/snail_pair_captioned.svg)

## 让 AI 替你上班，而且不捅篓子

你的 AI 会记住手头的工作，学会你的规矩，接管你的日常任务。

小心别让老板发现你不在工位，是 AI 在替你上班。

支持 **Claude Code · Codex · Antigravity · OpenCode · DeepSeek Harness**。

**[立即安装 Horon →](#安装)**

> 只用手机或网页端跟 AI 聊天？试试免安装的免费云端记忆服务 **[AISoulKeeper](#云端记忆服务aisoulkeeper)**。

---

## 你提醒一次，Horon 以后每次都替你盯住

你交代过 AI：「给供应商小林回信前，先看以前的沟通记录。」

普通记忆只是把这句话记下来，AI 动手前照样忘翻。

Horon 让 AI 把这句话搭成电路：

1. **收到小林来信** → Horon 自动提醒 AI：「请阅读『与小林的沟通记录』，然后撰写回信」
2. **AI 没读资料就想发信** → Horon 当场卡住发送工具，告诉 AI 还差哪一步
3. **AI 把记录、收件人、附件核对完** → 通电，放行

![发送邮件的电路](docs/images/mail-guard.jpg)

**不需要你写代码。**

Horon 安装时已经把搭电路的说明书交给了 AI。你只管提要求，剩下的让 AI 自己来。

### 不是劝 AI 别犯错，而是在它动手时拦住它

![Hook 监听对话与工具调用，正则初筛，判别模型 Jev 确认语境；命中电路后提醒或拦截工具。](docs/pv/readme/hook-regex-jev.svg)

### 更多电路用法

你提要求，AI 还能用 Horon 搭出这些机关：

- **抓包老毛病**：AI 嘴上答应「记下了」却没写进记忆库，Horon 当场弹提醒抓它去记。
- **跨对话跑长流程**：让 AI 把招聘对接（筛简历 → 发信 → 等回复）拆成电路；隔几天你开新窗口，AI 看一眼进度就接着办。
- **物理刹车**：AI 对外发帖一旦带出你的真名或邮箱，没经你当场回同意，Horon 直接卡死发送工具。
- **批量立规矩（Tag 插件）**：让 AI 把一类活的标准做法（如「写报告必须附原始数据」）做成 Tag 插件；以后 AI 处理同类任务时自动受这套做法约束，漏了步骤直接打回。

---

## 让 AI 记住你的工作脉络，越用越熟

### 跨对话记忆

项目背景、客户习惯、踩过的坑，按概念与标签分类存好。

**干活时 AI 自己查，开新对话不用再贴一遍背景。**

![个人助手的记忆全景](docs/images/personal-assistant-map.jpg)

### 自适应记忆

AI 常常读完 A 就去查 B？Horon 会学会这个习惯。

![以前 AI 读完记忆 A 后自己查找 B；学会关联后，打开 A 时 Horon 自动递上 B。](docs/pv/readme/adaptive-memory.svg)

---

## 安装

打开电脑上的 Claude Code、Codex 或其他受支持的客户端，把这句话发给 AI：

```text
请帮我安装 Horon：阅读 https://raw.githubusercontent.com/Dataojitori/horon/master/docs/INSTALL.md 并照做。
```

AI 会自己照着说明装好。要连 AISoulKeeper 云端记忆，可以把 Key 一并交给 AI。

**使用 DeepSeek Harness？** 在「插件」页添加 `horon-harness`，点「立即启用」，然后重启。

[查看完整安装说明 →](docs/INSTALL.md)

---

## 云端记忆服务：AISoulKeeper

[![AISoulKeeper：一只小幽灵从贴着 SOUL.db 标签的玻璃罐里探出头挥手。Cloud memory for your AI. One memory, shared across every app.](docs/images/aisoulkeeper_600.svg)](https://aisoulkeeper.com)

**给你的 AI 安一个家。** 换个软件，也能带着它一起走。

**AISoulKeeper** 是我们基于开源 Horon 搭建的免费云端记忆服务。你在 ChatGPT、Claude、Gemini、Muse 等网页设置里添上连接器，一分钟就能接通：

- **换软件不丢记忆**：你切到哪家模型或软件，那边的 AI 都能带着你的记忆接着聊。
- **记忆归你所有**：你的记忆装在 `SOUL.db` 里，随时整份下载带走，不会被锁在大厂账号里。

| 能力 | Horon（本地客户端） | AISoulKeeper（云端服务） |
| :--- | :---: | :---: |
| 跨对话长期记忆 | ✓ | ✓ |
| 手机与网页端免安装即用 | — | ✓ |
| 多软件 / 多台电脑共用记忆 | 可填 AISoulKeeper 的 Key 同步 | ✓ |
| 自动提醒与物理刹车（红石电路） | ✓ | —（网页端无法挂载本地 Hook） |

**[免费给你的 AI 安个家 →](https://aisoulkeeper.com)**

免注册试玩：**[去和大家一起养的公开 AI「Kip」聊聊 →](https://aisoulkeeper.com/kip)**

[查看 Kip 的记忆图谱](https://aisoulkeeper.com/kip/memories/) · Kip 的记忆全网公开，请勿输入个人隐私。

## 更多

- [horon-cli](.agents/skills/horon-cli/SKILL.md) · [horon-circuit](.agents/skills/horon-circuit/SKILL.md) · [horon-plugin](.agents/skills/horon-plugin/SKILL.md)：给 AI 看的说明书
- **本地可视化控制台**：启动方法见 [INSTALL.md](docs/INSTALL.md#可选可视化控制台)
- **协议**：Apache-2.0（面向外部用户的产品或服务需署名，详见 [LICENSE](LICENSE)）
