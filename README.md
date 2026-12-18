# Inkweave

[![CI](https://github.com/Messiah114/inkweave/actions/workflows/ci.yml/badge.svg)](https://github.com/Messiah114/inkweave/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

把本地的单字笔迹排成笔记页。适合整理个人读书笔记、制作练字样张，或检查一套手写字样的粗细一致性与字符覆盖率。全程离线在本地运行，不上传任何文字或字迹。

![Inkweave synthetic demo preview](assets/preview.png)

## 核心特性

- **笔画粗细归一化（Stroke Normalization）**：按目标输出尺寸估算横纵笔画宽度，自动增粗或细化；细化时基于 Zhang-Suen 骨架保护笔画中心线，减少细笔断裂。
- **多变体字样轮换**：同一字符可放置多个手写样本（如 `U+5C71-1.png`、`U+5C71-2.png`），排版时按序轮换，避免重复字形机械呆板。
- **双模式排版**：支持纯文本 `TXT` 笔记本自动换行，也支持按 `PDF` 文字层精确坐标原位重排（保留页面尺寸与上下标相对位置）。
- **自定义纸张与墨水**：内置横线纸（`ruled`）、方格纸（`grid`）与素色纸（`blank`），支持任意 `#RRGGBB` 十六进制墨水色及固定随机种子复现。
- **可搜索文字层**：导出的 PDF 默认附带与字形位置对齐的不可见文字层，可搜索、复制原文；需要纯图像 PDF 时用 `--no-text-layer` 关闭。

## 快速试用

需要 Python 3.10 或更新版本。在仓库根目录执行以下命令，示例会在本地合成数字 `1`、`2` 与方括号 `[` `]` 的多变体笔迹样本，其余英文回退到 Pillow 内置字体：

```sh
python -m pip install -e .
python examples/samples.py
python -m inkweave examples/demo.txt output/sample.pdf --glyphs output/samples
```

打开 `output/sample.pdf` 查看效果。默认拒绝覆盖已有文件，避免误删旧稿；如需直接覆盖，可加上 `-f` / `--force`。

## 换成自己的字

1. 建立 `private/glyphs/`，每张 PNG 只放一个字符。支持透明背景（按 Alpha 通道取墨迹）或白纸黑字。裁字时注意检查相邻字符有没有混进来。
2. 用 Unicode 码位命名，支持后缀变体。例如“山”可以写两次，分别保存为 `U+5C71-1.png` 和 `U+5C71-2.png`；数字 `2` 对应 `U+0032.png`。文件名按字典序轮换。
3. 把 UTF-8 文本放进 `private/notes.txt`。先检查覆盖率，补齐提示的缺字，再导出 PDF：

```sh
python -m inkweave private/notes.txt --glyphs private/glyphs --check
python -m inkweave private/notes.txt output/notes.pdf --glyphs private/glyphs --paper grid --ink "#1a2b5c" --seed 28
```

## 两种输入模式

| 输入 | 默认纸张 | 排版行为 |
| --- | --- | --- |
| `TXT` | 横线纸（`ruled`） | 米色笔记本页，每页 30 行，按字符换行并保留手动换行 |
| `PDF` | 素色纸（`blank`） | 读取可选文本层字符框，保留页面尺寸和上下标相对位置 |

```sh
python -m inkweave private/input.pdf output/positioned.pdf --glyphs private/glyphs --exact
```

## 常用命令行参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--glyphs DIR` | 无 | 单字样本目录（`U+XXXX[-variant].png`，忽略扩展名大小写） |
| `--paper {auto,ruled,grid,blank}` | `auto` | 纸张样式：`auto` 下 TXT 为横线纸、PDF 为素色纸 |
| `--ink #RRGGBB` | `#1e1b1b` | 墨水颜色，如 `#1a2b5c`（深蓝中性笔） |
| `--seed INT` | `7` | 固定随机种子，使微偏移与微旋转完全可复现 |
| `--exact` | 关闭 | 关闭随机偏移与旋转，适合密集公式或严格对齐 |
| `--strict` | 关闭 | 禁用可打印 ASCII 回退，要求所有字符均有自定义样本 |
| `--check` | 关闭 | 仅统计字符覆盖率并列出缺字，不生成 PDF |
| `--no-text-layer` | 关闭 | 不写入不可见的可搜索文字层，输出为纯图像 PDF |
| `-f`, `--force` | 关闭 | 允许覆盖已存在的输出 PDF |
| `--version` | — | 查看当前版本号 |

## 已知限制

- 需要自行准备单字样本，不包含 OCR 切字或深度学习笔迹训练功能。
- PDF 模式只读取文字层，忽略图片、矢量线条与批注，因此分数线、根号横线和图表可能丢失，请对照原件检查公式。
- 暂不处理旋转页或非零原点的裁切页。
- 不可见文字层使用 ReportLab 内置 CID 字体（`STSong-Light` / `Helvetica`）承载 Unicode 码位；文字层用于搜索与复制，实际显示仍是本地笔迹图像。

## 本地数据与测试

个人样本和原文请放在 `private/`，生成物放在 `output/`，两个目录默认均被 Git 忽略。

```sh
python -m unittest -v
```

测试完全使用程序合成样本，覆盖笔画粗细归一化、细线骨架连续性、字样轮换、大小写扩展名兼容、缺字与覆盖率检查、分页、公式下标、纸张与墨水色、可搜索文字层、随机种子可复现性以及输出路径保护。

## License

[MIT](LICENSE)
