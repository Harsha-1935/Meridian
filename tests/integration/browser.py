from playwright.sync_api import sync_playwright
import os

p = sync_playwright().start()
b = p.chromium.launch(args=["--no-sandbox"])
t = b.new_page(viewport={"width": 1440, "height": 980})
t.set_default_timeout(20000)
errors = []
t.on("pageerror", lambda e: errors.append(str(e)))
t.on("console", lambda m: print(m.text[:150]) if m.type == "error" else None)
url = os.getenv("MERIDIAN_TEST_URL", "http://127.0.0.1:8000")
t.goto(url)


def snap(name):
    expected = {
        "Landing": "Alex Example",
        "Review": "Analyze resumes",
        "Rankings": "Alex Example",
        "Profile": "Evidence report",
        "Compare": "Overall match",
        "Skills": "Required coverage",
        "Dashboard": "Role insights",
        "Settings": "Save settings",
        "History": "All screenings",
        "Phone": "Alex Example",
        "Mobile": "Alex Example",
    }
    t.get_by_text(expected[name], exact=True).first.wait_for(state="attached")
    t.wait_for_timeout(1000)
    print(name, t.url, t.locator("body").inner_text()[-130:], errors)
    t.screenshot(path="docs/images/" + name + ".png")
    assert not errors
    assert t.evaluate("document.documentElement.scrollWidth<=innerWidth")


def click(s):
    t.get_by_text(s, exact=True).first.click()
    t.wait_for_timeout(420)


snap("Landing")
click("Explore demo")
click("Extract & review")
snap("Review")
click("Analyze resumes")
snap("Rankings")
click("Alex Example")
snap("Profile")
click("Candidate rankings")
t.get_by_role("checkbox").nth(0).check()
t.get_by_role("checkbox").nth(1).check()
click("Compare (2)")
snap("Compare")
click("Skill gap analysis")
snap("Skills")
click("Overview")
snap("Dashboard")
click("Settings")
click("Save settings")
t.get_by_text("Saved.", exact=False).wait_for()
snap("Settings")
click("Screening history")
snap("History")
click("View")
for x in ["CSV", "Excel"]:
    with t.expect_download() as d:
        t.get_by_role("button", name=x, exact=True).click()
    print(d.value.suggested_filename, d.value.path().stat().st_size)
t.set_viewport_size({"width": 390, "height": 844})
snap("Phone")
t.goto(url)
snap("Mobile")
b.close()
