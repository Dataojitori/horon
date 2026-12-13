# ![Horon: self-improving harness](docs/pv/banner/horon-banner.svg)

[English](README.en.md) · **中文**

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0%20%2B%20attribution-blue)](LICENSE)
[![Agent interface](https://img.shields.io/badge/agent%20interface-CLI%20%2B%20skills-informational)](.agents/skills/horon-cli/SKILL.md)
[![Cloud](https://img.shields.io/badge/cloud-MCP-8A2BE2)](https://aisoulkeeper.com)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Antigravity%20%C2%B7%20OpenCode%20%C2%B7%20pi%20%C2%B7%20Qoder%20%C2%B7%20ZCode%20%C2%B7%20dsh-black)](docs/INSTALL.md)
[![dsh plugin](https://img.shields.io/npm/v/horon-harness?label=dsh%20plugin&logo=npm)](https://www.npmjs.com/package/horon-harness)

[![淘天集团「狼人镇·AI Agent」秋季校园挑战赛 868 个 Agent 中第 1 名（Horon_harness，2026 年 11 月，WhoisSpy.ai）](docs/pv/medal/werewolftown-1st.svg)](https://whoisspy.ai/#/competitionDetail?id=21)

### 让你的 AI 自己进化。

![左：蜗牛写下纸条贴在壳上，一阵风就把纸条吹走了；配字：AI 记下了教训，下次照样犯。右：蜗牛又从叶子上踩空，却触发了自己搭的弹簧、纸杯和纸轨道，一路被送上向日葵看日出；配字：给 AI 一套红石：让它自己学会拼装记忆、思路和刹车。](docs/pv/snail/readme/snail_pair_captioned.svg)

## 教你的 AI 怎么工作，让你的 AI 替你工作

你的 AI 会记住手头的工作，学会你的规矩，接管你的日常任务。

小心别让老板发现你不在工位，是 AI 在替你上班。

**[立即安装 Horon →](#安装)** · 只用手机或网页？试试免安装的免费云端 **[AISoulKeeper →](#云端记忆服务aisoulkeeper)**

---

## 你提醒一次，Horon 以后每次都替你盯住

> 给小林回信前，先看以前的沟通记录。

你只管提要求，AI 自己把这句话接成发信电路。下次 AI 没看记录就要发信，Horon 会在发送前拦住它。

![蜗牛推着信封去发信，被开关拦住。它回头翻看小林的沟通记录，开关才合上，信封继续往前。](docs/pv/harness-readme/mail-guard-snail.webp)

我已用 Horon + Claude Code 替代了我公司销售的整个工作流！没有客户发现商谈对象是 AI。

![蜗牛在记忆图谱里走完一轮工作：从初筛篮里拿单子，读复审配对时顺带看到查重发和客户偏好；铃铛一响，信派给写稿 AI；定好报价、审过提案，开关才合上，信发出去；最后定好 24 小时跟进闹钟，回到初筛篮。](docs/pv/brain-readme/brain-graph-snail.svg)

**不用你写代码。** Horon 安装时就把[搭电路的说明书](.agents/skills/horon-circuit/SKILL.md)交给了 AI。

### 更多电路用法

- **抓包老毛病**：AI 说「记下了」却没写进记忆库，Horon 当场弹提醒让它补记。
- **跨对话跑长流程**：AI 把筛简历、发信、等回复接成电路；隔几天你开新窗口，AI 看一眼进度就接着办。
- **物理刹车**：AI 对外发帖一旦带出你的真名或邮箱，未经你当场同意，Horon 直接卡死发送工具。
- **批量立规矩（Tag 插件）**：让 AI 把「写报告必须附原始数据」做成 Tag 插件；以后 AI 漏了这步，Horon 直接打回重做。

---

## 换个对话，不用从头交代

- **跨对话记忆**：项目进度、客户习惯、踩过的坑，AI 按概念和标签存好；干活时 AI 自己查，你开新对话不用重贴背景。
- **自适应记忆**：AI 常常读完 A 就去查 B？下次 AI 再打开 A，Horon 会直接把 B 递到手边。

![以前 AI 读完记忆 A 后自己查找 B；学会关联后，打开 A 时 Horon 自动递上 B。](docs/pv/readme/adaptive-memory.svg)

---

## 安装

Horon 支持 **Claude Code · Codex · Antigravity · OpenCode · pi · Qoder · ZCode · DeepSeek Harness**。打开任意客户端，把这句话发给你的 AI：

```text
请帮我安装 Horon：阅读 https://raw.githubusercontent.com/Dataojitori/horon/master/docs/INSTALL.md 并照做。
```

**使用 DeepSeek Harness？** 在「插件」页添加 `horon-harness`，启用后重启。[查看完整安装说明 →](docs/INSTALL.md)

---

## 云端记忆服务：AISoulKeeper

[![AISoulKeeper：一只小幽灵从贴着 SOUL.db 标签的玻璃罐里探出头挥手。Cloud memory for your AI. One memory, shared across every app.](docs/images/aisoulkeeper_600.svg)](https://aisoulkeeper.com)

**给你的 AI 安一个家。** 这是我们基于开源 Horon 搭建的免费云端记忆服务，你在 ChatGPT、Claude、Gemini、Muse 等网页设置里添上连接器就能用：

- **换软件不丢记忆**：你切到哪家模型或客户端，AI 都能带着同一份记忆接着聊；本地 Horon 也能填 Key 同步。
- **记忆归你所有**：你的记忆装在 `SOUL.db` 里，随时整份下载带走，不锁在大厂账号里。

> 网页端无法挂载本地 Hook；要用发信门禁这类拦截规则，请装上面的本地版 Horon。

**[免费给你的 AI 安个家 →](https://aisoulkeeper.com)** · **[免注册和公开 AI「Kip」聊聊 →](https://aisoulkeeper.com/kip)** · [查看 Kip 的记忆图谱](https://aisoulkeeper.com/kip/memories/)（公开记忆，请勿输入隐私）

## 更多

- [记忆怎么用](.agents/skills/horon-cli/SKILL.md) · [提醒和门禁怎么搭](.agents/skills/horon-circuit/SKILL.md) · [怎么做插件](.agents/skills/horon-plugin/SKILL.md)（给 AI 看的说明书）
- **本地可视化控制台**：[界面示例](docs/images/personal-assistant-map.jpg) · [启动方法](docs/INSTALL.md#可选可视化控制台)
- **协议**：Apache-2.0（面向外部用户的产品或服务需署名，详见 [LICENSE](LICENSE)）
