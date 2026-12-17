#!/usr/bin/env python3
"""Crop inspected scientific figures; retain source coordinates and QA previews."""
from pathlib import Path
from copy import deepcopy
import argparse, hashlib, json, math, re, shutil, subprocess
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--spec', type=Path, required=True)
    ap.add_argument('--out-dir', type=Path, required=True)
    ap.add_argument('--dpi', type=int, default=300)
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()
    if not 72 <= args.dpi <= 600:
        raise ValueError('DPI must be 72–600; extra DPI cannot restore source detail.')
    poppler = shutil.which('pdftoppm')
    if not poppler:
        raise RuntimeError('pdftoppm is required; locate bundled/system Poppler.')
    spec_path = args.spec.resolve()
    items = json.loads(spec_path.read_text(encoding='utf-8')).get('figures', [])
    if not items:
        raise ValueError('The figures list is empty.')
    root = spec_path.parent
    out = args.out_dir.resolve()
    figures, qa = out/'figures', out/'_qa'
    seen, tasks = set(), []
    # Preflight every item before writing any crop.
    for item in items:
        ident = item['id']
        if not re.fullmatch(r'[A-Za-z0-9_-]+', ident) or ident in seen:
            raise ValueError(f'Invalid or duplicate figure id: {ident}')
        seen.add(ident)
        src = (root/item['pdf']).resolve()
        if not src.is_file():
            raise FileNotFoundError(src)
        reader = PdfReader(src)
        number = item['page']
        if not isinstance(number, int) or not 1 <= number <= len(reader.pages):
            raise ValueError(f'{ident}: invalid 1-based PDF page.')
        page = deepcopy(reader.pages[number-1])
        if page.rotation:
            page.transfer_rotation_to_content()
        x0, y0, x1, y1 = map(float, page.mediabox)
        width, height = x1-x0, y1-y0
        box = item['bbox']
        if len(box) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in box):
            raise ValueError(f'{ident}: bbox must contain four finite point coordinates.')
        l, t, r, b = box
        if not 0 <= l < r <= width or not 0 <= t < b <= height:
            raise ValueError(f'{ident}: bbox {box} is outside the rotated {width}×{height} pt page.')
        dest = figures/(ident+'.png')
        if dest.exists() and not args.force:
            raise FileExistsError(f'{dest}; use --force only for authorized revisions.')
        if dest == src:
            raise ValueError('A source PDF must never be overwritten.')
        tasks.append((item, src, page, (x0, y0, x1, y1), dest))
    figures.mkdir(parents=True, exist_ok=True)
    qa.mkdir(parents=True, exist_ok=True)
    records = []
    for item, src, page, media, dest in tasks:
        ident = item['id']; x0, y0, x1, y1 = media
        width, height = x1-x0, y1-y0
        l, t, r, b = item['bbox']
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        source_render = qa/f'{digest[:12]}_p{item["page"]}.png'
        if not source_render.exists():
            subprocess.run([poppler, '-f', str(item['page']), '-l', str(item['page']),
                '-singlefile', '-scale-to', '1800', '-png', str(src), str(source_render.with_suffix(''))],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        with Image.open(source_render) as image:
            preview = image.convert('RGB')
        px, py = preview.width/width, preview.height/height
        preview_box = [l*px, t*py, r*px, b*py]
        ImageDraw.Draw(preview).rectangle(preview_box, outline='#D000A8', width=5)
        annotated = qa/(ident+'_cropbox.png')
        preview.save(annotated)
        # PDF coordinates have a bottom-left origin, unlike the public spec.
        clipped = [x0+l, y1-b, x0+r, y1-t]
        page.mediabox = RectangleObject(clipped)
        page.cropbox = RectangleObject(clipped)
        page.trimbox = RectangleObject(clipped)
        if '/Annots' in page:
            del page['/Annots']
        writer = PdfWriter(); writer.add_page(page)
        writer.add_metadata({'/Title': item.get('label', ident), '/Subject':f'{src.name}; PDF page {item["page"]}'})
        intermediate = qa/(ident+'_clip.pdf')
        with intermediate.open('wb') as stream:
            writer.write(stream)
        subprocess.run([poppler, '-r', str(args.dpi), '-singlefile', '-cropbox', '-png',
            str(intermediate), str(dest.with_suffix(''))], check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        with Image.open(dest) as final:
            dimensions = list(final.size)
        assert hashlib.sha256(src.read_bytes()).hexdigest() == digest
        records.append(dict(item, source_pdf=str(src), source_sha256=digest,
            coordinate_system='rotated MediaBox top-left, PDF points',
            source_page_size_points=[width, height], source_preview=str(source_render),
            source_preview_px=list(preview.size), annotated_preview=str(annotated),
            crop_box_pdf_bottom_left=clipped, output_png=str(dest), output_png_px=dimensions,
            dpi=args.dpi, intermediate_pdf=str(intermediate),
            visual_review='pending: inspect annotated source and final crop'))
        print(f'{ident}: {dimensions[0]}×{dimensions[1]} px', flush=True)
    manifest = out/'figures_manifest.json'
    manifest.write_text(json.dumps({'figures':records}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Manifest: {manifest}')


if __name__ == '__main__':
    main()
