"""Exercise offline reports in Chromium and save browser results."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    events, requests, overflows = [], [], []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda err: events.append(str(err)))
        page.on('request', lambda req: requests.append(req.url) if req.url.startswith(('http:', 'https:')) else None)
        page.context.route('http*://**', lambda route: route.abort())
        page.goto(args.report.resolve().as_uri())
        page.wait_for_function('typeof cy !== "undefined" && cy')
        graph = page.evaluate('''() => {
            const nodes = cy.nodes(), edges = cy.edges();
            nodes.first().emit('tap');
            edges.first().emit('tap');
            return {nodes: nodes.length, edges: edges.length,
                    protocol_actions: dataset.nodes.filter(n => n.kind === 'protocol_action').length};
        }''')
        missing_links = page.evaluate('''() => Array.from(document.querySelectorAll('a[href^="#e-"]'))
            .map(a => a.hash).filter(h => !document.getElementById(h.slice(1)))''')
        before = graph['edges']
        page.locator('#investigation-details').evaluate('(item) => { item.open = true; }')
        page.locator('#since').fill('2099-01-01', timeout=5000)
        empty_graph = page.evaluate('cy.edges().length')
        page.locator('#since').fill('')
        restored = page.evaluate('cy.edges().length')
        for width in (1440, 390):
            page.set_viewport_size({'width': width, 'height': 900})
            for dark in (False, True):
                if page.evaluate("document.body.classList.contains('dark')") != dark:
                    page.locator('#theme').click()
                page.wait_for_timeout(150)
                if page.evaluate('document.documentElement.scrollWidth') > width:
                    overflows.append({'width': width, 'dark': dark})
                page.evaluate('scrollTo(0, 0)')
                page.screenshot(path=args.output / f'{width}-{dark}.png')
        browser.close()
    result = {'graph': graph, 'date_filter': [before, empty_graph, restored], 'broken_links': missing_links,
              'page_errors': events, 'external_requests': requests, 'overflow': overflows}
    (args.output / 'results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    if events or requests or overflows or missing_links or before <= 0 or empty_graph or restored != before:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
