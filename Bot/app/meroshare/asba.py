import asyncio
import logging
from typing import Optional
from playwright.async_api import Page
from Bot.app.models import Account, ExecutionState
from Bot.app.meroshare.state_machine import StateTracker
from Bot.app.utils import selectors
from Bot.app.utils.helpers import match_ipo_name, extract_ipo_identity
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

        is_auto_mode = not (target_ipo_name and target_ipo_name.strip())
        if is_auto_mode:
            logger.info("[%s] Automatic selection mode activated (no --ipo specified)", account.name)
        else:
            logger.info("[%s] Manual selection mode activated for IPO: '%s'", account.name, target_ipo_name)

        items = await page.query_selector_all(selectors.ASBA_ITEMS_CONTAINER)
        logger.info("[%s] Number of IPO listings detected: %d", account.name, len(items))

        target_btn = None
        selected_ipo_name = ""
        already_applied = False
        saw_ineligible = False

        for idx, item in enumerate(items, start=1):
            text_content = await item.inner_text()
            clean_text = " ".join(text_content.split())
            if not clean_text:
                continue

            btn = await item.query_selector(selectors.APPLY_BUTTON)
            if not btn:
                btn = await item.query_selector("button")

            btn_text = (await btn.inner_text()).strip() if btn else ""
            ipo_label = extract_ipo_identity(text_content, btn_text) or clean_text[:100]
            logger.info(
                "[%s] Available IPO #%d: '%s' | Button: '%s'",
                account.name,
                idx,
                ipo_label,
                btn_text or "<none>",
            )

            if not is_auto_mode and not match_ipo_name(target_ipo_name, clean_text):
                continue

            if btn:
                is_apply = "apply" in btn_text.lower()
                is_disabled = await btn.is_disabled()
                if is_apply and not is_disabled:
                    logger.info(
                        "[%s] IPO #%d '%s' is eligible (enabled '%s' button)",
                        account.name,
                        idx,
                        ipo_label,
                        btn_text,
                    )
                    target_btn = btn
                    selected_ipo_name = ipo_label
                    break

                reason = (
                    f"button '{btn_text}' is disabled"
                    if is_apply and is_disabled
                    else f"button text '{btn_text}' indicates already applied or unavailable"
                )
                logger.info("[%s] IPO #%d '%s' is ineligible/skipped: %s", account.name, idx, ipo_label, reason)
                if not is_apply:
                    already_applied = True
                else:
                    saw_ineligible = True
                if not is_auto_mode:
                    selected_ipo_name = ipo_label
                    break
            else:
                logger.info(
                    "[%s] IPO #%d '%s' is ineligible/skipped: no Apply button available",
                    account.name,
                    idx,
                    ipo_label,
                )
                already_applied = True
                if not is_auto_mode:
                    selected_ipo_name = ipo_label
                    break

        if not target_btn:
            if already_applied:
                msg = (
                    f"IPO '{target_ipo_name or selected_ipo_name[:30]}' has already been applied or is unavailable for this account"
                    if not is_auto_mode
                    else "No eligible open IPOs available (all detected listings are already applied or unavailable)"
                )
                logger.info("[%s] %s", account.name, msg)
                tracker.transition_to(ExecutionState.ALREADY_APPLIED, msg)
                await capture_screenshot(page, account.name, "already_applied")
                return False

            if saw_ineligible:
                msg = "No eligible open IPOs available (Apply buttons disabled)"
                logger.info("[%s] %s", account.name, msg)
                tracker.transition_to(ExecutionState.INELIGIBLE_OR_CLOSED, msg)
                await capture_screenshot(page, account.name, "ineligible_or_closed")
                return False

            msg = f"No open IPO matching '{target_ipo_name}' available to apply" if not is_auto_mode else "No active open IPOs available"
            logger.error("[%s] %s", account.name, msg)
            tracker.transition_to(ExecutionState.IPO_NOT_FOUND, msg)
            await capture_screenshot(page, account.name, "ipo_not_found")
            return False

        tracker.selected_ipo_name = selected_ipo_name
        logger.info("[%s] Selected IPO: '%s'", account.name, selected_ipo_name)
        tracker.transition_to(ExecutionState.IPO_FOUND, selected_ipo_name[:50])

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
