"""Run only with a disposable local HTTPS admin and PUBLIC_ORIGIN=https://catalog.test."""

from pathlib import Path
import secrets, os
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit

api = "https://127.0.0.1:8443"
site = "https://catalog.test"
repo_root = Path(__file__).resolve().parents[1]


def route(r):
    url = r.request.url
    if url.startswith(site + "/") and urlsplit(url).path in ("/b2b.html","/en/b2b.html","/fa/b2b.html","/ar/b2b.html","/b2b-catalog.js"):
        path=urlsplit(url).path.lstrip("/")
        r.fulfill(content_type="application/javascript" if path.endswith(".js") else "text/html; charset=utf-8", body=(repo_root/path).read_text().replace("https://portal.toprakgrupglobal.com.tr", api))
    elif url.startswith(site + "/"):
        path = urlsplit(url).path.lstrip("/")
        allowed = {"index.html","site.js","styles.css","lojistik-depolama.html","logistics.css","logistics.js"} | {f"{l}/{name}" for l in ("en","fa","ar") for name in ("index.html","site.js","styles.css","lojistik-depolama.html")}
        local = Path(__file__).resolve().parents[1] / path
        if path.startswith("images/b2b/") and path.endswith(".webp") and local.is_file():
            r.fulfill(content_type="image/webp", body=local.read_bytes())
        elif path in allowed and local.is_file():
            mime = "application/javascript" if path.endswith(".js") else "text/css" if path.endswith(".css") else "text/html"
            r.fulfill(content_type=mime + "; charset=utf-8", body=local.read_text().replace("https://portal.toprakgrupglobal.com.tr", api) if path == "logistics.js" or path.endswith("lojistik-depolama.html") else local.read_text())
        else:
            r.abort()
    elif url.startswith(api + "/"):
        r.continue_()
    else:
        r.abort()


def submit(p, path, **values):
    if path:
        p.goto(api + path)
    for name, value in values.items():
        p.fill("[name=" + name + "]", value)
    with p.expect_navigation() as nav:
        p.locator("form button").last.click()
    assert nav.value.ok, (p.url, p.locator("body").inner_text()[:120])


with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None, args=["--no-sandbox"])

    errors = []

    def page():
        p = b.new_page(ignore_https_errors=True)
        p.context.grant_permissions(["local-network-access"], origin=site)
        p.route("**/*", route)
        p.set_default_timeout(5000)
        p.on("console", lambda m: print(m.text[:200]) if m.type == "error" else None)
        p.on("pageerror", lambda e: errors.append(str(e)) if "b2b" in p.url else None)
        return p

    def capture(tab, name):
        if os.getenv("B2B_SCREENSHOTS"):
            tab.screenshot(path=Path(os.environ["B2B_SCREENSHOTS"]) / (name + ".png"))

    # Logistics page: locale navigation, responsive layout, freight data handed to real RFQ.
    for lang in ("tr","en","fa","ar"):
        root = "" if lang == "tr" else lang + "/"
        for width in (375, 1100, 1440):
            lp = page()
            lp.set_viewport_size({"width":width,"height":850})
            lp.goto(site + "/" + root + "lojistik-depolama.html")
            assert lp.locator("html").get_attribute("lang") == lang
            assert lp.locator(".logistics-service").count() == 6
            assert lp.evaluate("document.documentElement.scrollWidth<=innerWidth"), (lang,width,lp.evaluate("Array.from(document.querySelectorAll(\'*\')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,15).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right])"))
            if width == 375:
                lp.locator("#menu").click()
            assert lp.locator('[data-n="logistics"]').is_visible()
            assert lp.locator('[data-n="logistics"]').get_attribute("href") == ("/lojistik-depolama.html" if lang=="tr" else "lojistik-depolama.html")
            if width == 375:
                lp.locator("#menu").click()
                with lp.expect_navigation() as nav:
                    lp.locator('a[href*="/b2b/logistics?lang="]').first.click()
                assert nav.value.ok, lp.url
                assert "/b2b/logistics" in lp.url
                assert lp.locator("html").get_attribute("lang") == lang
                assert lp.evaluate("document.documentElement.scrollWidth<=innerWidth")
                for key in ("origin","destination","cargo","weight","volume","packages","equipment","ready","company","email"):
                    assert lp.locator('[name="'+key+'"]').count() == 1
            lp.close()
    print("logistics layout and unified freight form ok")

    # Slow/disabled JavaScript must never hide local product photographs.
    offline = b.new_page(java_script_enabled=False, viewport={"width": 375, "height": 820})
    offline.route("**/*", route)
    offline.goto(site + "/b2b.html", wait_until="load")
    assert offline.locator("#catalog article").count() == 33
    assert offline.locator("#catalog article img").count() == 32
    assert offline.locator("#catalog img[loading=lazy]").count() == 30
    assert offline.locator("#catalog img[fetchpriority=high]").count() == 1
    assert offline.locator("#catalog img").first.evaluate("(img) => img.complete && img.naturalWidth > 0")
    assert "33 ürün" in offline.inner_text("#status")
    assert offline.locator("#catalog article a.catalog-quote").count() == 33
    assert offline.locator("#catalog article a.catalog-detail").count() == 33
    assert offline.evaluate("document.documentElement.scrollWidth<=innerWidth")
    offline.close()
    print("No JavaScript: 32 product images + project enquiry and 33 quote links, mobile viewport OK")

    # Each locale must be usable by a crawler without JavaScript.
    for lang in ("tr","en","fa","ar"):
        off = b.new_page(java_script_enabled=False, viewport={"width":375,"height":820})
        off.route("**/*", route)
        location = "/b2b.html" if lang=="tr" else "/"+lang+"/b2b.html"
        off.goto(site+location)
        assert off.locator("html").get_attribute("lang")==lang
        assert off.locator("link[rel=canonical]").get_attribute("href")=="https://toprakgrupglobal.com.tr"+location
        assert off.locator("link[hreflang]").count()==5
        assert off.locator("#catalog article").count()==33
        assert off.locator("#catalog article details p:nth-of-type(3)").count()==33
        assert off.locator("#catalog article a.catalog-detail").count()==33
        assert off.evaluate("document.documentElement.scrollWidth<=innerWidth")
        off.close()
    cold=page()
    cold.set_viewport_size({"width":375,"height":820})
    cors={"access-control-allow-origin":site}
    cold.route("**/api/public/content?*",lambda r:r.fulfill(status=503,headers=cors,json={}))
    ready_calls=[]
    def readiness(r):
        ready_calls.append(1)
        r.fulfill(status=503 if len(ready_calls)<2 else 200,headers=cors,json={"status":"starting" if len(ready_calls)<2 else "ok"})
    cold.route("**/api/public/ready",readiness)
    cold.goto(site+"/b2b.html")
    cold.locator("#search").fill("GPPS")
    cold.locator("article input").fill("24 ton")
    cold.locator("article button").first.click()
    assert cold.locator("#basketCount").inner_text()=="1"
    assert cold.locator("#quoteWhatsApp").get_attribute("href").startswith("https://wa.me/905054728985?text=")
    assert "24%20ton" in cold.locator("#quoteWhatsApp").get_attribute("href")
    assert cold.locator("#quoteMail").get_attribute("href").startswith("mailto:toprake363@gmail.com")
    cold.locator("#rfq").click()
    assert cold.locator("#quoteWait").is_visible()
    assert "GPPS" in cold.locator("#summary").input_value()
    cold.wait_for_url("**/b2b/rfq?lang=tr*",timeout=15000)
    cold.wait_for_selector('textarea[name="products"]')
    assert "GPPS 1540 — 24 ton" in cold.locator('textarea[name="products"]').input_value()
    assert len(ready_calls)>=2
    cold.close()
    print("Four no-JS locale pages, delayed backend, preserved basket and WhatsApp/email links OK")

    focused=page()
    focused.goto(site+"/en/b2b.html?q=GPPS%201540")
    assert focused.locator("#search").input_value()=="GPPS 1540"
    assert focused.locator("#catalog article").count()==1
    assert "GPPS" in focused.locator("#catalog article h2").inner_text()
    assert focused.locator("#catalog article a.catalog-detail").get_attribute("href")=="/en/gpps-1540.html"
    focused.close()
    p = page()
    p.add_init_script(
        """window.shift=0;new PerformanceObserver(l=>l.getEntries().forEach(e=>{if(!e.hadRecentInput)window.shift+=e.value})).observe({type:"layout-shift",buffered:true})"""
    )
    identity = secrets.token_hex(5)
    auth = dict(email=identity + "@example.com", password="browser-test-only")
    submit(p, "/b2b/register", company=identity, **auth)
    submit(p, "/b2b/login", **auth)
    for lang in ("tr", "en", "fa", "ar"):
        prefix = "" if lang == "tr" else lang + "/"
        p.goto(site + "/" + prefix + "index.html")
        assert p.locator(".hero .actions a").first.get_attribute("href").endswith("b2b.html?lang=tr" if lang=="tr" else "/"+lang+"/b2b.html")
        assert p.locator(".header-cta").get_attribute("href") == ("/b2b.html" if lang=="tr" else "/"+lang+"/b2b.html")
        p.locator(".hero .actions a").first.click()
        p.wait_for_selector("#catalog article")
        assert p.locator("html").get_attribute("lang") == lang
    for width in (1440, 375):
        p.set_viewport_size(dict(width=width, height=820))
        for lang in ("tr", "en", "fa", "ar"):
            p.goto(site + ("/b2b.html" if lang=="tr" else "/"+lang+"/b2b.html"))
            p.wait_for_selector("article")
            assert "yüklenemedi" not in p.inner_text("#status")
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                lang,
                width,
            )
            assert p.evaluate("document.documentElement.lang") == lang
            count = p.locator("#catalog article").count()
            assert count == 33, count
            assert p.locator("#catalog article img").count() == count - 1
            assert p.locator("#catalog details p:nth-of-type(2)").count() == count
            p.wait_for_load_state("networkidle")
            assert p.locator("#catalog article img").first.evaluate("(img) => img.complete && img.naturalWidth > 0")
            print(lang, width, "CLS", p.evaluate("window.shift"))
            if lang == "tr":
                capture(p, "katalog-" + str(width))
        print("catalog", width, "ok")
    p.locator("article input").first.fill("27 ton")
    p.locator("article button").first.click()
    p.reload()
    p.click("#rfq")
    p.wait_for_selector("textarea")
    assert "27 ton" in p.input_value("textarea") and not urlsplit(p.url).fragment
    assert p.locator("html").get_attribute("dir") == "rtl"
    assert p.input_value("[name=email]") == auth["email"]
    submit(p, None, company=identity, destination="Van")
    a = page()
    submit(a, "/admin/login", username="demo", password="local-demo-pass-123")
    # Independent CMR from the menu before a logistics order exists.
    a.set_viewport_size({"width":375,"height":850})
    a.goto(api+"/admin/logistics/cmr")
    assert a.get_by_role("heading",name="CMR İşlemleri").is_visible()
    a.get_by_role("link",name="+ Yeni CMR oluştur").click()
    for name,value in {"sender":"TEST İstanbul","consignee":"TEST Alıcı","carrier":"TEST Nakliyeci","plate":"TEST 65","cargo":"Çelik boru"}.items():
        a.locator("[name="+name+"]").fill(value)
    with a.expect_navigation() as cmr_nav:
        a.get_by_role("button",name="Taslağı kaydet").click()
    assert cmr_nav.value.ok, (a.url,a.locator("body").inner_text()[:500])
    a.get_by_role("link",name="PDF indir").wait_for(state="visible")
    with a.expect_navigation() as print_nav:
        a.get_by_role("link",name="Yazdırılabilir taslak").click()
    assert print_nav.value.ok
    a.locator(".cmr-print").wait_for(state="visible")
    assert a.locator(".cmr-print").get_by_text("TEST 65").is_visible()
    assert a.evaluate("document.documentElement.scrollWidth<=innerWidth")
    capture(a,"cmr-print-mobile")
    for width in (375,1440):
        a.set_viewport_size({"width":width,"height":850})
        a.goto(api+"/admin/logistics/cmr")
        assert a.get_by_text("TEST 65",exact=False).is_visible()
        assert a.evaluate("document.documentElement.scrollWidth<=innerWidth")
        capture(a,"cmr-archive-"+str(width))
    print("Independent CMR create, archive and mobile print OK")
    for width in (375, 1440):
        a.set_viewport_size({"width":width,"height":850})
        for view in ("shipments","carriers","vehicles","drivers"):
            a.goto(api + "/admin/logistics/operations?view="+view)
            assert a.get_by_role("heading",name="Lojistik Operasyonları").is_visible()
            assert a.evaluate("document.documentElement.scrollWidth<=innerWidth"), (width,view)
    a.set_viewport_size({"width":1440,"height":850})
    a.goto(api + "/admin/entries?kind=product")
    a.locator(".edit-entry").first.click()
    assert a.input_value("#entry-modal [name=entry_id]")
    a.locator("#entry-modal [name=body]").fill("Disposable browser technical data")
    a.get_by_role("button", name="Kaydet ve yayınla").click()
    a.locator(".edit-entry").first.click()
    assert a.input_value("#entry-modal [name=body]") == "Disposable browser technical data"
    a.goto(api + "/admin/b2b?view=tests")
    card = a.locator("article").filter(has_text=identity)
    card.locator("select").select_option("quoted")
    card.locator("button").click()
    a.goto(api + "/admin/b2b/orders")
    a.locator("article").filter(has_text=identity).locator("button").click()
    card.locator("select").select_option("shipped")
    card.locator("[name=vehicle]").fill("TEST-65")
    card.locator("[name=eta]").fill("2027-01-19")
    card.locator("button").click()
    card.locator("select").select_option("delivered")
    card.locator("button").click()
    for locale in ["ar", "fa", "en", "tr"]:
        for section in ["account", "orders"]:
            p.goto(api + "/b2b/" + section + "?lang=" + locale)
            assert p.locator("html").get_attribute("lang") == locale
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if section == "orders":
                assert "TEST-65" in p.inner_text("body")
                capture(p, "orders-" + locale)
    body = p.inner_text("body")
    assert all(v in body for v in ["TEST-65", "Yolda", "Teslim edildi", "2027-01-19"])
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    capture(p, "teslimat")
    # Create a disposable freight shipment and publish a manual location update.
    freight_company="TEST tracking "+identity
    submit(p,"/b2b/logistics?lang=tr",company=freight_company,origin="Van",destination="Mersin",cargo="Steel",weight="24000")
    a.goto(api+"/admin/b2b?view=tests")
    freight_card=a.locator("article").filter(has_text=freight_company)
    freight_card.locator("select").select_option("quoted")
    freight_card.locator("button").click()
    a.goto(api+"/admin/b2b/orders")
    a.locator("article").filter(has_text=freight_company).locator("button").click()
    a.goto(api+"/admin/logistics/tracking")
    a.get_by_role("link",name="Takibi yönet").click()
    a.locator("select[name=kind]").select_option("departed")
    a.locator("input[name=location]").fill("TEST Van, Türkiye")
    a.locator("input[name=eta]").fill("2027-01-15")
    a.get_by_role("button",name="Bildirimi kaydet").click()
    assert "TEST Van, Türkiye" in a.inner_text("body")
    p.goto(api+"/b2b/orders?lang=tr")
    p.get_by_role("link",name="Sevkiyat takibi",exact=True).click()
    track_url=p.url
    for width in (375,1440):
        p.set_viewport_size({"width":width,"height":850})
        a.set_viewport_size({"width":width,"height":850})
        assert a.evaluate("document.documentElement.scrollWidth<=innerWidth"), width
        for locale in ("tr","en","fa","ar"):
            p.goto(track_url.split("&lang=")[0]+"&lang="+locale)
            assert "TEST Van, Türkiye" in p.inner_text("body")
            assert "2027-01-15" in p.inner_text("body")
            assert p.locator("html").get_attribute("lang")==locale
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (width,locale)
    assert not errors, errors
    print("order delivered and manual shipment tracking ok")
    b.close()


