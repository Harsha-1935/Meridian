"""Use a throwaway local server, database and development mailbox only."""

import os, secrets, re
from pathlib import Path
from email import policy
from email.parser import BytesParser
from playwright.sync_api import sync_playwright

base = os.getenv("MERIDIAN_TEST_URL", "http://127.0.0.1:8013")
outbox = Path(os.environ["MERIDIAN_DEV_OUTBOX"])
assert base.startswith("http://127.0.0.1:")
email = secrets.token_hex(9) + "@example.org"
pw = "A1!b" + secrets.token_urlsafe(23)
new = "B9!a" + secrets.token_urlsafe(23)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    t = b.new_page(viewport={"width": 1440, "height": 960})
    t.set_default_timeout(9000)
    errors = []
    t.on("pageerror", lambda e: errors.append(type(e).__name__))

    def shot(name):
        t.wait_for_timeout(500)
        assert t.evaluate("document.documentElement.scrollWidth<=innerWidth")
        t.screenshot(path=f"docs/images/{name}.png")
        print(name)

    def press(name):
        t.get_by_role("button", name=name, exact=True).click()

    def fill(field, v):
        t.locator("#" + field).fill(v)

    def signout():
        t.get_by_label("Profile menu").click()
        press("Log out")
        t.wait_for_url(base + "/login")
        t.get_by_text("You have been signed out.").wait_for()

    t.goto(base + "/app/candidates")
    t.wait_for_url(base + "/login")
    shot("Login")
    press("Sign in")
    t.get_by_text("Enter a valid email address.").wait_for()
    press("Show password")
    assert t.locator("#password").get_attribute("type") == "text"
    press("Hide password")
    t.get_by_text("Create account").click()
    shot("Registration")
    press("Create account")
    t.get_by_text("Enter your full name.").wait_for()
    fill("full_name", "Sample Reviewer")
    fill("email", email)
    fill("password", pw)
    fill("confirm", pw)
    t.locator("[name=terms]").check()
    press("Create account")
    t.wait_for_url(base + "/app/dashboard")
    t.reload()
    t.get_by_text("Sample Reviewer", exact=True).first.wait_for()
    print("restored")
    t.get_by_role("link", name="New screening").last.click()
    t.get_by_label("Role template").select_option(label="Analytics Engineer")
    t.get_by_text("Mentions:", exact=False).wait_for()
    press("Continue")
    press("Use three sample resumes")
    press("Extract & review")
    press("Analyze resumes")
    t.get_by_text("Alex Example", exact=True).first.wait_for()
    print("authenticated screening completed")
    signout()
    fill("email", email)
    fill("password", pw)
    t.locator("[name=remember]").check()
    press("Sign in")
    t.wait_for_url(base + "/app/dashboard")
    signout()
    t.get_by_text("Forgot password?").click()
    shot("ForgotPassword")
    fill("email", email)
    press("Send reset link")
    t.get_by_role("status").wait_for()
    t.wait_for_timeout(500)
    for path in outbox.glob("*.eml"):
        msg = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
        if msg["To"] == email:
            link = re.search(r"http://[^\s]+", msg.get_body().get_content())[0]
            path.unlink()
            break
    else:
        raise AssertionError("No matching reset mail")
    t.goto(link)
    t.get_by_text("Choose a new password").wait_for()
    shot("ResetPassword")
    assert "#" not in t.url
    fill("password", new)
    fill("confirm", new)
    press("Reset password")
    t.wait_for_url(base + "/login")
    fill("email", email)
    fill("password", new)
    press("Sign in")
    t.wait_for_url(base + "/app/dashboard")
    signout()
    t.set_viewport_size({"width": 375, "height": 812})
    t.goto(base + "/login")
    t.get_by_text("Welcome back").wait_for()
    shot("LoginMobile")
    t.get_by_text("Create account").click()
    shot("RegisterMobile")
    assert not errors
    b.close()
    print("auth workflow passed")
