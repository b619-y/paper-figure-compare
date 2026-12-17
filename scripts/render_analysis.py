#!/usr/bin/env python3
"""Render an evidence-checked figure comparison in the user-approved reading layout.

The spec supplies all scientific content. This tool does not infer paper findings.
"""
from pathlib import Path
import argparse, hashlib, json, re, shutil, subprocess, tempfile
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

MM = 72/25.4
W, H = 420*MM, 297*MM
INK, MUTED = '#193C4A', '#526572'


def font_file(explicit, bold=False):
    candidates = [explicit] if explicit else [
        '/System/Library/Fonts/STHeiti Medium.ttc' if bold else '/System/Library/Fonts/STHeiti Light.ttc',
        '/System/Library/Fonts/Supplemental/Songti.ttc',
        '/usr/share/fonts/truetype/noto/NotoSansSC-Regular.ttf',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    for raw in candidates:
        p = Path(raw).expanduser()
        if not p.is_file():
            continue
        try:
            pdfmetrics.registerFont(TTFont('B' if bold else 'C', str(p), subfontIndex=0))
            return str(p)
        except Exception:
            continue
    raise RuntimeError('No embeddable CJK font found. Provide --font/--bold-font with a TTF/TTC.')


def wrap(text, width, size=12, font='C'):
    result, current = [], ''
    # Keep Latin words, decimals, DOI fragments and identifiers intact.
    for token in re.findall(r'[A-Za-z0-9_./%²°−=+<>-]+|\n|[^\x00-\x7F]|[ \t]|.', str(text)):
        if token == '\n':
            result.append(current.rstrip()); current=''; continue
        if current and pdfmetrics.stringWidth(current+token, font, size) > width:
            if token in '，。；：、）》”':
                current += token
                continue
            result.append(current.rstrip()); current=token.lstrip()
        else:
            current += token
        if pdfmetrics.stringWidth(current, font, size) > width+size:
            raise ValueError(f'Unbreakable text is wider than its column: {current[:80]}')
    if current:
        result.append(current.rstrip())
    return result


def block(c, text, x, top, width, size=12, leading=None, font='C', colour=INK):
    leading = leading or size*1.5
    c.setFillColor(colour); c.setFont(font, size)
    y = top
    for line in wrap(text, width, size, font):
        c.drawString(x, y, line); y -= leading
    return y


def image(c, figure, root, x, y, width, height):
    path=(root/figure['image']).resolve()
    with Image.open(path) as source:
        k=min(width/source.width,height/source.height)
        iw,ih=source.width*k,source.height*k
        c.drawImage(ImageReader(source),x+(width-iw)/2,y+(height-ih)/2,iw,ih,mask='auto')


def image_aspect(figure, root):
    with Image.open((root/figure['image']).resolve()) as im:
        return im.width/im.height


def layout_for(page,root):
    requested=page.get('layout','auto')
    if requested!='auto':return requested
    if not page.get('secondary'):return 'single'
    if image_aspect(page['primary'],root)<1.1 and image_aspect(page['secondary'],root)>1.25:
        return 'reference'
    return 'stacked'


def notes_box(layout):
    return (495,345,W-529) if layout=='reference' else (815,710,W-849)


def sections_height(sections,width):
    h=0
    for section in sections:
        h += len(wrap(section['heading'],width,13,'B'))*19.5+5
        h += len(wrap(section['text'],width,12))*18+18
    return h


def validate(spec,root):
    if not spec.get('dimension') or not spec.get('title'):
        raise ValueError('title and dimension are required.')
    papers={}
    for paper in spec.get('papers',[]):
        ident=paper['id']
        if ident in papers:raise ValueError(f'Duplicate paper id: {ident}')
        for key in ['label','title','journal','year']:
            if not str(paper.get(key,'')).strip():raise ValueError(f'{ident}: {key} is required.')
        papers[ident]=paper
    if not papers or not spec.get('pages'):raise ValueError('papers and pages must be nonempty.')
    covered=set()
    for i,page in enumerate(spec['pages'],1):
        ident=page['paper_id']
        if ident not in papers:raise ValueError(f'Page {i}: unknown paper_id {ident}')
        covered.add(ident)
        heading=page.get('heading',papers[ident]['label'])
        if pdfmetrics.stringWidth(heading,'B',20)>W-68:
            raise ValueError(f'Page {i}: shorten the heading; keep the full paper title in the footer.')
        if not page.get('no_figure_reason'):
            if not page.get('primary'):raise ValueError(f'Page {i}: primary figure or no_figure_reason required.')
            for fig in [page['primary'],page.get('secondary')]:
                if not fig:continue
                if not fig.get('label') or not fig.get('pdf_page'):
                    raise ValueError(f'Page {i}: figure label and source PDF page are required.')
                path=(root/fig['image']).resolve()
                with Image.open(path) as im:im.verify()
        layout=layout_for(page,root) if not page.get('no_figure_reason') else 'single'
        if layout not in ['reference','stacked','single']:raise ValueError(f'Page {i}: unsupported layout {layout}')
        if layout=='reference' and not page.get('secondary'):
            raise ValueError(f'Page {i}: reference layout needs two figures; use single.')
        if layout=='single' and page.get('secondary'):
            raise ValueError(f'Page {i}: single layout cannot silently omit a secondary figure.')
        _,top,width=notes_box(layout)
        if not page.get('no_figure_reason') and not page.get('sections'):
            raise ValueError(f'Page {i}: include analysis sections, not just pictures.')
        if top-sections_height(page.get('sections',[]),width)<80:
            raise ValueError(f'Page {i}: analysis overflows. Shorten it or add an explicit continuation page.')
        if len(wrap(papers[ident]['title'],W-100,8))>3:
            raise ValueError(f'Page {i}: title footer needs more than three lines; adapt layout.')
        paper=papers[ident]
        citation=f'{paper["label"]} | {paper["journal"]} {paper["year"]}'
        if paper.get('doi'):citation+=' | DOI: '+paper['doi']
        if len(wrap(citation,W-90,9))>1:
            raise ValueError(f'Page {i}: shorten the source label or adapt the citation footer.')
    if covered!=set(papers):raise ValueError(f'Papers absent from detail pages: {sorted(set(papers)-covered)}')
    comp=spec.get('comparison',{})
    columns=comp.get('columns',[])
    if not 1<=len(columns)<=4:raise ValueError('Use 1–4 comparison columns besides the paper label.')
    rows=comp.get('rows',[])
    ids=[r['paper_id'] for r in rows]
    if len(ids)!=len(set(ids)) or set(ids)!=set(papers):
        raise ValueError('Comparison rows must cover every paper exactly once.')
    if not comp.get('synthesis'):raise ValueError('A cross-paper synthesis is required.')
    for row in rows:
        if len(row['cells'])!=len(columns):raise ValueError(f'{row["paper_id"]}: wrong comparison cell count.')
    all_text=json.dumps(spec,ensure_ascii=False)
    for face in ['C','B']:
        available=pdfmetrics.getFont(face).face.charWidths
        missing=sorted({ch for ch in all_text if ord(ch)>32 and ord(ch) not in available})
        if missing:raise ValueError(f'{face}: missing glyphs: {"".join(missing[:30])}')
    return papers


def header(c,title,subtitle):
    size=25
    while pdfmetrics.stringWidth(title,'B',size)>W-68 and size>20:size-=1
    block(c,title,34,H-43,W-68,size,font='B')
    subs=wrap(subtitle,W-68,11)
    if len(subs)>1:raise ValueError('Subtitle is too long; shorten it or move detail to the source footer.')
    block(c,subtitle,34,H-65,W-68,11,colour=MUTED)
    c.setStrokeColorRGB(.81,.85,.87);c.setLineWidth(.6);c.line(34,H-82,W-34,H-82)


def footer(c,paper,figures,num,total):
    source='；'.join(f'{f["label"]} · PDF p.{f["pdf_page"]}' for f in figures if f)
    if source:block(c,source,34,66,W-68,9,11,colour=MUTED)
    citation=f'{paper["label"]} | {paper["journal"]} {paper["year"]}'
    if paper.get('doi'):citation+=' | DOI: '+paper['doi']
    block(c,citation,34,50,W-90,9,11,colour=MUTED)
    block(c,paper['title'],34,34,W-100,8,10,colour=MUTED)
    c.setFont('C',9);c.drawRightString(W-34,22,f'{num}/{total}')


def detail(c,page,paper,root,num,total):
    figs=[page.get('primary'),page.get('secondary')]
    figure_labels='、'.join(f['label'] for f in figs if f)
    subtitle=page.get('subtitle') or f'{paper["journal"]} {paper["year"]}'+(' · 原文 '+figure_labels if figure_labels else '')
    header(c,page.get('heading',paper['label']),subtitle)
    layout=layout_for(page,root) if not page.get('no_figure_reason') else 'single'
    if page.get('no_figure_reason'):
        block(c,'未找到该维度的直接图证据',50,650,700,20,font='B')
        if len(wrap(page['no_figure_reason'],700,15))*22.5>480:
            raise ValueError('no_figure_reason too long; put detailed evidence limits in sections.')
        block(c,page['no_figure_reason'],50,610,700,15)
    elif layout=='reference':
        image(c,figs[0],root,34,85,440,H-185)
        image(c,figs[1],root,495,365,W-529,330)
    elif layout=='stacked':
        image(c,figs[0],root,34,415,745,305)
        if figs[1]:image(c,figs[1],root,34,88,745,305)
    else:
        image(c,figs[0],root,34,90,745,H-200)
    x,y,width=notes_box(layout)
    for section in page.get('sections',[]):
        y=block(c,section['heading'],x,y,width,13,font='B')-5
        y=block(c,section['text'],x,y,width,12,18)-18
    footer(c,paper,figs,num,total)
    c.showPage()


def matrix_plan(spec,papers):
    comp=spec['comparison'];columns=comp['columns']
    widths=[160]+[(W-68-160)/len(columns)]*len(columns)
    headings=['论文']+columns
    header_height=max(len(wrap(t,w-20,12,'B'))*18+20 for t,w in zip(headings,widths))
    rows=[]
    for row in comp['rows']:
        paper=papers[row['paper_id']]
        first=paper['label']
        if paper.get('doi'):first+='\n'+paper['doi']
        texts=[first]+list(row['cells'])
        height=max(len(wrap(t,w-20,11))*16.5+20 for t,w in zip(texts,widths))
        if height>H-190:raise ValueError(f'Matrix row {row["paper_id"]} too tall; shorten cells.')
        rows.append((texts,height))
    # Paginate complete rows. Do not reduce fonts or silently clip cells.
    pages=[];current=[];used=0;capacity=H-112-header_height-80
    for row in rows:
        if row[1]>capacity:
            raise ValueError('A comparison row cannot fit above the footer; shorten its cells.')
        if current and used+row[1]>capacity:pages.append(current);current=[];used=0
        current.append(row);used+=row[1]
    if current:pages.append(current)
    synth=comp['synthesis']
    available=H-112-header_height-sum(h for _,h in pages[-1])-28-26-80
    synth_height=sum(len(wrap(t,W-68,12))*18+15 for t in synth)
    separate=synth_height>available
    if separate and synth_height>H-200:raise ValueError('Synthesis is too long; edit it or explicitly paginate the analysis.')
    return widths,pages,separate


def comparison_pages(c,spec,papers,start,total,plan):
    widths,pages,separate=plan
    for index,rows in enumerate(pages):
        num=start+index
        header(c,'跨论文比较'+('（续）' if index else ''),'对比维度：'+spec['dimension'])
        y=H-112
        headings=['论文']+spec['comparison']['columns']
        hh=max(len(wrap(t,w-20,12,'B'))*18+20 for t,w in zip(headings,widths))
        c.setFillColorRGB(.94,.96,.97);c.rect(34,y-hh,W-68,hh,fill=1,stroke=0)
        x=34
        for text,w in zip(headings,widths):block(c,text,x+10,y-18,w-20,12,18,'B');x+=w
        y-=hh
        for texts,height in rows:
            x=34
            for text,w in zip(texts,widths):block(c,text,x+10,y-18,w-20,11,16.5);x+=w
            y-=height;c.setStrokeColorRGB(.81,.85,.87);c.setLineWidth(.5);c.line(34,y,W-34,y)
        if index==len(pages)-1 and not separate:
            y=block(c,'综合判断（本次比较分析）',34,y-28,W-68,14,font='B')-5
            for text in spec['comparison']['synthesis']:y=block(c,text,34,y,W-68,12,18)-15
        c.setFillColor(MUTED);c.setFont('C',9)
        c.drawString(34,25,'各单篇页列出对应图号、PDF 页码与 DOI；原图颜色含义分别保留。')
        c.drawRightString(W-34,25,f'{num}/{total}');c.showPage()
    if separate:
        header(c,'综合判断','对比维度：'+spec['dimension'])
        y=H-120
        for text in spec['comparison']['synthesis']:y=block(c,text,34,y,W-68,12,18)-15
        c.setFillColor(MUTED);c.setFont('C',9);c.drawRightString(W-34,25,f'{total}/{total}');c.showPage()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--spec',type=Path,required=True)
    ap.add_argument('--output',type=Path)
    ap.add_argument('--preview-dir',type=Path)
    ap.add_argument('--font');ap.add_argument('--bold-font')
    ap.add_argument('--check-only',action='store_true');ap.add_argument('--force',action='store_true')
    args=ap.parse_args();fonts=[font_file(args.font),font_file(args.bold_font,True)]
    path=args.spec.resolve();root=path.parent;spec=json.loads(path.read_text(encoding='utf-8'))
    papers=validate(spec,root);plan=matrix_plan(spec,papers)
    total=len(spec['pages'])+len(plan[1])+int(plan[2])
    # Header lengths are checked before opening an output, including matrix pages.
    if pdfmetrics.stringWidth('对比维度：'+spec['dimension'],'C',11)>W-68:
        raise ValueError('Comparison dimension is too long for a subtitle; use a concise label.')
    if args.check_only:
        print(f'Preflight passed: {len(papers)} papers, {total} planned pages. Visual/scientific review still required.');return
    if not args.output:raise ValueError('--output is required unless --check-only.')
    output=args.output.resolve();output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists() and not args.force:raise FileExistsError(f'{output}; use --force for authorized revisions.')
    pdftoppm=shutil.which('pdftoppm')
    if not pdftoppm:raise RuntimeError('pdftoppm is required to render final pages for review.')
    tmp=output.with_name('.'+output.stem+'.building.pdf')
    try:
        c=canvas.Canvas(str(tmp),pagesize=(W,H));c.setTitle(spec['title']);c.setAuthor('Paper figure comparison reading aid')
        for i,page in enumerate(spec['pages'],1):detail(c,page,papers[page['paper_id']],root,i,total)
        comparison_pages(c,spec,papers,len(spec['pages'])+1,total,plan);c.save();tmp.replace(output)
    finally:
        tmp.unlink(missing_ok=True)
    previews=args.preview_dir.resolve() if args.preview_dir else output.parent/(output.stem+'_预览')
    previews.mkdir(parents=True,exist_ok=True)
    subprocess.run([pdftoppm,'-scale-to','2000','-png',str(output),str(previews/'page')],check=True,
        stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    record={'output_pdf':str(output),'spec':str(path),'spec_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'page_count':total,'page_size_mm':[420,297],'fonts':fonts,'source_colours':'unchanged',
        'preview_dir':str(previews),'visual_review':'pending: inspect every final page at reading size',
        'layout_reference':'assets/reference.pdf, source selection was original PDF page 2'}
    output.with_suffix('.manifest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Created {output}: {total} pages. Review PNGs in {previews}')


if __name__=='__main__':
    main()
