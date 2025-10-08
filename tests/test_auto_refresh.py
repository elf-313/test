import json
import logging
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Provide lightweight stubs for the Selenium package when it is unavailable in
# the execution environment (for example, during CI without network access).
if "selenium" not in sys.modules:  # pragma: no cover - environment dependent
    selenium_module = types.ModuleType("selenium")

    webdriver_module = types.ModuleType("selenium.webdriver")
    chrome_module = types.ModuleType("selenium.webdriver.chrome")
    chrome_options_module = types.ModuleType("selenium.webdriver.chrome.options")
    edge_module = types.ModuleType("selenium.webdriver.edge")
    firefox_module = types.ModuleType("selenium.webdriver.firefox")
    common_module = types.ModuleType("selenium.common")
    common_exceptions_module = types.ModuleType("selenium.common.exceptions")
    webdriver_common_module = types.ModuleType("selenium.webdriver.common")
    by_module = types.ModuleType("selenium.webdriver.common.by")
    keys_module = types.ModuleType("selenium.webdriver.common.keys")
    remote_module = types.ModuleType("selenium.webdriver.remote")
    remote_webdriver_module = types.ModuleType("selenium.webdriver.remote.webdriver")
    support_module = types.ModuleType("selenium.webdriver.support")
    expected_conditions_module = types.ModuleType(
        "selenium.webdriver.support.expected_conditions"
    )
    ui_module = types.ModuleType("selenium.webdriver.support.ui")

    class _DummyOptions:
        def add_argument(self, *_args, **_kwargs):
            return None

    class _DummyDriver:
        pass

    class TimeoutException(Exception):
        pass

    class By:
        CSS_SELECTOR = "css selector"

    class Keys:
        RETURN = "\n"

    class WebDriverWait:
        def __init__(self, driver, timeout):
            self.driver = driver
            self.timeout = timeout

        def until(self, method):
            return method(self.driver)

    def presence_of_element_located(_locator):
        def _predicate(_driver):
            return True

        return _predicate

    def url_contains(_fragment):
        def _predicate(_driver):
            return True

        return _predicate

    webdriver_module.Chrome = _DummyDriver
    webdriver_module.Edge = _DummyDriver
    webdriver_module.Firefox = _DummyDriver
    webdriver_module.ChromeOptions = _DummyOptions
    webdriver_module.EdgeOptions = _DummyOptions
    webdriver_module.FirefoxOptions = _DummyOptions

    chrome_options_module.Options = _DummyOptions
    edge_module.Options = _DummyOptions
    firefox_module.Options = _DummyOptions

    remote_webdriver_module.WebDriver = _DummyDriver

    expected_conditions_module.presence_of_element_located = presence_of_element_located
    expected_conditions_module.url_contains = url_contains
    ui_module.WebDriverWait = WebDriverWait

    common_exceptions_module.TimeoutException = TimeoutException
    webdriver_common_module.by = by_module
    webdriver_common_module.keys = keys_module

    by_module.By = By
    keys_module.Keys = Keys

    selenium_module.webdriver = webdriver_module
    selenium_module.common = common_module

    sys.modules["selenium"] = selenium_module
    sys.modules["selenium.webdriver"] = webdriver_module
    sys.modules["selenium.webdriver.chrome"] = chrome_module
    sys.modules["selenium.webdriver.chrome.options"] = chrome_options_module
    sys.modules["selenium.webdriver.edge"] = edge_module
    sys.modules["selenium.webdriver.firefox"] = firefox_module
    sys.modules["selenium.common"] = common_module
    sys.modules["selenium.common.exceptions"] = common_exceptions_module
    sys.modules["selenium.webdriver.common"] = webdriver_common_module
    sys.modules["selenium.webdriver.common.by"] = by_module
    sys.modules["selenium.webdriver.common.keys"] = keys_module
    sys.modules["selenium.webdriver.remote"] = remote_module
    sys.modules["selenium.webdriver.remote.webdriver"] = remote_webdriver_module
    sys.modules["selenium.webdriver.support"] = support_module
    sys.modules["selenium.webdriver.support.expected_conditions"] = (
        expected_conditions_module
    )
    sys.modules["selenium.webdriver.support.ui"] = ui_module

from selenium.common.exceptions import TimeoutException

import auto_refresh


class TestConfig(unittest.TestCase):
    def test_from_file_uses_defaults(self) -> None:
        data = {
            "target_url": "https://example.com/app",
            "username": "user",
            "password": "pass",
            "username_selector": "#user",
            "password_selector": "#pass",
            "submit_selector": "button[type=submit]",
        }
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            json.dump(data, fh)
            tmp_path = Path(fh.name)

        try:
            config = auto_refresh.Config.from_file(tmp_path)
        finally:
            tmp_path.unlink()

        self.assertEqual(config.target_url, data["target_url"])
        self.assertEqual(config.login_url, data["target_url"])
        self.assertEqual(config.refresh_interval_seconds, 60)
        self.assertEqual(config.browser, "chrome")
        self.assertEqual(config.wait_timeout_seconds, 30)


class TestBuildDriver(unittest.TestCase):
    @patch("auto_refresh.webdriver.Chrome")
    @patch("auto_refresh.ChromeOptions")
    def test_build_driver_chrome(self, options_cls: MagicMock, chrome_cls: MagicMock) -> None:
        options_instance = MagicMock()
        options_cls.return_value = options_instance
        expected_driver = MagicMock()
        chrome_cls.return_value = expected_driver

        driver = auto_refresh.build_driver("chrome")

        self.assertIs(driver, expected_driver)
        options_instance.add_argument.assert_called_with("--start-maximized")
        chrome_cls.assert_called_once_with(options=options_instance)

    def test_build_driver_invalid(self) -> None:
        with self.assertRaises(ValueError):
            auto_refresh.build_driver("safari")


class TestPerformLogin(unittest.TestCase):
    @patch("auto_refresh.wait_for_element")
    @patch("auto_refresh.WebDriverWait")
    def test_perform_login_interacts_with_form(self, wait_cls: MagicMock, wait_for_element: MagicMock) -> None:
        config = auto_refresh.Config(
            target_url="https://example.com/app",
            login_url="https://example.com/login",
            refresh_interval_seconds=60,
            browser="chrome",
            username="user",
            password="pass",
            username_selector="#user",
            password_selector="#pass",
            submit_selector="button[type=submit]",
        )

        wait_instance = MagicMock()
        wait_cls.return_value = wait_instance

        user_input = MagicMock()
        pass_input = MagicMock()
        submit = MagicMock()

        driver = MagicMock()
        driver.find_element.side_effect = [user_input, pass_input, submit]
        driver.current_url = config.login_url

        auto_refresh.perform_login(driver, config)

        wait_for_element.assert_called_once_with(
            driver, config.username_selector, config.wait_timeout_seconds
        )
        user_input.clear.assert_called_once()
        user_input.send_keys.assert_called_once_with(config.username)
        pass_input.clear.assert_called_once()
        pass_input.send_keys.assert_called_once_with(config.password)
        submit.send_keys.assert_called_once()
        wait_cls.assert_called_with(driver, config.wait_timeout_seconds)
        wait_instance.until.assert_called()

    @patch("auto_refresh.wait_for_element")
    @patch("auto_refresh.WebDriverWait")
    def test_perform_login_handles_timeout(self, wait_cls: MagicMock, wait_for_element: MagicMock) -> None:
        config = auto_refresh.Config(
            target_url="https://example.com/app",
            login_url="https://example.com/login",
            refresh_interval_seconds=60,
            browser="chrome",
            username="user",
            password="pass",
            username_selector="#user",
            password_selector="#pass",
            submit_selector="button[type=submit]",
        )

        wait_instance = MagicMock()
        wait_instance.until.side_effect = TimeoutException()
        wait_cls.return_value = wait_instance

        driver = MagicMock()
        driver.find_element.side_effect = [MagicMock(), MagicMock(), MagicMock()]
        driver.current_url = config.login_url

        # Should not raise even if timeout occurs
        auto_refresh.perform_login(driver, config)


class TestMain(unittest.TestCase):
    def test_main_missing_config(self) -> None:
        result = auto_refresh.main(["--config", "missing.json"])
        self.assertEqual(result, 1)

    @patch("auto_refresh.refresh_loop")
    @patch("auto_refresh.build_driver")
    @patch("auto_refresh.Config.from_file")
    def test_main_happy_path(self, from_file: MagicMock, build_driver: MagicMock, refresh_loop: MagicMock) -> None:
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            config_path = fh.name

        config = MagicMock()
        config.browser = "chrome"
        config.target_url = "https://example.com/app"
        from_file.return_value = config

        driver = MagicMock()
        build_driver.return_value = driver

        refresh_loop.side_effect = KeyboardInterrupt

        try:
            result = auto_refresh.main(["--config", config_path, "--log-level", "DEBUG"])
        finally:
            Path(config_path).unlink()

        self.assertEqual(result, 0)
        build_driver.assert_called_once_with(config.browser)
        driver.get.assert_called_once_with(config.target_url)
        driver.quit.assert_called_once()
        refresh_loop.assert_called_once_with(driver, config)


if __name__ == "__main__":
    logging.basicConfig(level="DEBUG")
    unittest.main()
