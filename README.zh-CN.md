# Subtitle Bridge · 双语字幕对时

把剪辑师确认过的原文 SRT 与翻译导出的 SRT 放在一起检查。能找到漏掉的字幕、多出的编号、前后错位和时间重叠，两个文件都不会被改写。

[English](README.md) · [原文样例](examples/source.srt) · [译文样例](examples/localized.srt) · [Skill 入口](skills/subtitle-bridge/SKILL.md)

## 先用样例试一次

需要 Python 3.10 或更新版本。下载并解压仓库源码，在仓库根目录运行下面的命令。程序只用 Python 标准库。

~~~sh
python skills/subtitle-bridge/scripts/subtitle_bridge.py examples/source.srt examples/localized.srt
~~~

这组样例故意留了两处问题，所以程序返回 1。

| 位置 | 核对结果 | 建议 |
| --- | --- | --- |
| 译文第 5 行，编号 2 | 开头晚 250 毫秒，结尾晚 50 毫秒 | 对照原文第 5 行检查入点 |
| 原文第 9 行，编号 3 | 译文里找不到这个编号 | 核对导出时有没有漏掉最后一句 |

正数表示译文更晚，负数表示更早。默认允许每个边界相差 80 毫秒，刚好 80 毫秒仍通过。出现重叠时，文本报告也会给出两条字幕的编号和重叠时长。

## 换成自己的字幕

将文件名换成你的 UTF-8 编码 SRT。第一份是确认过的时间轴，第二份是待检查的译文。需要自动处理时可输出 JSON。

~~~sh
python skills/subtitle-bridge/scripts/subtitle_bridge.py source.srt translated.srt --tolerance-ms 80 --format json
~~~

默认按字幕编号配对。两份字幕条数一致且顺序未变，仅编号被重排时，可加 `--match order`。每条字幕之间要留空行。如果一条字幕里又出现一整行时间码，程序会指出文件和行号，先补齐分隔空行再检查。普通对白中的 `A --> B` 可以保留。

| 退出码 | 含义 |
| --- | --- |
| 0 | 按当前设置未发现问题 |
| 1 | 有时间轴或条目差异需要复查 |
| 2 | 文件格式、读取或参数有误，未完成比对 |

如果原文是滚动字幕，先在[中文去重页](https://jsksjosk199-lang.github.io/caption-pace/zh/youtube-subtitle-cleaner/)整理，导出一份双方共用的 SRT，再开始翻译。翻译完成后只清理其中一份，可能改变条数。拆句、合句、译文质量和音画同步仍需人工确认。
