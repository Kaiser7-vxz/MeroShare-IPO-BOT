import logging
from datetime import datetime
from pathlib import Path
from typing import Optional
from playwright.async_api import Page
from Bot.app.config import LOGS_DIR

logger = logging.getLogger("meroshare_bot")


def _sanitize_name(name: str) -> str:
    return "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in name)


async def capture_screenshot(page: Page, account_name: str, step: str) -> Optional[Path]:
    """Capture a PNG screenshot of the current page state directly into LOGS_DIR."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_account = _sanitize_name(account_name)
    safe_step = _sanitize_name(step)
    filename = f"{safe_account}_{safe_step}_{timestamp}.png"
    filepath = LOGS_DIR / filename

    try:
        await page.screenshot(path=str(filepath), full_page=False, type="png")
        logger.info("[%s] Screenshot saved: %s", account_name, filepath.name)
        return filepath
    except Exception as exc:
        logger.warning("[%s] Screenshot capture failed for step '%s': %s", account_name, step, exc)
        return None
