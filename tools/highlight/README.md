# 精华视频（可选）

把一局已配音的对局剪成一段带动画的精华视频，比如 README 顶部的 `docs/demo.mp4`。整局的上帝视角视频由 `tools/replay` 生成，不需要这里的任何东西。

> **许可证**：画面用 [Remotion](https://www.remotion.dev) 渲染。Remotion 不是开源软件：个人和 3 人以内的公司可以免费使用，更大的公司需要购买[公司授权](https://www.remotion.dev/docs/license)。只看成片的人不需要授权。

## 用法

需要 Node.js 22+、Python 3.10+、ffmpeg，以及一局已经跑完配音的对局（有 `audio/` 和 `timeline.json`）。

```bash
cd tools/highlight
npm ci
python3 pick.py clips/g003.json        # 剪音频，写 public/highlight.mp3 和 highlight.json
npx remotion studio src/index.jsx      # 可选：在浏览器里预览、拖动时间轴
npx remotion render src/index.jsx Highlight out/highlight.mp4
```

Remotion 第一次渲染会下载一个无头 Chrome。下载不下来时，可以用本机的 Chrome：加上 `--browser-executable="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`（macOS）。

## 片段清单

`clips/<局>.json` 决定剪哪些句子：

```json
{
  "game": "games/g003",
  "title": "七号悍跳预言家，真预言家被放逐",
  "clips": [
    {"id": "L0022", "keep": "我七号先亮身份，我是预言家，昨晚验了五号，结果是好人。", "note": "七号是狼人，却抢先跳预言家"}
  ]
}
```

- `id`：`timeline.json` 里的句子编号，按出现顺序排列。
- `keep`（可选）：只保留这句话的开头，必须是原文的前缀。切点会落在离这段文字结尾最近的停顿处，不会切断字词。
- `note`（可选）：显示在发言人下方的一行点评，告诉观众这一刻意味着什么。

画面是上帝视角：座位显示身份、模型和出局方式，字幕随配音逐字点亮，昼夜、出局、警徽变化都有动画。片头显示 `title`，片尾显示胜负。
