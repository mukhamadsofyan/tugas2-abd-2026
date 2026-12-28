"""Membuka dashboard Streamlit agar tidak tertidur."""
import os
import sys
import time

from playwright.sync_api import sync_playwright

url = os.environ["STREAMLIT_URL"]

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    mulai = time.time()
    page.goto(url, timeout=60_000)

    while time.time() - mulai < 300:
        # Jika aplikasi tertidur, tekan tombol untuk membangunkannya
        tombol = page.get_by_role("button", name="get this app back up")
        if tombol.count() > 0:
            tombol.first.click()

        # Di Streamlit Cloud, aplikasi berada di dalam iframe
        if any(f.locator('[data-testid="stApp"]').count() for f in page.frames):
            print(f"Aplikasi tampil setelah {time.time() - mulai:.0f} detik.")
            page.wait_for_timeout(10_000)
            browser.close()
            sys.exit(0)
        page.wait_for_timeout(5_000)

    browser.close()
    sys.exit("Aplikasi tidak tampil dalam 300 detik.")
