"""Automated browser refresher with login recovery.

This module launches a Selenium controlled browser session that
periodically refreshes a target page. If the refresh causes a redirect to
the login page (which typically happens when the session expires), the
script automatically fills in the login form and navigates back to the
protected resource.

The behaviour is configured through a JSON file. See `config.example.json`
for the available options.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


BrowserName = Literal["chrome", "edge", "firefox"]


@dataclass
class Config:
    """Runtime configuration loaded from JSON."""

    target_url: str
    login_url: str
    refresh_interval_seconds: int
    browser: BrowserName
    username: str
    password: str
    username_selector: str
    password_selector: str
    submit_selector: str
    wait_timeout_seconds: int = 30

    @staticmethod
    def from_file(path: Path) -> "Config":
        data = json.loads(path.read_text(encoding="utf-8"))
        return Config(
            target_url=data["target_url"],
            login_url=data.get("login_url", data["target_url"]),
            refresh_interval_seconds=data.get("refresh_interval_seconds", 60),
            browser=data.get("browser", "chrome"),
            username=data["username"],
            password=data["password"],
            username_selector=data["username_selector"],
            password_selector=data["password_selector"],
            submit_selector=data["submit_selector"],
            wait_timeout_seconds=data.get("wait_timeout_seconds", 30),
        )


def build_driver(browser: BrowserName) -> WebDriver:
    """Create a Selenium driver instance for the selected browser."""

    browser = browser.lower()
    if browser == "chrome":
        options = ChromeOptions()
        options.add_argument("--start-maximized")
        return webdriver.Chrome(options=options)
    if browser == "edge":
        options = webdriver.EdgeOptions()
        options.add_argument("--start-maximized")
        return webdriver.Edge(options=options)
    if browser == "firefox":
        options = webdriver.FirefoxOptions()
        options.add_argument("-start-maximized")
        return webdriver.Firefox(options=options)

    raise ValueError(f"Unsupported browser '{browser}'.")


def wait_for_element(driver: WebDriver, css_selector: str, timeout: int) -> None:
    WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, css_selector))
    )


def perform_login(driver: WebDriver, config: Config) -> None:
    """Fill in login form using CSS selectors from the config."""

    logging.info("Attempting to log in at %s", driver.current_url)
    wait_for_element(driver, config.username_selector, config.wait_timeout_seconds)
    user_input = driver.find_element(By.CSS_SELECTOR, config.username_selector)
    pass_input = driver.find_element(By.CSS_SELECTOR, config.password_selector)

    user_input.clear()
    user_input.send_keys(config.username)
    pass_input.clear()
    pass_input.send_keys(config.password)

    submit = driver.find_element(By.CSS_SELECTOR, config.submit_selector)
    submit.send_keys(Keys.RETURN)

    try:
        WebDriverWait(driver, config.wait_timeout_seconds).until(
            EC.url_contains(config.target_url)
        )
    except TimeoutException:
        logging.warning("Login did not redirect to the target page within the timeout.")


def refresh_loop(driver: WebDriver, config: Config) -> None:
    """Repeatedly refresh the target page and ensure the session remains active."""

    logging.info("Starting refresh loop for %s", config.target_url)
    while True:
        try:
            driver.refresh()
            WebDriverWait(driver, config.wait_timeout_seconds).until(
                EC.url_contains(config.target_url)
            )
            logging.debug("Refreshed %s", driver.current_url)
        except TimeoutException:
            logging.info("Redirect detected. Attempting to log in again.")
            if config.login_url:
                driver.get(config.login_url)
            perform_login(driver, config)
            if not driver.current_url.startswith(config.target_url):
                driver.get(config.target_url)

        time.sleep(config.refresh_interval_seconds)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.json"),
        help="Path to the configuration JSON file (default: config.json)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Set the logging verbosity",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    logging.basicConfig(level=args.log_level, format="%(asctime)s - %(levelname)s - %(message)s")

    if not args.config.exists():
        logging.error("Configuration file %s not found.", args.config)
        return 1

    config = Config.from_file(args.config)
    driver = build_driver(config.browser)
    driver.get(config.target_url)

    try:
        refresh_loop(driver, config)
    except KeyboardInterrupt:
        logging.info("Stopping refresh loop.")
    finally:
        driver.quit()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
