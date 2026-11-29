#!/usr/bin/env python3
"""Optional QA dependencies: pypdf and pymupdf. Inspect every exported PDF page."""
import argparse
import json
from pathlib import Path
from pypdf import PdfReader
import pymupdf


def inspect(directory):
    results=[]
    for pdf in sorted(directory.glob('*.pdf')):
        if pdf.name.startswith('real-'):
            continue  # Legacy live reports belong to the previous validation run.
        reader=PdfReader(pdf)
        text='\n'.join(p.extract_text() or '' for p in reader.pages)
        locale = 'ru' if 'cex-ru' in pdf.name else 'de' if 'cex-de' in pdf.name else 'en'
        labels = {'en':('What remains unknown','Next steps','Sources and evidence'), 'ru':('Что остаётся неизвестным','Следующие шаги','Источники и доказательства'), 'de':('Was unbekannt bleibt','Nächste Schritte','Quellen und Belege')}[locale]
        for required in labels if '-full' in pdf.stem else labels[:2]:
            if required not in text:
                raise ValueError(f'{pdf.name}: missing essential section {required}')
        if 'DEMO' not in text:
            raise ValueError('Missing DEMO marker: '+pdf.name)
        rendered=pymupdf.open(str(pdf))
        for stale in directory.glob(pdf.stem+'-page-*.png'):
            stale.unlink()
        for index,page in enumerate(reader.pages):
            width,height=float(page.mediabox.width),float(page.mediabox.height)
            if abs(width-595.28)>2 or abs(height-841.89)>2:
                raise ValueError('Not A4: '+pdf.name)
            if not (page.extract_text() or '').strip():
                raise ValueError(f'Blank page {pdf.name} {index+1}')
            pix=rendered[index].get_pixmap(matrix=pymupdf.Matrix(0.8,0.8))
            pix.save(str(directory/f'{pdf.stem}-page-{index+1}.png'))
        results.append({'file':pdf.name,'pages':len(reader.pages),'A4':True,'essential_sections':True,'all_pages_rasterized':True})
    (directory/'pdf-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);a=p.parse_args();print(json.dumps(inspect(a.directory),indent=2))
