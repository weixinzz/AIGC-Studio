from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as w:
 b=w.chromium.launch(channel='msedge')
 for width in [1280,390,1440]:
  p=b.new_page(viewport={'width':width,'height':{390:844,1280:800,1440:900}[width]})
  p.set_default_timeout(2200)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto(Path(__file__).resolve().with_name('components.html').as_uri())
  assert not errors,errors
  assert p.evaluate('document.documentElement.scrollWidth') == width
  root=Path(__file__).resolve().parent
  p.screenshot(path=str(root/f'components-{width}.png'),full_page=True)
  if width==1280:p.locator('#actions').screenshot(path=str(root/'buttons.png'))
  for selector in ['#actions .signal','dialog .signal']:
   btn=p.locator(selector)
   assert btn.evaluate("b=>getComputedStyle(b).backgroundColor")=='rgb(49, 32, 82)'
   assert btn.evaluate("b=>getComputedStyle(b,'::before').backgroundColor")=='rgb(181, 255, 82)'
   btn.click()
  assert p.is_visible('#toast')
  print(width,'OK')
  p.click('#next')
  p.click('#reset')
  p.click('.pic button')
  p.keyboard.press('Escape')
  p.click('#overlays button:nth-child(2)')
  p.click('dialog .caution')
  p.fill('dialog textarea','镜头向右')
  p.click('dialog .caution')
  assert p.inner_text('#decision')=='待修改'
  p.click('#overlays button:first-child')
  p.fill('#subject','新项目')
  p.click('dialog .primary')
  assert '新项目' in p.inner_text('tbody')
  p.click('#load button')
  p.get_by_text('读取成功').wait_for()
  assert not errors,errors
  p.close()
 b.close()
