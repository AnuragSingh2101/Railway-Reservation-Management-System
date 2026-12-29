"""Optional Edge smoke check using only timetable data in a disposable SQLite database."""

import os
import secrets
import socket
import sys
import tempfile
import threading
import time
from datetime import date, timedelta
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        os.environ.update(TEMP=folder, TMP=folder, TMPDIR=folder)
        path = Path(folder).resolve() / "smoke.db"
        os.environ.update(APP_ENV="test", DATABASE_URL="sqlite:///" + path.as_posix(),
                          SECRET_KEY=secrets.token_urlsafe(48))
        from app.database import SessionLocal, engine
        from app.main import app
        from app.models.user import User
        import clean_data
        import import_data

        try:
            # Generate matching files in a private directory, never overwrite user data.
            clean_data.PROCESSED_DIR = Path(folder)
            import_data.DATA_DIR = Path(folder)
            clean_data.main()
            import_data.main()
            with engine.connect() as db:
                assert not db.exec_driver_sql("PRAGMA foreign_key_check").first()
                assert db.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
                assert db.exec_driver_sql("SELECT count(*) FROM seat_inventory").scalar_one() == 0
                source, destination = db.exec_driver_sql("""
                    SELECT a.station_code, b.station_code
                    FROM train_routes x JOIN train_routes y
                      ON x.train_id=y.train_id AND y.stop_number=x.stop_number+1
                    JOIN stations a ON a.id=x.station_id
                    JOIN stations b ON b.id=y.station_id
                    WHERE x.stop_number=2 AND a.station_code!=b.station_code
                    ORDER BY x.train_id LIMIT 1
                """).one()
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                port = listener.getsockname()[1]
                server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
                thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
                thread.start()
                try:
                    for _ in range(200):
                        if server.started:
                            break
                        time.sleep(.05)
                    if not server.started:
                        raise RuntimeError("Test server failed to start")
                    run_browser(f"http://127.0.0.1:{port}/ui/pages/", source, destination, SessionLocal, User)
                finally:
                    server.should_exit = True
                    thread.join(10)
        finally:
            engine.dispose()


def run_browser(base, source, destination, SessionLocal, User):
    email = "review@example.org"
    password = secrets.token_urlsafe(16)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "msedge"), headless=True)
        try:
            page = browser.new_page(viewport={"width": 375, "height": 812})
            page.set_default_timeout(12000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.on("dialog", lambda dialog: dialog.accept())
            page.on("response", lambda response: errors.append(
                f"HTTP {response.status} for {response.request.resource_type}"
            ) if response.status >= 400 else None)

            def check():
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url
                assert not errors, errors
                print(page.evaluate("innerWidth"), page.evaluate("location.pathname"))

            journey = (date.today() + timedelta(days=7)).isoformat()
            page.goto(base + "search.html")
            page.fill("#source", source)
            page.fill("#destination", destination)
            page.fill("#journey_date", journey)
            page.click("[type=submit]")
            page.locator('a[href^="booking.html"]').first.click()
            page.get_by_text("Continue to login", exact=True).click()
            page.locator('a[href^="register.html?"]').first.click()
            check()
            page.fill("#name", "Reviewer")
            page.fill("#email", email)
            page.fill("#password", password)
            page.click("[type=submit]")
            page.wait_for_url("**/login.html?*")
            page.fill('#email',email)
            page.fill('#password',password)
            page.click('[type=submit]')
            page.wait_for_url("**/booking.html?*")
            assert page.input_value("#source_station_code") == source
            assert page.input_value("#destination_station_code") == destination
            assert page.input_value("#journey_date") == journey
            check()
            page.goto(base + "../index.html")
            check()
            page.goto(base+'search.html')
            page.fill('#source',source)
            page.fill('#destination',destination)
            page.fill('#journey_date',(date.today()+timedelta(days=7)).isoformat())
            page.click('[type=submit]')
            page.locator('a[href^="train-details.html"]').first.wait_for()
            check()
            page.locator('a[href^="train-details.html"]').first.click()
            page.select_option('#travel_class', '3AC')
            page.click('#avail-form [type=submit]')
            page.locator('#avail-result .alert-success').wait_for()
            page.select_option("#travel_class", "Sleeper")
            assert not page.locator("#avail-result").inner_text().strip()
            page.select_option("#travel_class", "3AC")
            page.click("#avail-form [type=submit]")
            page.locator("#avail-result .alert-success").wait_for()
            check()
            page.click('a[href^="booking.html"]')
            assert page.input_value('#travel_class')=='3AC'
            assert page.input_value('#source_station_code')==source
            page.fill('[name=p_name]','Browser passenger')
            page.click('#add-passenger-btn')
            page.get_by_text('Remove passenger',exact=True).click()
            check()
            page.click('[type=submit]')
            page.wait_for_url('**/confirmation.html?*')
            page.get_by_text('Browser passenger').wait_for()
            check()
            pnr=page.url.split('pnr=')[1]
            page.goto(base+'pnr.html')
            page.fill('#pnr',pnr)
            page.click('[type=submit]')
            page.get_by_text('Browser passenger').wait_for()
            check()
            page.set_viewport_size({'width':1366,'height':768})
            page.goto(base+'my-bookings.html')
            page.locator('button[onclick^=cancelBooking]').first.click()
            page.get_by_text('CANCELLED',exact=True).first.wait_for()
            check()
            page.goto(base+'confirmation.html?pnr='+pnr)
            page.locator('.badge-cancelled').first.wait_for()
            check()
            page.goto(base+'admin.html')
            page.locator("main [role=alert]").wait_for()
            check()
            with SessionLocal.begin() as db:
                db.query(User).filter_by(email=email).one().role = "admin"
            page.goto(base+'login.html')
            page.fill('#email',email)
            page.fill('#password',password)
            page.click('[type=submit]')
            page.wait_for_url('**/index.html')
            page.goto(base+'admin.html')
            page.click('[data-tab=trains]')
            assert page.locator('[data-tab=trains]').get_attribute("aria-pressed") == "true"
            page.locator('#admin-trains tbody tr').first.wait_for()
            page.locator('#admin-trains nav button').last.click()
            page.locator('#admin-trains nav').get_by_text('Page 2').wait_for()
            check()
            page.click('[data-tab=stations]')
            page.locator('#admin-stations tbody tr').first.wait_for()
            check()
            page.set_viewport_size({'width':360,'height':800})
            check()
            page.goto(base+'register.html')
            check()
            page.goto(base+'login.html')
            check()
            page.goto(base+'search.html')
            page.fill('#source',source)
            page.fill('#destination',destination)
            page.click('[type=submit]')
            page.locator('a[href^="train-details.html"]').first.wait_for()
            check()
            print("Browser smoke check passed")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
