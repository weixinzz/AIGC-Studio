from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
out=root/'artifacts'
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 for w,h in [(1440,900),(1280,800),(390,844)]:
  t=b.new_page(viewport={'width':w,'height':h})
  t.set_default_timeout(3000)
  errors=[]
  t.on('pageerror',lambda e:errors.append(str(e)))
  t.goto((root/'design/index.html').as_uri())
  def nav(i):
   t.locator('.navlink').nth(i).click()
   t.wait_for_function('i=>p===i',arg=i)
  for i in range(8):
   nav(i)
   t.wait_for_function('Array.from(document.images).every(i=>i.naturalWidth)')
   assert t.evaluate('document.documentElement.scrollWidth<=innerWidth'),(i,w)
   assert t.locator('main h1').count()==1
   assert t.locator('main .primary').count()<=1
   assert not errors,errors
   if i==6: assert t.locator('.actions button').last.is_disabled()
   t.mouse.move(0,0)
   t.evaluate("async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images,x=>x.decode()));await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
   name=f'P0{i+1}-{w}.png'
   t.screenshot(path=out/name,full_page=True)
   baseline=root/'design/baseline'/name
   if not baseline.exists(): raise FileNotFoundError(name)
   if baseline.exists():
    from PIL import Image, ImageChops
    a,before=[Image.open(x).convert('RGB') for x in [out/name,baseline]]
    assert a.size==before.size and max(v for _,v in ImageChops.difference(a,before).getextrema())<=3,name
  if w==1440:
   nav(3);t.keyboard.press('1');nav(4);t.locator('.primary').click()
   t.wait_for_function('p===5 && d.queued===2')
   nav(6);t.locator('.candidate button').last.click();t.locator('.primary').click()
   nav(7);t.locator('.primary').click();t.wait_for_function("p===5 && d.extra===1")
   t.reload();assert t.evaluate("d.result==='选 C' && d.extra===1")
   nav(0);t.locator('.primary').click();t.locator('dialog input').fill('Demo');t.locator('dialog .primary').click()
   t.wait_for_function("p===1 && d.name==='Demo'")
  assert not errors,errors
  print(w,'8 pages OK')
  t.close()
 b.close()


