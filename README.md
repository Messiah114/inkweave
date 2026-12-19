# Inkweave

[![CI](https://github.com/Messiah114/inkweave/actions/workflows/ci.yml/badge.svg)](https://github.com/Messiah114/inkweave/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

把本地的单字笔迹排成笔记页。适合整理个人读书笔记、制作练字样张，或检查一套手写字样的粗细一致性与字符覆盖率。全程离线在本地运行，不上传任何文字或字迹。

![Inkweave synthetic demo preview](assets/preview.png)

## 离线手写工作台

安装后，用校对过的 PNG 字库生成独立网页。可省略 `--text` 从空白页开始。

```sh
inkweave-editor private/checked private/editor.html --text examples/demo.txt
```

打开生成的 HTML，输入文字或导入 UTF-8 TXT。点击纸上的字可轮换样本，只有一个样本时会微调字形的位置和角度。可调整字号、粗细、间距、倾斜和自然变化，导出当前页 PNG 或整份 A4 图片型 PDF。缺字使用系统字体补位，页面会列出缺字并在导出前提醒。

用单个美元符号包住行内公式，例如 `$x_i^2$`、`$\frac{a}{\sqrt{b}}$` 或 `$\sum_{i=1}^{n}x_i$`。工具栏可插入示例。支持部分 LaTeX 语法，公式需写在同一行，过宽时会整体缩小。未识别的命令会按原文显示并提示。分数线和根号由程序绘制，其余字符优先使用字库。

网页内嵌完整字库和初始原文，请保留在本机。浏览器允许时会自动保存草稿，换设备前请另存原文。更新字库后请换一个输出文件名重新生成。

### 智能补字（实验功能）

用本机安装的中文字体作为底字，至少准备 12 个不同的汉字。Windows 示例使用楷体。

```sh
inkweave-editor private/checked private/editor-ai.html --style-font C:/Windows/Fonts/simkai.ttf
```

生成网页时，程序把每份笔迹与同字的底字配对，估计宽高、倾斜和笔画粗细差异，再用岭回归学习不同字形的调整量。打开网页后，输入未收录的汉字即可在本机预测。关闭“智能补字”可对比系统字体。请在装有同名字体的设备上使用，换字体后效果可能变化。

仅处理 U+4E00 至 U+9FFF。已有样本始终优先，数字、英文和其他缺字仍用系统字体。模型保留底字的笔画结构，无法还原个人连笔或省笔。网页会标出生成字并在导出时提示。模型参数和字库均嵌入本地 HTML，请勿公开个人版文件。

### 少样本汉字实验（可选，CPU）

实验独立于编辑器。准备至少 65 个不同汉字的已校对字库，另装 PyTorch（测试环境为 Python 3.12 与 torch 2.8.0）。下面的命令使用本机已安装的字体，按实际路径调整。

```sh
python -m inkweave.benchmark private/checked private/study C:/Windows/Fonts/simkai.ttf C:/Windows/Fonts/STKAITI.TTF C:/Windows/Fonts/STXINGKA.TTF C:/Windows/Fonts/simhei.ttf C:/Windows/Fonts/STFANGSO.TTF C:/Windows/Fonts/STXINWEI.TTF C:/Windows/Fonts/STLITI.TTF
```

按字符留出 32 个测试字。用 8、32 和全部剩余汉字比较从头训练的卷积网络、合成字体预训练的参考网络和原版岭回归（至少 12 字）。参考网络从成对的底字和参考字提取局部风格，推断时不更新权重。两种网络均学习平滑位移，不新增笔画。额外对照包括原字体、固定加粗和仅输入底字的参考网络。

输出目录须为新目录。里面包含各方法的 PNG 和逐字评分表 `scores.csv`。先对同字样本取平均，再按试次和字符汇总。分数为模糊后轮廓的余弦相似度，建议同时人工检查错字、断笔、粘连和个人风格。请勿上传个人实验输出。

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

### 从手写 PDF 建立字库

先试试能否在原笔记中选择、复制单个文字。导出时保留识别文字层，使用浅色纸和深色墨迹。可以一次传入多份笔记。

```sh
python -m inkweave.harvest private/notes.pdf -o private/batch --variants 3
```

1. 打开 `private/batch/review.html`。按字筛选，取消误切和错字，也可以直接修改字符。橙色标记提示可能截断或混入邻字。请同时检查未标记的字，尤其是公式和形近字。
2. 用左右方向键切换字符，数字键 1–9 切换对应样本的收录状态。改字后样本仍在原组。进度保存在当前浏览器，若页面提示无法保存，请在刷新前导出。点击“导出 ZIP”打包全部已收录样本（包括筛选隐藏的样本），解压到新的 `private/checked/`。
3. 使用下方排版命令，将 `--glyphs` 指向 `private/checked`。原始候选也保存在 `private/batch/glyphs/`，尚未校对。

默认提取字母、汉字和数字。可用 `--chars "山水①②"` 或 `--chars-file private/target.txt` 指定字符集合，包括标点。此时 `missing.txt` 会列出未提取到的字符。每字保留 1 到 20 个候选，默认最多 3 个。浅色笔迹可适当调高 `--threshold`（默认 175），注意纸张横线也可能被保留。输出目录必须是新目录。

工具按 PDF 字符框在页面上找低墨量的分界，按触边情况、居中程度和墨迹密度筛选同字样本。它依赖已有文字层的标签和位置，不会识别纯图片，也不会合成没写过的字。若整行文字共用一个识别框，建议换用能导出单字坐标的笔记。校对页内嵌字迹，和原笔记一样请留在本地。

### 手工准备字样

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

- 可手工准备单字样本，也可以从有文字层的笔记 PDF 中提取。不包含独立 OCR 引擎或笔迹训练模型。
- PDF 模式只读取文字层，忽略图片、矢量线条与批注，因此分数线、根号横线和图表可能丢失，请对照原件检查公式。
- 暂不处理旋转页或非零原点的裁切页。
- 不可见文字层为每份文档内嵌一个仅含占位方框字形的 TrueType 字体（ASCII 用 `Helvetica`），无需系统安装中日韩字体即可搜索、复制；实际显示仍是本地笔迹图像。

## 本地数据与测试

个人样本和原文请放在 `private/`，生成物放在 `output/`，两个目录默认均被 Git 忽略。

```sh
python -m unittest -v
```

测试完全使用程序合成样本，覆盖笔画粗细归一化、细线骨架连续性、字样轮换、大小写扩展名兼容、缺字与覆盖率检查、分页、公式下标、纸张与墨水色、可搜索文字层、随机种子可复现性以及输出路径保护。

## License

[MIT](LICENSE)
