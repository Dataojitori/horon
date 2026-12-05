# Horon README 第二张动图：自主大脑图谱 (`brain-readme`)

用浏览器打开 `index.html` 即可预览。

## 文件说明

- `index.html`：960×540 画布入口，加载 `../snail/anim.js`（手绘笔刷与蜗牛，和发信门禁那张图共用一份）与 `scene.js`。参数：`?lang=en` 英文文案；`?render=1` 不自动播放，供脚本按时间逐帧调用；`?still=1` 线条不逐帧抖动、蜗牛眼睛不晃、爬行起伏只取 6 个姿势（导出 SVG 用）；`?px=560` 按指定宽度原生绘制。
- `scene.js`：纯时间函数 `window.harnessFrame(t)`（总时长 `window.harnessDuration = 9.6` 秒），与 `docs/pv/harness-readme/scene.js` 保持完全相同的导出接口。
- `brain-graph-snail.svg` / `brain-graph-snail.en.svg`：README 用的动画 SVG，显示宽度 560，约 330KB。矢量绘制，屏幕缩放多少都不糊。
- `to_svg.cjs`：从 `scene.js` 导出上面两个 SVG（见下方「出片」）。
- `render.cjs`：导出同一动画的位图 WebP。位图在缩放屏幕上会发糊，README 不用它。

## 设计约束（改图时请保持）

1. **同类 Horon 原语统一同一种图形**（降低路人认知负担）：
   - 普通记忆节点 (`PLAIN`)：全部为 `122×46` 白底卡片（`drawMemoryCard`：`复审配对`、`查重发`、`客户偏好`、`定报价`、`24h催促`）。
   - 提醒 (`SENSOR`)：全部为 `r=21` 圆铃铛（`drawBellSensor`：仅触发时弹出暖金短签 `派给副手写` / `记跟进闹钟`）。
   - 分类标签 (`#Tag`)：全部为左上折耳虚线框（`drawTagZone`：`#筛单`、`#提案`）。
   - 门禁 (`GUARD`)：沿用第一张图的闸刀开关（`· 审过才放行` + `send_email`）。
   - 外部工位：全图唯一，不重复画装饰假框（左上 `初筛篮`、右上 `写稿AI`、右下 `send_email`、左下 `跟进闹钟`）。
2. **单焦点聚光（Spotlight）**：
   - 蜗牛本身代表 AI 当前注意力在图谱中移动，不额外放抽象脉冲球。
   - 只有蜗牛当前这一拍需要用到的节点、线路和工具亮起并显示文字；其余全部退成浅暖灰（`#c4b7a1` / `#ede4d3`）无字轮廓，不抢视线。
3. **4 拍时间轴（`lengthSec = 9.6s`）**：
   - `0.0s – 2.5s`（第 1 拍 `t=1.55s`）：`初筛篮` → `#筛单` `复审配对` → 推荐阅读虚线点亮 `查重发`、`客户偏好`。
   - `2.5s – 4.9s`（第 2 拍 `t=3.85s`）：左上变灰 → 蜗牛滑到圆铃铛触发 `派给副手写` → 点亮右上 `写稿AI` 吐出信封滑到闸刀前。
   - `4.9s – 7.4s`（第 3 拍 `t=6.18s`）：右上变灰 → 蜗牛推信到闸刀前，联动 `#提案` `定报价` 通电合上 `· 审过才放行`，信封发出。
   - `7.4s – 9.6s`（第 4 拍 `t=8.25s`）：发信口变灰 → 蜗牛沿底部回路触发圆铃铛 `记跟进闹钟` → 点亮 `24h催促` 与左下 `跟进闹钟`，回到 `初筛篮` 闭环。

## 出片

改完 `scene.js` 后，在仓库根目录执行（需要 Edge 和 `docs/pv/harness/node_modules/puppeteer-core`）：

```bash
node docs/pv/brain-readme/to_svg.cjs        # brain-graph-snail.svg
node docs/pv/brain-readme/to_svg.cjs --en   # brain-graph-snail.en.svg
```

`to_svg.cjs` 以 `?still=1` 打开动画，按 15fps 逐帧把 canvas 绘制调用录成矢量元素。每一帧都画得一样的元素只存一份，它的透明度、位置、颜色和线宽用 CSS 动画逐帧切换；纸张底纹是唯一的位图。画面完全不动的时段（蜗牛原地的爬行起伏不算动）最多保留 0.33 秒，多出的帧直接剪掉，所以 SVG 一圈约 8.9 秒，比 `scene.js` 的 9.6 秒短；用 `--max-hold <秒>` 调，`--holds` 列出所有静止时段。导出后检查文件大小：如果明显超过 400KB，多半是新加了每帧形状都在变的东西（逐帧抖动、连续变形），用 `--dump` 输出 `dump.json`，找出只出现一两帧的元素。

SVG 里的文字用看图者电脑上的字体（Noto Sans SC、苹方、微软雅黑依次回退），不同系统字形会略有差别。

WebP（可选）：`node docs/pv/brain-readme/render.cjs --lossless [--en]`，按 560 宽原生绘制、无损压缩。
