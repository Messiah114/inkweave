# Inkweave

把本地的单字笔迹排成笔记页。适合整理个人读书笔记、制作练字样张，或检查一套手写字样的粗细和覆盖率。全程在本地运行。

## 快速试用

需要 Python 3.10 或更新版本。在仓库根目录执行以下命令。示例会在本地画出两种数字 1、2 和一对方括号，其余英文使用 Pillow 内置字体。

```sh
python -m pip install -e .
python examples/samples.py
python -m inkweave examples/demo.txt output/sample.pdf --glyphs output/samples
```

打开 `output/sample.pdf` 查看效果。为防止丢失已有文件，示例生成器和命令行均拒绝覆盖已有文件。再次排版时请换一个输出名。

## 换成自己的字

1. 建立 `private/glyphs/`，每张 PNG 只放一个字符。支持透明背景（按透明度取墨迹）或白纸黑字。裁字时检查相邻字符有没有混进来。
2. 用 Unicode 码位命名。例如“山”可以写两次，分别保存为 `U+5C71-1.png` 和 `U+5C71-2.png`。数字 2 对应 `U+0032.png`。文件名按字典序轮换。
3. 把 UTF-8 文本放进 `private/notes.txt`。先检查覆盖率，补齐提示的字，再导出。

```sh
python -m inkweave private/notes.txt --glyphs private/glyphs --check
python -m inkweave private/notes.txt output/notes.pdf --glyphs private/glyphs --seed 28
```

`--strict` 要求可打印 ASCII 也有样本。默认只有这些字符能回退到内置字体。检查仅核对文件名，不能判断字样内容是否正确。

## 两种排版方式

| 输入 | 排版行为 |
| --- | --- |
| TXT | 米色横线纸，每页 30 行，按字符换行，保留手动换行 |
| PDF | 按可选文本的字符框排版，保留页面尺寸和上下标相对位置，使用素色纸 |

```sh
python -m inkweave private/input.pdf output/positioned.pdf --glyphs private/glyphs --exact
```

固定 `--seed` 可以重现位置与角度变化。`--exact` 关闭随机偏移和旋转，适合密集公式。字样先缩放至输出尺寸，再根据横纵笔画宽度调整墨量。对粗笔画做细化时，保留笔画中心线以减少细枝断裂。

**限制** 需要自行准备单字样本。没有 OCR 或笔迹训练功能。PDF 模式只读取文字层，忽略图片、矢量线条、批注等内容。因此分数线、根号横线和图表可能丢失。请对照原件检查公式。暂不处理旋转页或非零原点的裁切页。输出由字形图像组成，没有可搜索的文字层。

## 本地数据和测试

个人样本和原文请放在 `private/`，生成物放在 `output/`。两个目录默认都被 Git 忽略。分享 PDF 前请确认可以分享页面文字和字迹。

```sh
python -m unittest -v
```

测试使用程序生成的样本，覆盖笔画粗细、细线连续性、字样轮换、缺字、分页、公式下标及随机种子的可重复性。
