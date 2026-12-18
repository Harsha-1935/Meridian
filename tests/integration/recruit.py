from playwright.sync_api import expect
from playwright.sync_api import sync_playwright
import secrets

base = "http://127.0.0.1:8013"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    t = b.new_page(viewport={"width": 1440, "height": 960})
    t.set_default_timeout(7000)
    errors = []
    t.on("pageerror", lambda e: errors.append(str(e)))

    def press(name):
        t.get_by_role("button", name=name, exact=True).click()

    def nav(name):
        t.get_by_role("link", name=name, exact=True).first.click()

    def signup():
        email = secrets.token_hex(9) + "@example.org"
        pw = "aB!7" + secrets.token_urlsafe(20)
        t.goto(base + "/register")
        t.locator("#full_name").fill("Sample Recruiter")
        t.locator("#email").fill(email)
        t.locator("#password").fill(pw)
        t.locator("#confirm").fill(pw)
        t.locator("[name=terms]").check()
        press("Create account")
        t.wait_for_url(base + "/app/dashboard")
        return email, pw

    def logout():
        t.get_by_label("Profile menu").click()
        press("Log out")
        t.wait_for_url(base + "/login")

    def shot(name):
        t.wait_for_timeout(400)
        assert t.evaluate("document.documentElement.scrollWidth<=innerWidth")
        t.screenshot(path="docs/images/" + name + ".png")
        print(name)

    email, pw = signup()
    logout()
    t.locator("#email").fill(email)
    t.locator("#password").fill(pw)
    press("Sign in")
    nav("Job openings")
    press("New opening")
    t.locator("[name=Title]").fill("Data Engineer")
    t.locator("[name=Description]").fill(
        "Build and test data pipelines with SQL and Python."
    )
    t.locator("[name=Required]").fill("SQL, Python")
    press("Save opening")
    nav("Screen resumes")
    expect(t.locator("[name=Title]")).to_have_value("Data Engineer")
    press("Continue")
    t.locator("input[type=file]").set_input_files(
        ["sample_data/Alex.pdf", "sample_data/Sam.docx"]
    )
    press("Extract & review")
    press("Analyze resumes")
    t.get_by_text("Alex Example", exact=True).first.click()
    t.get_by_text("Delete profile").wait_for()
    print("Profile")
    nav("Pipeline")
    t.locator(".person").first.click()
    t.get_by_label("Review stage").select_option("Shortlisted")
    t.get_by_label("Recruiter note").fill("Verify project scope")
    press("Save review")
    t.get_by_text("Verify project scope", exact=False).first.wait_for()
    t.reload()
    t.locator(".person").filter(has_text="Shortlisted").first.wait_for()
    shot("Pipeline")
    t.locator(".person").filter(has_text="New").first.drag_to(
        t.locator(".board section").nth(1)
    )
    t.locator(".person").filter(has_text="Under Review").first.wait_for()
    t.locator(".person").filter(has_text="Shortlisted").first.click()
    press("Generate interview questions")
    t.get_by_text("Interview PDF").wait_for()
    nav("Reports")
    with t.expect_download() as dl:
        press("Export PDF")
    assert dl.value.path().read_bytes().startswith(b"%PDF")
    nav("Overview")
    t.get_by_label("Review status").select_option("Shortlisted")
    assert t.locator(".tiles h2").first.inner_text() == "1"
    press("Clear filters")
    shot("Insights")
    nav("Account")
    t.get_by_text("Recent account activity").wait_for()
    t.locator("[name=workspace]").fill("Hiring team")
    t.locator("[name=password]").fill(pw)
    press("Save account")
    t.get_by_text("Hiring team", exact=True).wait_for()
    logout()
    signup()
    nav("Pipeline")
    t.get_by_text("No matching applications.", exact=False).wait_for()
    assert t.locator(".person").count() == 0
    t.set_viewport_size({"width": 390, "height": 844})
    shot("PipelineMobile")
    assert not errors, errors
    print("Recruitment workflow OK")
