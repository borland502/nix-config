# /// script
# requires-python = ">=3.11"
# dependencies = ["browser-use==1.0.12", "browser-harness==0.1.16"]
# ///
"""Collect bounded locator hints in a disposable Chromium without an LLM."""

import argparse
import asyncio
import contextlib
import io
import json
import os
import tempfile
from urllib.parse import urlsplit


def validate_url(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or "\\" in url
        or any(c.isspace() for c in url)
    ):
        raise ValueError("Use an HTTP(S) URL without credentials, query or fragment.")
    return url


def inspect_page(url, session):
    # The harness binds the daemon and owner when its helpers are imported.
    os.environ.update(session)
    from browser_harness import helpers

    if helpers.NAME != session["BU_NAME"] or helpers.OWNER != session["BH_OWNER"]:
        raise RuntimeError("Browser session mismatch")
    with contextlib.redirect_stdout(io.StringIO()):
        helpers.new_tab(url)
        info = helpers.page_info()
        if "dialog" in info:
            raise RuntimeError("Page requires interaction. Use Playwright.")
        controls = helpers.js("""
            Array.from(document.querySelectorAll(
                'button, a[href], input:not([type=hidden]), select, textarea, [role]'
            )).filter(el => el.getClientRects().length).slice(0, 30).map(el => ({
                tag: el.localName,
                role: el.getAttribute('role')?.slice(0, 40) || null,
                label: (el.getAttribute('aria-label') || el.labels?.[0]?.innerText ||
                        el.innerText || '').trim().slice(0, 80)
            }))
        """)
    return {"controls": controls}


async def discover(url, factory):
    browser = factory("chromium", headless=True)
    try:
        session = await browser.start()
        if not session.get("BU_NAME") or not session.get("BH_OWNER"):
            raise RuntimeError("No dedicated browser session")
        return await asyncio.to_thread(inspect_page, url, session)
    finally:
        await browser.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", type=validate_url)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="discovery-") as directory:
        # Do not inherit a personal browser endpoint, profile or model key.
        path = os.environ["PATH"]
        os.environ.clear()
        os.environ.update(
            PATH=path,
            HOME=directory,
            ANONYMIZED_TELEMETRY="false",
            BROWSER_USE_NO_UPDATE_CHECK="1",
        )
        os.chdir(directory)
        from browser_use import Browser

        print(json.dumps(asyncio.run(discover(args.url, Browser))))


if __name__ == "__main__":
    main()
