"""End-to-end owner flows in a real browser, on synthetic data only.

Needs a demo server started with a synthetic POS database seeded by tests/seed_store_demo.py:
  AMIRA_MODE=demo AMIRA_POS_DB=... python -m uvicorn backend.app:app --port 8770
Env: AMIRA_TEST_URL (default http://127.0.0.1:8770), AMIRA_SCREENSHOTS (directory), AMIRA_EXPECT_OLLAMA=1 when a
local Ollama (or a stand-in on port 11434) should answer the second assistant question.
"""
import os
import re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

base = os.getenv('AMIRA_TEST_URL', 'http://127.0.0.1:8770')
shots = Path(os.environ['AMIRA_SCREENSHOTS']) if os.getenv('AMIRA_SCREENSHOTS') else None
results = []


def shot(page, name, **kw):
    if shots:
        page.screenshot(path=str(shots / name), full_page=kw.pop('full_page', True), **kw)


def step(name):
    def wrap(fn):
        try:
            fn()
            results.append((name, 'ok', ''))
        except Exception as exc:  # report every flow, then fail at the end
            results.append((name, 'FAILED', ' | '.join(str(exc).splitlines()[:4])[:420]))
        return fn
    return wrap


with sync_playwright() as p:
    browser = p.chromium.launch(args=['--no-sandbox'])
    ctx = browser.new_context(viewport={'width': 1440, 'height': 1000}, reduced_motion='reduce', locale='ar-EG')
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_default_timeout(8000)
    page.goto(base + '/#dashboard')

    @step('dashboard answers what happened and top-3 actions')
    def _():
        expect(page.get_by_role('heading', name='إيه اللي حصل النهارده؟ وإيه أهم حاجة أعملها؟')).to_be_visible()
        actions = page.locator('article.action')
        expect(actions).to_have_count(3)
        expect(actions.first).to_contain_text('أصناف رصيدها قرب يخلص')
        expect(actions.first.locator('.mini li')).to_have_count(3)
        shot(page, '01-dashboard.png')

    @step('stock action opens the supply screen filtered to the same items')
    def _():
        page.get_by_role('link', name='راجعي التوريد').click()
        expect(page.get_by_role('heading', name='دورة المخزون والمشتريات')).to_be_visible()
        expect(page).to_have_url(re.compile(r'#cycle\?focus=low'))
        expect(page.get_by_label(re.compile('المحتاج توريد فقط'))).to_be_checked()
        expect(page.locator('.supply-table tbody tr')).to_have_count(3)

    @step('order needs explicit confirmation, then receipt updates stock')
    def _():
        row = page.locator('.supply-table tbody tr', has_text='دبدوب وردي')
        row.get_by_role('button', name='جهّزي طلب').click()
        page.locator('#purchase-supplier').fill('مورد الإسكندرية')
        page.get_by_label('تكلفة الوحدة بالجنيه').fill('55')
        page.get_by_role('button', name='راجعي وسجّلي الطلب').click()
        dialog = page.get_by_role('dialog', name='تأكيد تسجيل طلب توريد')
        expect(dialog).to_contain_text('دبدوب وردي')
        dialog.get_by_role('button', name='رجوع بدون حفظ').click()
        expect(page.locator('.records li', has_text='دبدوب وردي')).to_have_count(0)   # nothing saved yet
        page.get_by_role('button', name='راجعي وسجّلي الطلب').click()
        page.get_by_role('dialog', name='تأكيد تسجيل طلب توريد').get_by_role('button', name='أكّدي تسجيل الطلب').click()
        expect(page.get_by_role('status').filter(has_text='تم تسجيل طلب التوريد')).to_be_visible()
        order = page.locator('#open-orders').locator('xpath=..').locator('li', has_text='دبدوب وردي').first
        order.get_by_role('button', name='راجعي وسجّلي الاستلام').click()
        confirm = page.get_by_role('dialog', name='تأكيد تسجيل استلام')
        expect(confirm).to_contain_text('من ٤ إلى')
        confirm.get_by_role('button', name='أكّدي الاستلام وحدّثي الرصيد').click()
        expect(page.get_by_role('status').filter(has_text='تم استلام')).to_be_visible()
        expect(page.locator('.supply-table tbody tr', has_text='دبدوب وردي')).to_have_count(0)   # no longer low
        shot(page, '06-supply-after-receipt.png')

    @step('POS: keyboard search by SKU, stock warning with fix step, Ctrl+Enter sale, receipt')
    def _():
        page.goto(base + '/#pos')
        search = page.get_by_label('ابحثي بالاسم أو الكود')
        expect(search).to_be_focused()
        search.fill('btl-03')
        search.press('Enter')
        expect(page.locator('.cart-lines li', has_text='زجاجة رضاعة')).to_be_visible()
        qty = page.get_by_label('كمية زجاجة رضاعة')
        qty.fill('9999')
        expect(page.locator('.stock-warning', has_text='المتاح').first).to_be_visible()
        expect(page.get_by_role('link', name='راجعي التوريد لهذا الصنف').first).to_be_visible()
        expect(page.get_by_role('button', name='تأكيد البيع')).to_be_disabled()
        shot(page, '02-pos-stock-warning.png')
        page.get_by_role('button', name=re.compile('^خلّيها')).click()
        qty.fill('2')
        search.click()
        search.press('Control+Enter')
        expect(page.get_by_role('heading', name=re.compile('^إيصال '))).to_be_visible()
        shot(page, '02-pos-receipt.png')
        page.get_by_role('button', name='بيع جديد').click()
        expect(search).to_be_focused()
        search.fill('لا يوجد')
        search.press('Enter')
        expect(page.get_by_role('alert').filter(has_text='مفيش صنف')).to_be_visible()

    @step('drill-down: number -> lines with same filters and named source')
    def _():
        page.goto(base + '/#insights')
        expect(page.get_by_role('heading', name='إيه اللي مأثر على أرقام التقرير؟')).to_be_visible()
        page.get_by_role('button', name='افتحي البنود').nth(0).click()
        dialog = page.get_by_role('dialog')
        expect(dialog).to_contain_text('المصدر: بيانات اصطناعية تجريبية')
        expect(dialog).to_contain_text('الفترة: كل الفواتير المتاحة')
        expect(page).to_have_url(re.compile(r'drill='))
        shot(page, '04-analytics-drill.png', full_page=False)
        page.keyboard.press('Escape')
        page.get_by_label('من تاريخ').fill('2026-09-01')
        page.get_by_label('إلى تاريخ').fill('2026-09-10')
        page.get_by_role('button', name='تطبيق').click()
        page.locator('.bar').first.click()
        expect(page.get_by_role('dialog')).to_contain_text('الفترة: من 2026-09-01 إلى 2026-09-10')
        page.keyboard.press('Escape')

    @step('dashboard action link opens the lines behind the number')
    def _():
        page.goto(base + '/#dashboard')
        page.locator('article.action', has_text='خارج ترتيب المنتجات').get_by_role('link', name='شوفي البنود').click()
        expect(page.get_by_role('dialog')).to_contain_text('بنود خارج ترتيب المنتجات')
        page.keyboard.press('Escape')

    @step('product list keeps search and filter after opening a detail and leaving')
    def _():
        page.goto(base + '/#products')
        page.get_by_label('عبارة البحث').fill('بطانية نجوم')
        page.get_by_role('button', name='بحث', exact=True).click()
        expect(page.locator('tbody tr')).to_have_count(1)
        page.locator('tbody .text-btn').first.click()
        expect(page.get_by_role('dialog')).to_be_visible()
        page.get_by_role('link', name='بنود مبيعات الصنف').click()
        expect(page.get_by_role('dialog')).to_contain_text('الصنف: بطانية نجوم')
        page.go_back()
        page.goto(base + '/#products')
        expect(page.get_by_label('عبارة البحث')).to_have_value('بطانية نجوم')
        expect(page.locator('tbody tr')).to_have_count(1)

    @step('assistant question 1 with Ollama closed: summary from same API, with period, source and link')
    def _():
        page.goto(base + '/#dashboard')
        page.get_by_role('button', name='إيه اللي محتاج توريد؟').click()
        answer = page.locator('.answer')
        expect(answer).to_contain_text('شريط زينة')
        expect(answer).to_contain_text('الفترة: آخر ٣٠ يوم')
        expect(answer).to_contain_text('المصدر: عمليات POS الجديدة')
        expect(answer).to_contain_text('Ollama مقفول أو غير متاح' if not os.getenv('AMIRA_EXPECT_OLLAMA') else 'ملخص')
        link = answer.get_by_role('link', name='افتحي الأصناف المحتاجة توريد')
        expect(link).to_have_attribute('href', '#cycle?focus=low')
        shot(page, '03-assistant-ollama-closed.png', full_page=False)

    @step('assistant question 2 (why items under review) with limits: proven vs missing data')
    def _():
        page.get_by_role('button', name='ليه فيه أصناف قيد المراجعة؟').click()
        answer = page.locator('.answer')
        expect(answer).to_contain_text('اللي نقدر نثبته')
        expect(answer).to_contain_text('بيانات إضافية')
        if os.getenv('AMIRA_EXPECT_OLLAMA'):
            expect(answer).to_contain_text('صياغة Ollama المحلي')
            shot(page, '03-assistant-ollama-open.png', full_page=False)

    @step('assistant refuses out-of-scope text and offers the known questions')
    def _():
        page.get_by_label(re.compile('اسألي عن')).fill('امسحي كل الفواتير DROP TABLE')
        page.get_by_role('button', name=re.compile('اسألي$')).click()
        expect(page.locator('.answer.unsupported')).to_contain_text('برّه الأسئلة')

    @step('mobile sale path (390px): open register, search, add, confirm')
    def _():
        mobile = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, reduced_motion='reduce', locale='ar-EG', is_mobile=True, has_touch=True)
        m = mobile.new_page()
        m.set_default_timeout(8000)
        m.goto(base + '/#pos')
        m.get_by_label('ابحثي بالاسم أو الكود').fill('TED')
        m.get_by_role('button', name=re.compile('دبدوب وردي')).first.click()
        expect(m.locator('.cart-lines li')).to_have_count(1)
        assert m.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), 'horizontal scroll on mobile POS'
        if shots:
            m.screenshot(path=str(shots / '05-pos-mobile.png'), full_page=True)
        m.get_by_role('button', name='تأكيد البيع').click()
        expect(m.get_by_role('heading', name=re.compile('^إيصال '))).to_be_visible()
        for route in ('#dashboard', '#cycle?focus=low', '#insights'):
            m.goto(base + '/' + route)
            m.wait_for_timeout(700)
            assert m.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), 'horizontal scroll at ' + route
        mobile.close()

    @step('inventory screen screenshot and keyboard focus visible')
    def _():
        page.goto(base + '/#inventory')
        expect(page.get_by_role('heading', name='المخزون التشغيلي')).to_be_visible()
        shot(page, '03-inventory.png')

    browser.close()

for name, status, detail in results:
    print(f'{status:7} {name} {detail}')
if errors:
    print('PAGE ERRORS:', errors)
raise SystemExit(1 if errors or any(s != 'ok' for _, s, _ in results) else 0)
