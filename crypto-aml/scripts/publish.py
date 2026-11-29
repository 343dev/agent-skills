#!/usr/bin/env python3
"""Publish a validated portable evidence package, with optional Chromium PDF output."""
import argparse
import hashlib
import json
from pathlib import Path

from evidence_package import build_bundle, validate_package
from review import validation_issues


def publish(report, output, *, base_dir, pdf=False):
    # Validate before creating any user-facing artifact.
    from render_report import publication_issues
    issues = publication_issues(report) + validation_issues(report)
    if any(row['severity'] == 'ERROR' for row in issues):
        raise ValueError(json.dumps({'error': 'PUBLICATION_BLOCKED', 'issues': issues}))
    manifest = build_bundle(report, output, base_dir=base_dir)
    output = Path(output)
    validation = output / 'validation.json'
    validation.write_text(json.dumps({'issues': issues}, indent=2) + '\n', encoding='utf-8')
    instructions = output / 'REPRODUCE.md'
    instructions.write_text(
        '# Reproduce this report\n\n'
        'Use the same version of the crypto-aml Skill. Install requirements.txt.\n'
        'Validate this package with evidence_package.validate_package(Path("PACKAGE_DIR")).\n'
        'Render investigation.json with scripts/render_report.py from PACKAGE_DIR.\n'
        'Use a new output filename. Open report.html offline. Select Summary or Full, then print to PDF.\n\n'
        'Hashes detect changes to saved bytes. They do not authenticate the remote source.\n'
        'A replay of saved responses is not a new live investigation. API availability and data can change.\n',
        encoding='utf-8')
    files = [validation, instructions]
    pdf_error = None
    try:
        if pdf:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as runtime:
                browser = runtime.chromium.launch()
                try:
                    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
                    page.goto((output / 'report.html').resolve().as_uri())
                    page.wait_for_function('typeof cy !== "undefined" && cy')
                    for mode in ('summary', 'full'):
                        page.evaluate('(mode) => { document.getElementById("print-mode").value = mode; printGraph(); }', mode)
                        page.emulate_media(media='print')
                        target = output / ('report-' + mode + '.pdf')
                        page.pdf(path=str(target), format='A4', print_background=True)
                        files.append(target)
                finally:
                    browser.close()
    except Exception as error:
        pdf_error = type(error).__name__
        for mode in ('summary', 'full'):
            partial = output / ('report-' + mode + '.pdf')
            if partial not in files and partial.exists():
                partial.unlink()
    finally:
        # Keep a valid, inspectable HTML package if optional PDF export fails.
        for path in files:
            manifest['files'].append({'path': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size})
        manifest['files'].sort(key=lambda item: item['path'])
        (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    validate_package(output)
    if pdf_error:
        raise ValueError(json.dumps({'error': 'PDF_EXPORT_FAILED', 'package': str(output),
                                     'html_package_validated': True, 'reason': pdf_error}))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--base-dir', type=Path, required=True, help='Case directory that contains all saved evidence.')
    parser.add_argument('--pdf', action='store_true', help='Requires Python Playwright and its Chromium browser.')
    args = parser.parse_args()
    try:
        publish(json.loads(args.input.read_text(encoding='utf-8')), args.out, base_dir=args.base_dir, pdf=args.pdf)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(2, str(error) + '\n')
    print(json.dumps({'package': str(args.out), 'pdf_requested': args.pdf}))


if __name__ == '__main__':
    main()
