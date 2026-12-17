# 三源找图与原图核验

把需求拆成主题和变量、图型、呈现目的。例如同时查主题相关论文，以及用相近构图回答同类问题的论文。说明借鉴的是哪种图形表达还是直接的主题证据。

## 本机与项目资料

先查当前项目和用户已指定的目录，再用可用的本机论文目录及索引按题名、DOI、变量或关键词补查。已有正式版 PDF 用 `pdftotext -layout` 或 PDF 工具搜图注和结果段，再看真实页面。项目文档、题名、摘要和已有裁片可提供线索。核实 DOI、版本、主文或补充材料身份后复用正式原图。需要补取时走可用的出版社或机构授权通道。

## GitHub 科研图库

- [Chutj/sci-figure-gallery](https://github.com/Chutj/sci-figure-gallery) 是这一路的指定上游。优先用已配置的图库及索引，查 `git remote get-url origin` 和本地 `HEAD`，必要时用 `git ls-remote` 对照上游。绘图智能体的 [输入索引](</Users/b/Desktop/智能体/绘图智能体/input/索引.md>) 记录了紫金港服务器上的现有克隆 `/data0/绘图智能体/sci-figure-gallery`。可只读检索 `data/gallery/public.json` 中 `records` 的 `paper`、`title`、`categories` 和 `sections`，用 `doi`、`figure`、`source` 回溯原文。克隆不可达或需要查看新条目时，使用[上游交互图库](https://chutj.github.io/gallery/)或[上游公开索引](https://github.com/Chutj/sci-figure-gallery/blob/main/data/gallery/public.json)。
- 按图型、变量和呈现目的筛选，查看图库条目的题目、分类、学习说明、DOI、原图号及来源。可先宽搜构图，例如地图和统计联动，再用变量限定主题。主题或构图只有一项匹配时，说明它能参考的范围。
- 可复用本机 `AgentFigureGallery` CLI 辅助定位图型。配置见 `/Users/b/Desktop/智能体/绘图智能体/AGENTS.md`。当前本机内置库的上游是 `Dsadd4/AgentFigureGallery`，其候选及计数仅代表该索引。查找结果仍需对照 Chutj 的条目，分别记录来源。

```bash
gallery_root='/Users/b/Desktop/智能体/绘图智能体/third_party/AgentFigureGallery'
AGENT_FIGURE_GALLERY_ROOT="$gallery_root" "$gallery_root/.venv/bin/agentfiguregallery" \
  query --task '<图型、变量与呈现目的>' --json
```

## EST 审稿人论文库

使用 [env-journal-review](../../env-journal-review/SKILL.md) 的 `lit` 文献检索入口。复用已配置的 Python、索引和模型缓存。默认 `python3` 缺包时，可用 `/Users/b/Desktop/智能体/绘图智能体/.venv/bin/python` 重试 `index-info`。暂时缺少依赖、索引或模型时，记录受影响的步骤并继续其他来源。

该库覆盖 ES&T、Water Research、Nature Water、Nature Sustainability、Nature Climate Change、Nature Geoscience、One Earth。按题目需要优先在 ES&T 查直接主题，再用相关期刊或全库补查。可用两三条英语问题分别查研究对象和呈现目的。题名或摘要命中后，用 `lit text` 找图号、图注和结果段，或直接在可用正式版中定位。`lit text` 缺图注时回查正式版或出版社图页。

```bash
envreview="$HOME/.shared-agent-skills/env-journal-review/scripts/envreview.py"
envreview_python='/Users/b/Desktop/智能体/绘图智能体/.venv/bin/python'
"$envreview_python" "$envreview" index-info
"$envreview_python" "$envreview" lit search '<English question about the variable and figure>' --journal 'ES&T' --top 20
"$envreview_python" "$envreview" lit search '<English question about the figure design>' --journal '<relevant journal>' --top 20
"$envreview_python" "$envreview" lit text '<DOI>' --out '<work folder>/paper.txt'
```

## 选图和记录

1. 将候选回溯至论文 DOI、实际图号和分图，找到正式版 PDF 或出版社正式图，并核对图注。文档、题名、摘要、`lit text` 和缩略图所能确认的范围分别记录。只有实际看过正式原图才能标为原图已核验。
2. 以规范化小写 DOI 和实际图号为去重键，保留同一图的命中渠道及所需分图。正文、扩展数据和补充图号按原文全称区分。无 DOI 时用已核验的论文身份和图号。
3. 看实际构图后说明图回答的问题、变量如何编码、地图和统计如何对应，并按用户需要链接或摘取。摘图记录 DOI、图号、分图、正式来源及 PDF 页码（如适用），保留轴、单位、图例、色标和分图标号。
4. 汇报每一路是否有相关命中、哪些原图可核验，以及任何无命中、原图未获取或来源暂不可用的情况。用户明确限定范围时只核验范围内图件。
