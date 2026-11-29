#!/usr/bin/env python3
"""Examine the complex XRP PDFs and native status labels in Chromium."""
import argparse
import json
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from localization import catalog
from render_report import render


def inspect_pdfs(bundle, output):
    result = {}
    texts = {}
    for mode in ('summary', 'full'):
        rows = []
        with pymupdf.open(bundle / f'report-{mode}.pdf') as pdf:
            texts[mode] = '\n'.join(page.get_text() for page in pdf)
            for start in range(0, len(pdf), 9):
                sheet = Image.new('RGB', (960, 1404), '#cad1d8')
                draw = ImageDraw.Draw(sheet)
                for index, page in enumerate(pdf[start:start + 9]):
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(.50, .50), alpha=False)
                    image = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
                    x, y = 11 + index % 3 * 320, 23 + index // 3 * 468
                    sheet.paste(image, (x, y))
                    draw.text((x, y - 18), str(start + index + 1), fill='black')
                    blocks = [b for b in page.get_text('blocks') if b[6] == 0]
                    assert abs(page.rect.width - 595.28) < 2 and abs(page.rect.height - 841.89) < 2
                    assert page.get_text().strip() or page.get_images()
                    assert all(0 <= b[0] <= b[2] <= page.rect.width and 0 <= b[1] <= b[3] <= page.rect.height for b in blocks)
                    rows.append({'page': start + index + 1, 'characters': len(page.get_text().strip()),
                                 'images': len(page.get_images()), 'a4': True, 'text_within_page': True})
                sheet.save(output / f'{mode}-{start+1:02}.jpg', quality=87)
        result[mode] = rows
    assert 2 <= len(result['summary']) <= 5
    assert any(row['images'] for row in result['summary'])
    report = json.loads((bundle / 'investigation.json').read_text())
    common = (report['subject'], 'Insufficient data for a reliable assessment',
              'Unsubstantiated', 'The bounded chain review did not establish economic origin.')
    for value in common:
        assert all(value in text for text in texts.values()), value
    for value in ('Native protocol checks', 'Reviewed branches', 'Sources and evidence', 'Transaction timeline'):
        assert value in texts['full'], value
    for value in ('Native protocol checks', 'Reviewed branches', 'Sources and evidence', 'Economic provenance documentation'):
        assert value not in texts['summary'], value
    return result


def inspect_native_labels(output):
    report = json.loads((Path(__file__).with_name('fixtures') / 'xrp-receipt-report.json').read_text())
    cases = [('matched', True, 'confirmed'), ('pending', False, 'unconfirmed'),
             ('unavailable', True, 'unknown'), ('mismatch', False, 'unknown')]
    report['native_protocol_checks'] = [
        {'protocol_action_id': 'qa-'+status, 'protocol_txid': 'qa-tx-'+status,
         'status': status, 'confirmed': confirmed, 'limitations': [], 'evidence_ids': []}
        for status, confirmed, _ in cases]
    results = {}
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch()
        language = 'en'
        report['content_language'] = language
        _, ui = catalog(report, language)
        html = output / f'native-qa-{language}.html'
        pdf = output / f'native-qa-{language}.pdf'
        html.write_text(render(report, language, mode='diagnostic'), encoding='utf-8')
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.goto(html.resolve().as_uri())
        page.wait_for_function('typeof cy !== "undefined" && cy')
        page.evaluate("document.getElementById('print-mode').value='full'; printGraph();")
        page.pdf(path=str(pdf), format='A4', print_background=True)
        page.close()
        with pymupdf.open(pdf) as document:
            text = ' '.join(' '.join(p.get_text().split()) for p in document)
        for status, _, execution in cases:
            section = text.split('qa-tx-'+status, 1)[1]
            expected = f"{ui['native_status']}: {ui['native_status_'+status]} {ui['native_confirmation_status']}: {ui['execution_'+execution]}"
            assert section.startswith(' ' + expected), (language, status, section[:180])
        results[language] = {case[0]: case[2] for case in cases}
        browser.close()
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    results = {'pages': inspect_pdfs(args.bundle, args.output), 'native_labels': inspect_native_labels(args.output)}
    (args.output / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
