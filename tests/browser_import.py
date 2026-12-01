"""Browser acceptance for the file workspace (run against a fresh file server)."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

base=os.getenv('AMIRA_TEST_URL','http://127.0.0.1:8767')
assets=Path(__file__).resolve().parents[1]/'frontend'/'public'
download_dir=Path(os.getenv('TMPDIR','.')).resolve()/'amira-downloads'
download_dir.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('AMIRA_CHROMIUM'),downloads_path=str(download_dir),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':390,'height':844},accept_downloads=True)
    page.goto(base+'/#imports')
    expect(page.get_by_role('heading',name='استيراد البيانات',exact=True)).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    screenshots=os.getenv('AMIRA_SCREENSHOTS')
    if screenshots:
        page.screenshot(path=str(Path(screenshots)/'07-import.png'),full_page=True)
    page.locator('input[type=file]').first.set_input_files(
        {'name':'bad.csv','mimeType':'text/csv','buffer':b'wrong_column\n1'})
    page.get_by_role('button',name='ارفع وافحص تلقائيًا').click()
    expect(page.get_by_role('alert')).to_contain_text('عمود مطلوب غير موجود')
    page.locator('input[type=file]').first.set_input_files(assets/'amira-sales-template.csv')
    page.locator('input[type=file]').nth(1).set_input_files(assets/'amira-catalog-template.csv')
    page.get_by_role('button',name='ارفع وافحص تلقائيًا').click()
    expect(page.get_by_role('progressbar')).to_have_attribute('value','3',timeout=120000)
    expect(page.get_by_text('تم فحص ٣ بند.',exact=False)).to_be_visible()
    if os.getenv('AMIRA_BROWSER_EXPECT_OLLAMA'):
        expect(page.get_by_text('وكانت ١ تقييمات صالحة',exact=False)).to_be_visible()
    if screenshots:
        page.screenshot(path=str(Path(screenshots)/'08-import-result.png'),full_page=True)
    report=page.get_by_role('link',name='تنزيل تقرير الفحص CSV')
    response=page.request.get(base+report.get_attribute('href'))
    assert response.ok and 'scanned,3' in response.text()
    assert 'attachment' in response.headers['content-disposition']
    with page.expect_download() as download:
        report.click()
    assert download.value.suggested_filename=='amira-quality-report.csv'
    page.reload()
    expect(page.get_by_text('تم فحص ٣ بند.',exact=False)).to_be_visible()
    page.goto(base+'/#imports')
    expect(page.get_by_role('button',name='افتح التقرير الحالي')).to_be_visible()
    page.get_by_role('button',name='افتح التقرير الحالي').click()
    expect(page.get_by_text('تم فحص ٣ بند.',exact=False)).to_be_visible()
    browser.close()
print('Chromium verified mobile CSV import, validation, automatic run, CSV report response, browser download action and reopening the workspace.')
