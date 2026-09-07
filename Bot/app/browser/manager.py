import logging
from pathlib import Path
from playwright.async_api import async_playwright, Playwright, Browser, BrowserContext, Page

logger = logging.getLogger("meroshare_bot")


def guess_engine(executable_path: Optional[str]) -> str:
    if not executable_path:
        return "chromium"
    name = Path(executable_path).name.lower()
    if any(x in name for x in ("firefox", "zen", "librewolf", "waterfox")):
        return "firefox"
    return "chromium"


class BrowserManager:
    """Manages browser instance lifecycle and context isolation."""

    def __init__(self, executable_path: Optional[str] = None, headed: bool = False):
        self.executable_path = executable_path
        self.headed = headed
        self.engine = guess_engine(executable_path)
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None

    async def start(self) -> None:
        self.playwright = await async_playwright().start()
        launch_opts = {"headless": not self.headed, "slow_mo": 0}
        if self.executable_path:
            launch_opts["executable_path"] = self.executable_path

        if self.engine == "firefox":
            self.browser = await self.playwright.firefox.launch(**launch_opts)
        else:
            self.browser = await self.playwright.chromium.launch(**launch_opts)
        logger.debug("Browser started using engine: %s (headed=%s)", self.engine, self.headed)

    async def create_isolated_context(self, account_name: str) -> Tuple[BrowserContext, Page]:
        if not self.browser:
            raise RuntimeError("Browser is not started")

        context = await self.browser.new_context(
            viewport={"width": 1920, "height": 1080},
        )
        page = await context.new_page()
        return context, page

    async def stop_context(self, context: BrowserContext, account_name: str) -> None:
        try:
            await context.close()
        except Exception as exc:
            logger.debug("[%s] Context close note: %s", account_name, exc)

    async def close(self) -> None:
        if self.browser:
            await self.browser.close()
            self.browser = None
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None
