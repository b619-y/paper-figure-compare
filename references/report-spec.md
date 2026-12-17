# 输入清单与运行方式

脚本只实现确定性的裁剪、排版与来源记录。先完成图证据阅读，再填写清单；不从任意关键字自动生成论文结论。

## 裁剪清单

`crop_figures.py --spec crops.json --out-dir <工作目录> --dpi 300`

```json
{
  "figures": [
    {
      "id": "paper-a-fig2",
      "paper_id": "paper-a",
      "pdf": "../papers/paper-a.pdf",
      "page": 4,
      "bbox": [35, 60, 560, 720],
      "label": "Fig. 2",
      "doi": "填写已核实的 DOI 或留空",
      "caption_reason": "图注含分图共用颜色键，故保留"
    }
  ]
}
```

- 路径相对于清单文件所在目录。
- `page` 为 1 起始 PDF 页码。
- `bbox` 单位是 PDF point，**旋正后的 MediaBox 左上为 (0,0)**，顺序 `[left, top, right, bottom]`。不是百分比，也不是聊天缩略图像素。
- 用原页的尺寸和实际渲染图定位；若用像素选框，先按实际原页渲染尺寸换算为 point，并记录换算依据。
- ID 使用 ASCII 字母、数字、`-`、`_`；标签可用中文。
- 输出 `figures/*.png`、`_qa/` 原页与带框页、`figures_manifest.json`。矢量裁剪 PDF 是工作中间件，保存在 `_qa/`。
- 已有输出默认拒绝覆盖，同任务返修可用 `--force`；原文 PDF 从不覆盖。

## 分析报告清单

`render_analysis.py --spec analysis.json --output 分析对比.pdf --preview-dir 预览`

```json
{
  "title": "某维度的关键图对比",
  "dimension": "用户指定的统一比较问题",
  "papers": [
    {
      "id": "paper-a",
      "label": "作者A · 2025",
      "title": "已核实的论文完整题名",
      "journal": "期刊名",
      "year": "2025",
      "doi": "已核实的 DOI 或空字符串"
    }
  ],
  "pages": [
    {
      "paper_id": "paper-a",
      "heading": "A｜本篇怎样回答比较问题",
      "layout": "reference",
      "primary": {
        "image": "figures/paper-a-fig2.png",
        "label": "Fig. 2",
        "pdf_page": "4"
      },
      "secondary": {
        "image": "figures/paper-a-fig3.png",
        "label": "Fig. 3",
        "pdf_page": "5"
      },
      "sections": [
        {"heading": "作者怎样做", "text": "基于已核实原文填写。"},
        {"heading": "图中证据", "text": "引用分图和必要数值。"},
        {"heading": "比较判断", "text": "明确区别及成立条件，标识推断。"}
      ]
    }
  ],
  "comparison": {
    "columns": ["统一方法项", "证据及验证", "成立条件或局限"],
    "rows": [
      {"paper_id": "paper-a", "cells": ["方法", "证据", "局限"]}
    ],
    "synthesis": ["基于跨论文证据的综合判断。"]
  }
}
```

为简洁，例子只列出一篇；批量报告应把全部论文与比较行列入。

- `layout: reference` 精确采用默认参考结构；`stacked` 左侧上下两图、右栏分析；`single` 左侧一图、右栏分析；`auto` 依据图比例选择以上结构。
- `secondary` 可省略。缺少相关图的论文可给 `no_figure_reason` 并省略图片，清楚说明证据缺口，不能画一个假图。
- 续页：在 `pages` 添加相同 `paper_id` 的另一条记录，标题注明“续”；各篇的比较表只保留一行。
- 每个论文都必须至少在报告或明确的证据缺口页中出现，且都有比较行；不得静默丢失。
- 表的 `columns` 是除“论文”以外的列，建议 2–4 项；`cells` 长度与其一致。
- `synthesis` 必填，避免只有逐篇材料、没有综合分析。
- 用 `--check-only` 检查缺文件、引用关系、覆盖、符号、文字溢出和表格结构；它不证明科学内容或最终视觉正确。
- 默认输出所有页面 PNG 供逐页核验；若最终不需全部预览，仅交付有代表性的一张，其他留在工作目录。
- 可用 `--font` 与 `--bold-font` 指定可嵌入的 TTF/TTC 字体（默认依次查找 macOS 黑体和常见 Noto CJK 字体）。字体必须覆盖报告所需字符。
- 脚本默认拒绝覆盖既有 PDF，同任务返修可用 `--force`。内容或布局溢出时会失败并指出页面，调整清单或组版后再渲染。

Python 依赖：`Pillow`、`pypdf`、`reportlab`；外部命令：`pdftoppm`。优先使用 `load_workspace_dependencies` 返回的 bundled Python。不要为了套模板修改用户的全局 Python 或安装无关依赖。
