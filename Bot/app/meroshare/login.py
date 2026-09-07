import asyncio
import logging
from playwright.async_api import Page
from Bot.app.models import Account, ExecutionState
from Bot.app.meroshare.state_machine import StateTracker
from Bot.app.utils import selectors
from Bot.app.utils.screenshots import capture_screenshot

logger = logging.getLogger("meroshare_bot")


async def execute_login(page: Page, account: Account, tracker: StateTracker) -> bool:
    """Execute MeroShare login flow with validation and error detection."""
    tracker.transition_to(ExecutionState.LOGIN_STARTED, f"DP: {account.dp}")

    try:
        logger.info("[%s] Navigating to login page: %s", account.name, selectors.LOGIN_URL)
        await page.goto(selectors.LOGIN_URL, wait_until="networkidle")
        await page.wait_for_timeout(500)

        # Select DP via Select2
        logger.info("[%s] Selecting Depository Participant (DP)", account.name)
        dp_trigger = await page.wait_for_selector(selectors.DP_SELECT2_TRIGGER, timeout=10000)
        if not dp_trigger:
            logger.error("[%s] DP Select2 trigger element not found", account.name)
            tracker.transition_to(ExecutionState.LOGIN_FAILED, "DP trigger missing")
            await capture_screenshot(page, account.name, "login_dp_missing")
            return False

        await dp_trigger.click()
        await page.wait_for_timeout(300)

        search_input = await page.wait_for_selector(selectors.DP_SEARCH_INPUT, timeout=5000)
        if search_input:
            await search_input.fill(account.dp)
            await page.wait_for_timeout(400)

            # Look for matching option in select2 results
            options = await page.query_selector_all(selectors.DP_RESULT_OPTIONS)
            selected = False
            for opt in options:
                text = await opt.inner_text()
                if account.dp.lower() in text.lower():
                    await opt.click()
                    selected = True
                    logger.info("[%s] Selected DP option: %s", account.name, text.strip())
                    break

            if not selected:
                logger.warning("[%s] DP exact option match not clicked; pressing Enter key fallback", account.name)
                await page.keyboard.press("Enter")
        else:
            logger.warning("[%s] DP search field missing; fallback Enter key", account.name)
            await page.keyboard.press("Enter")

        await page.wait_for_timeout(300)

        # Fill credentials
        logger.info("[%s] Filling credentials", account.name)
        await page.fill(selectors.USERNAME_INPUT, account.username)
        await page.fill(selectors.PASSWORD_INPUT, account.password)

        # Submit form
        await page.click(selectors.LOGIN_SUBMIT_BUTTON)
        logger.info("[%s] Submitted login form, awaiting post-login response", account.name)

        # Check for immediate error popups vs successful navigation
        for _ in range(30):  # poll ~6 seconds
            # Check for login error alert
            err_el = await page.query_selector(selectors.LOGIN_ERROR_ALERT)
            if err_el and await err_el.is_visible():
                err_text = (await err_el.inner_text()).strip()
                logger.error("[%s] Login rejected by server: %s", account.name, err_text)
                tracker.transition_to(ExecutionState.LOGIN_FAILED, f"Alert: {err_text}")
                await capture_screenshot(page, account.name, "login_failed_alert")
                return False

            # Check for post-login dashboard / ASBA element
            pos_el = await page.query_selector(selectors.POST_LOGIN_INDICATOR)
            if pos_el and await pos_el.is_visible():
                tracker.transition_to(ExecutionState.LOGIN_SUCCESS, f"URL: {page.url}")
                logger.info("[%s] Login verified successfully!", account.name)
                return True

            await asyncio.sleep(0.2)

        # Final check for ASBA link or dashboard URL
        if "#/dashboard" in page.url or "#/asba" in page.url:
            tracker.transition_to(ExecutionState.LOGIN_SUCCESS, f"URL: {page.url}")
            return True

        logger.error("[%s] Login verification timed out without reaching dashboard", account.name)
        tracker.transition_to(ExecutionState.LOGIN_FAILED, "Timeout reaching post-login page")
        await capture_screenshot(page, account.name, "login_timeout")
        return False

    except Exception as exc:
        logger.error("[%s] Exception during login: %s", account.name, exc, exc_info=True)
        tracker.transition_to(ExecutionState.LOGIN_FAILED, str(exc))
        await capture_screenshot(page, account.name, "login_exception")
        return False
