from pathlib import Path
import re
from playwright.sync_api import sync_playwright
root = Path(__file__).resolve().parents[1]
out = root/'artifacts'
out.mkdir(exist_ok=True)
for p in (root/'frontend/src').rglob('*'):
    if p.suffix in {'.vue','.tsx','.css','.scss','.less'}:
        raw=p.read_text(encoding='utf-8-sig')
        if p.suffix in {'.css','.scss','.less'} or re.search(r'<style\b|(?:\s|:)style\s*=|!important|#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\(',raw,re.I):
            raise SystemExit(f'Check style boundary: {p}')
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    for w,h in [(1440,900),(1280,800),(390,844)]:
        t=browser.new_page(viewport={'width':w,'height':h})
        t.goto((root/'design/reference.html').as_uri())
        assert t.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert t.evaluate('Array.from(document.images).every(i=>i.naturalWidth)')
        assert t.locator('.candidate').count()==3
        assert t.locator('.primary').bounding_box()['y']<h
        if w==390:
            assert t.evaluate("Array.from(document.querySelectorAll('button')).every(b=>b.offsetHeight>=44)")
        t.screenshot(path=out/f'review-{w}.png')
        t.locator('.candidate button').last.click()
        assert t.locator('.primary').inner_text()=='确认选 C'
        t.close()
        print(w,'OK')
    browser.close()
