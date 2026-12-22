from pathlib import Path
from playwright.sync_api import sync_playwright
root = Path(__file__).resolve().parent
with sync_playwright() as w:
    browser = w.chromium.launch(channel="msedge")
    for width,height in [(1440,900),(1280,800),(390,844)]:
        page=browser.new_page(viewport=dict(width=width,height=height),device_scale_factor=1)
        page.set_default_timeout(3000)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto((root.parent/'projects-v3.html').as_uri())
        def capture(name):
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=str(root/f"{name}-{width}.png"),full_page=True)
        capture('list')
        page.locator('main .primary').first.click()
        capture('create')
        page.keyboard.press('Escape')
        page.locator('#rows button').first.click()
        for i,name in enumerate(['overview','scenes','roles']):
            page.locator('nav button').nth(i).click()
            assert page.locator('.tile').count()==[0,3,2][i]
            capture(name)
        def click(name):
            (page.locator('dialog[open]') if page.locator('dialog[open]').count() else page).get_by_role('button',name=name,exact=True).click()
        click('总览')
        click('查看规则')
        capture('rules')
        page.locator('dialog[open] select').select_option(index=1)
        assert '缺少' in page.locator('dialog[open]').inner_text()
        click('关闭')
        click('预览计划')
        assert '先处理' in page.locator('dialog[open]').inner_text()
        click('继续审稿')
        capture('review')
        page.fill('#feedback','保留动作，调整构图')
        click('打回修改')
        click('模拟 AI 回写修改稿')
        assert 'V3' in page.locator('dialog[open]').inner_text()
        click('通过')
        click('废弃')
        click('确认废弃')
        for _ in range(4):
            click('通过')
        assert '58 张' in page.locator('dialog[open]').inner_text()
        assert page.locator('dialog[open] .signal').inner_text()=='确认模拟提交'
        capture('plan')
        click('确认模拟提交')
        click('关闭')
        click('← 项目中心')
        page.check('#mine')
        assert page.locator('#rows tr').count()==3
        page.locator('main:visible .primary').click()
        page.fill('#theme','测试主题')
        click('创建项目')
        click('测试主题')
        click('场景 0')
        assert '暂无场景' in page.locator('#bodyPane').inner_text()
        assert not errors,errors
        print(width,'OK')
        page.close()
    browser.close()
