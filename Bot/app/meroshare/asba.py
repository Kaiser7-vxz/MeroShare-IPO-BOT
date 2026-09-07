import asyncio
import logging
from typing import Optional
from playwright.async_api import Page
from Bot.app.models import Account, ExecutionState
from Bot.app.meroshare.state_machine import StateTracker
from Bot.app.utils import selectors
from Bot.app.utils.helpers import match_ipo_name
from Bot.app.utils.screenshots import capture_screenshot

logger = logging.getLogger("meroshare_bot")


async def navigate_and_open_ipo_form(
    page: Page,
    account: Account,
    target_ipo_name: Optional[str],
    tracker: StateTracker,
) -> bool:
    """Navigate to ASBA page, match requested IPO, check applied/ineligible state, and open application form."""
    try:
        logger.info("[%s] Navigating to ASBA section", account.name)

        asba_link = await page.query_selector(selectors.ASBA_NAV_LINK)
        if asba_link and await asba_link.is_visible():
            await asba_link.click()
        else:
            await page.goto(selectors.ASBA_URL, wait_until="networkidle")

        await page.wait_for_timeout(1000)

        try:
            await page.wait_for_selector(selectors.ASBA_ITEMS_CONTAINER, timeout=20000)
        except Exception:
            logger.error("[%s] ASBA items list container did not render", account.name)
            tracker.transition_to(ExecutionState.ASBA_FAILED, "ASBA items container missing")
            await capture_screenshot(page, account.name, "asba_load_failed")
            return False

        tracker.transition_to(ExecutionState.ASBA_LOADED, f"URL: {page.url}")

        items = await page.query_selector_all(selectors.ASBA_ITEMS_CONTAINER)
        logger.info("[%s] Found %d active issues in ASBA list", account.name, len(items))

        target_btn = None
        matched_title = ""
        already_applied = False
        ineligible = False

        for item in items:
            text_content = await item.inner_text()
            clean_text = " ".join(text_content.split())

            if not match_ipo_name(target_ipo_name, clean_text):
                continue

            matched_title = clean_text[:100]

            btn = await item.query_selector(selectors.APPLY_BUTTON)
            if not btn:
                btn = await item.query_selector("button")

            if btn:
                btn_text = (await btn.inner_text()).strip()
                logger.info("[%s] Found matched issue: '%s' | Button text: '%s'", account.name, matched_title[:50], btn_text)

                if "apply" in btn_text.lower():
                    target_btn = btn
                    break
                else:
                    already_applied = True
                    target_btn = btn
                    break
            else:
                logger.info("[%s] Issue matched '%s' but Apply button is unavailable (Already applied or Ineligible)", account.name, matched_title[:50])
                already_applied = True
                break

        if already_applied:
            msg = f"IPO '{target_ipo_name or matched_title[:30]}' has already been applied or is unavailable for this account"
            logger.info("[%s] %s", account.name, msg)
            tracker.transition_to(ExecutionState.ALREADY_APPLIED, msg)
            await capture_screenshot(page, account.name, "already_applied")
            return False

        if not target_btn:
            msg = f"No open IPO matching '{target_ipo_name}' available to apply" if target_ipo_name else "No active open IPOs available"
            logger.error("[%s] %s", account.name, msg)
            tracker.transition_to(ExecutionState.IPO_NOT_FOUND, msg)
            await capture_screenshot(page, account.name, "ipo_not_found")
            return False

        logger.info("[%s] Matched unapplied target IPO: %s", account.name, matched_title)
        tracker.transition_to(ExecutionState.IPO_FOUND, matched_title[:50])

        # Click Apply
        logger.info("[%s] Opening IPO application form...", account.name)
        await target_btn.click()

        try:
            await page.wait_for_selector(selectors.BANK_SELECT, timeout=20000)
            await page.wait_for_timeout(500)
            tracker.transition_to(ExecutionState.IPO_FORM_LOADED, f"Form URL: {page.url}")
            logger.info("[%s] IPO Application Form loaded successfully", account.name)
            return True
        except Exception:
            logger.error("[%s] Form element '#selectBank' failed to appear", account.name)
            tracker.transition_to(ExecutionState.FORM_NOT_LOADED, "Form timeout")
            await capture_screenshot(page, account.name, "form_load_timeout")
            return False

    except Exception as exc:
        logger.error("[%s] Exception during ASBA navigation / IPO selection: %s", account.name, exc, exc_info=True)
        tracker.transition_to(ExecutionState.ASBA_FAILED, str(exc))
        await capture_screenshot(page, account.name, "asba_exception")
        return False
