"""Run against a fresh isolated demo server. Optional AMIRA_SCREENSHOTS directory."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

base=os.getenv('AMIRA_TEST_URL','http://127.0.0.1:8765')
with sync_playwright() as p:
    launch={'args':['--no-sandbox']}
    if os.getenv('AMIRA_CHROMIUM'):
        launch['executable_path']=os.environ['AMIRA_CHROMIUM']
    browser=p.chromium.launch(**launch)
    desktop=browser.new_page(viewport={'width':1440,'height':1000},reduced_motion='reduce')
    errors=[]
    desktop.on('pageerror',lambda exc:errors.append(str(exc)))
    desktop.goto(base)
    expect(desktop.locator('html')).to_have_attribute('dir','rtl')
    expect(desktop.get_by_role('heading',name='أميرة السبوع من البيع للقرار')).to_be_visible()
    assert desktop.locator('.cloud').first.evaluate("(e) => getComputedStyle(e).animationName")=='none'
    assert desktop.locator('.welcome-logo').evaluate('(e) => e.complete && e.naturalWidth > 0')
    screenshots=os.getenv('AMIRA_SCREENSHOTS')
    if screenshots:
        desktop.screenshot(path=str(Path(screenshots)/'01-welcome.png'),full_page=True)
    desktop.get_by_role('button',name='الدخول إلى AMIRA OS').focus()
    desktop.keyboard.press('Enter')
    expect(desktop.get_by_role('heading',name='لوحة القيادة')).to_be_visible()
    expect(desktop.get_by_text('وضع تجريبي · بيانات اصطناعية')).to_be_visible()
    expect(desktop.get_by_role('heading',name='اتجاه المبيعات')).to_be_visible()
    if screenshots:
        desktop.screenshot(path=str(Path(screenshots)/'02-dashboard.png'),full_page=True)
    desktop.keyboard.press('Control+k')
    palette=desktop.get_by_role('dialog',name='انتقلي إلى مساحة عمل')
    expect(palette.get_by_role('textbox')).to_be_focused()
    palette.get_by_role('textbox').fill('التوأم')
    expect(palette.get_by_role('link')).to_have_count(1)
    desktop.keyboard.press('Escape')
    expect(palette).not_to_be_visible()
    desktop.get_by_role('button',name='تبديل حجم القائمة').click()
    expect(desktop.locator('.shell')).to_have_class('shell collapsed')
    desktop.get_by_role('button',name='تبديل حجم القائمة').click()
    assert 'collapsed' not in (desktop.locator('.shell').get_attribute('class') or '')
    desktop.get_by_label('من تاريخ').fill('2026-09-01')
    desktop.get_by_label('إلى تاريخ').fill('2026-09-01')
    desktop.get_by_role('button',name='تطبيق').click()
    expect(desktop.locator('.kpi').nth(1).locator('strong')).to_have_text('١')
    desktop.locator('.living-dock').get_by_role('link',name='جودة البيانات',exact=True).click()
    desktop.get_by_role('button',name='افحص بياناتي').click()
    if os.getenv('AMIRA_BROWSER_EXPECT_OLLAMA'):
        expect(desktop.get_by_text('Ollama جاهز',exact=True)).to_be_visible()
        expect(desktop.get_by_role('status',name='معالجة جارية')).to_be_visible(timeout=10000)
    expect(desktop.get_by_role('progressbar')).to_have_attribute('value','84',timeout=180000)
    if screenshots:
        desktop.screenshot(path=str(Path(screenshots)/'04-quality.png'),full_page=True)
    desktop.locator('.sidebar').get_by_role('link',name='مراجعة المطابقات').click()
    desktop.get_by_role('button',name='عرض الأدلة').first.click()
    expect(desktop.get_by_role('dialog')).to_be_visible()
    if os.getenv('AMIRA_BROWSER_EXPECT_OLLAMA'):
        expect(desktop.get_by_role('dialog').get_by_text('qwen2.5:3b',exact=False)).to_be_visible()
    if screenshots:
        desktop.screenshot(path=str(Path(screenshots)/'05-matching.png'),full_page=True)
    desktop.get_by_role('radio').first.check()
    desktop.get_by_label('سبب القرار').fill('مطابقة مؤكدة في اختبار العرض')
    desktop.get_by_role('button',name='اعتماد الربط').click()
    expect(desktop.get_by_text('تم اعتماد الرابط وتسجيل القرار')).to_be_visible()
    desktop.get_by_role('button',name='عرض الأدلة').first.click()
    desktop.get_by_label('سبب القرار').fill('اختبار قرار الرفض')
    desktop.get_by_role('button',name='رفض الاقتراح').click()
    expect(desktop.get_by_text('تم رفض الاقتراح وتسجيل القرار')).to_be_visible()
    desktop.locator('.sidebar').get_by_role('link',name='سجل التدقيق').click()
    expect(desktop.get_by_text('اختبار قرار الرفض')).to_be_visible()
    desktop.locator('.sidebar').get_by_role('link',name='التوأم الرقمي').click()
    expect(desktop.get_by_role('heading',name='أثر السيناريوهات على قيمة البيع')).to_be_visible()
    slider=desktop.get_by_role('slider').nth(3)
    old=desktop.locator('.metric').nth(1).inner_text()
    slider.focus()
    slider.press('Home')
    expect(desktop.locator('.metric').nth(1)).not_to_have_text(old)
    if screenshots:
        desktop.screenshot(path=str(Path(screenshots)/'03-twin.png'),full_page=True)
    for route,heading in [('products','دليل المنتجات'),('invoices','الفواتير والمبيعات'),('insights','تحليلات الأعمال'),
                          ('pricing','التسعير والربحية'),('customers','ولاء العملاء'),('treasury','تسوية الخزينة'),
                          ('forecast','التوقعات والشذوذ'),('system','حالة النظام')]:
        desktop.goto(base+'/#'+route)
        expect(desktop.get_by_role('heading',name=heading,exact=True)).to_be_visible()
        if route=='forecast':
            desktop.get_by_role('button',name='الوحدات المبيعة').click()
            expect(desktop.get_by_role('img',name='الوحدات المبيعة حسب اليوم')).to_be_visible()
    for width in (768,390):
        mobile=browser.new_page(viewport={'width':width,'height':844})
        mobile.goto(base+'/#dashboard')
        expect(mobile.get_by_role('heading',name='اتجاه المبيعات')).to_be_visible()
        assert mobile.evaluate('document.documentElement.scrollWidth === innerWidth')
        if screenshots and width==390:
            mobile.screenshot(path=str(Path(screenshots)/'06-mobile.png'),full_page=True)
        mobile.get_by_role('button',name='فتح القائمة').click()
        mobile.get_by_role('link',name='دليل المنتجات').click()
        expect(mobile.get_by_role('heading',name='دليل المنتجات')).to_be_visible()
        expect(mobile.get_by_role('button',name='فتح القائمة')).to_have_attribute('aria-expanded','false')
        mobile.get_by_role('button',name='صندوق هدية سماوي').click()
        expect(mobile.get_by_role('dialog')).to_be_visible()
        mobile.keyboard.press('Escape')
        expect(mobile.get_by_role('dialog')).to_have_count(0)
        mobile.goto(base)
        expect(mobile.locator('.cloud').first).to_have_count(1)
        assert mobile.locator('.cloud').first.evaluate("(e) => getComputedStyle(e).animationName")=='drift'
        mobile.close()
    motion=browser.new_page(viewport={'width':1440,'height':900})
    motion.goto(base)
    expect(motion.locator('.cloud').first).to_have_count(1)
    timing=motion.evaluate('''() => new Promise(resolve => {
      const times = [];
      let previous;
      function step(now) {
        if (previous !== undefined) times.push(now - previous);
        previous = now;
        if (times.length < 90) requestAnimationFrame(step);
        else {
          times.sort((a,b) => a-b);
          resolve({median:times[45],p95:times[85],over50:times.filter(x=>x>50).length});
        }
      }
      requestAnimationFrame(step);
    })''')
    print('Headless welcome animation frame intervals (ms), Linux environment:',timing)
    assert not errors,errors
    print('Chromium verified welcome, RTL, reduced motion, desktop/tablet/mobile navigation, date filter, review and audit, Digital Twin sliders, module routes and dialog keyboard use.')
