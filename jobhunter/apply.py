"""
Filling out an application form in a real browser -- but never submitting it.

Playwright drives an actual Chrome window: it clicks, types, and uploads files
exactly as you would. You watch it happen, check the result, and press Submit
yourself.
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

# The handful of fields that are identical on every Greenhouse form.
STANDARD_FIELDS = {
    "#first_name": "first_name",
    "#last_name": "last_name",
    "#email": "email",
    "#phone": "phone",
    "#country": "country",
}

# Never auto-answer these. They're voluntary demographic questions and they
# are yours alone to answer or skip.
NEVER_TOUCH = {
    "gender", "hispanic_ethnicity", "veteran_status", "disability_status",
    "race", "ethnicity", "sexual orientation", "disability", "veteran",
    "g-recaptcha-response",
}


def readable_fields(page):
    """Every visible input on the page, paired with the label a human sees."""
    return page.evaluate("""() => {
      const out = [];
      document.querySelectorAll('input, textarea').forEach(el => {
        if (el.type === 'hidden' || el.type === 'file' || el.type === 'submit') return;
        if (el.offsetParent === null) return;            // invisible
        let label = '';
        if (el.id) {
          const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
          if (l) label = l.innerText;
        }
        if (!label && el.closest('label')) label = el.closest('label').innerText;
        if (!label) label = el.getAttribute('aria-label') || '';
        out.push({
          id: el.id || '',
          label: label.trim().replace(/\\s+/g, ' ').toLowerCase(),
          value: el.value || '',
          // A React dropdown looks like a text input but is not one.
          dropdown: el.getAttribute('role') === 'combobox',
        });
      });
      return out;
    }""")


def answer_for(label, field_id, answers):
    """Find the configured answer whose key appears in this question's label."""
    if not label:
        return None
    if any(skip in label or skip in field_id for skip in NEVER_TOUCH):
        return None

    for key, value in answers.items():
        if key in label:
            return value or None
    return None


def shown_value(page, field_id):
    """What a human actually SEES for this field, not what .value says."""
    return page.evaluate("""(id) => {
        const el = document.getElementById(id);
        if (!el) return '';
        const box = el.closest('.select__control') || el.closest('[class*=control]');
        return (box ? box.innerText : el.value).trim().replace(/\\s+/g, ' ');
    }""", field_id)


def fill_dropdown(page, field_id, value):
    """
    A React dropdown needs click -> type -> wait for the list -> Enter.
    Just calling .fill() types into its search box and selects nothing,
    which looks like success and silently isn't.
    """
    box = page.locator(f"#{field_id}")
    box.click()
    page.wait_for_timeout(300)
    box.fill(value)
    page.wait_for_timeout(700)          # let the option list appear
    page.keyboard.press("Enter")
    page.wait_for_timeout(400)

    # Verify: did the visible value actually change?
    return value.lower() in shown_value(page, field_id).lower()


def fill_application(url, letter, profile, keep_open=True, headless=False):
    """
    Open the application page, fill in everything we can, and STOP.

    Returns a list of human-readable notes about what happened.
    """
    settings = profile["application"]
    answers = profile.get("application", {}).get("answers", {})
    notes = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless, slow_mo=120)
        page = browser.new_page(viewport={"width": 1280, "height": 1000})

        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)          # let the form finish rendering

        # --- 1. the always-the-same fields ---------------------------------
        for selector, key in STANDARD_FIELDS.items():
            value = settings.get(key, "")
            box = page.locator(selector)
            if value and box.count():
                try:
                    box.first.fill(value)
                    notes.append(f"filled {key}")
                except Exception:
                    notes.append(f"could not fill {key}")

        # --- 2. the resume upload ------------------------------------------
        resume = Path(settings.get("resume_path", ""))
        upload = page.locator("input#resume")
        if not resume.exists():
            notes.append(f"NO RESUME FILE at {resume} - attach it by hand")
        elif upload.count():
            upload.first.set_input_files(str(resume))
            page.wait_for_timeout(1500)
            notes.append(f"uploaded {resume.name}")

        # --- 3. the cover letter, typed in rather than uploaded ------------
        if letter:
            try:
                manual = page.get_by_role("button", name="Enter manually")
                if manual.count() > 1:
                    manual.nth(1).click()        # 0 is the resume, 1 the letter
                    page.wait_for_timeout(700)
                box = page.locator("textarea#cover_letter_text, textarea#cover_letter")
                if box.count():
                    box.first.fill(letter)
                    notes.append("pasted cover letter")
                else:
                    notes.append("no cover letter box found - paste it yourself")
            except Exception as error:
                notes.append(f"cover letter failed: {error}")

        # --- 4. the per-job custom questions, matched by label -------------
        for field in readable_fields(page):
            if field["value"]:
                continue                          # already filled, leave it
            reply = answer_for(field["label"], field["id"], answers)
            if not reply:
                continue

            question = field["label"][:45]
            try:
                if field["dropdown"]:
                    ok = fill_dropdown(page, field["id"], reply)
                    notes.append(f"{'chose' if ok else 'COULD NOT CHOOSE'}"
                                 f" '{reply}' for: {question}")
                else:
                    page.locator(f"#{field['id']}").first.fill(reply)
                    notes.append(f"typed '{reply[:24]}' into: {question}")
            except Exception as error:
                notes.append(f"FAILED on {question}: "
                             f"{type(error).__name__} {error}"[:110])

        # --- 5. hand it over. WE NEVER CLICK SUBMIT. -----------------------
        page.screenshot(path="data/last_application.png", full_page=True)

        if keep_open:
            print("\n" + "=" * 68)
            print("  The form is filled in. READ IT, fix anything wrong,")
            print("  then click 'Submit application' YOURSELF in the browser.")
            print("=" * 68)
            input("\n  Press Enter here when you're done to close the browser... ")

        browser.close()

    return notes
