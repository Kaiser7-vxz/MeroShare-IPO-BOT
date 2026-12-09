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


async def execute_full_submission_pipeline(
    page: Page,
    account: Account,
    target_ipo_name: Optional[str],
    tracker: StateTracker,
) -> bool:
    """
    Execute end-to-end Proceed -> Transaction PIN -> Final Apply -> Server Confirmation pipeline.
    """
    try:
        # STEP 1: CLICK INITIAL PROCEED BUTTON ON FORM
        logger.info("[%s] [IPO] Attempting Proceed click...", account.name)
        proceed_btn = await page.query_selector(selectors.PROCEED_BUTTON)
        if not proceed_btn:
            logger.error("[%s] Proceed button missing at form stage", account.name)
            tracker.transition_to(ExecutionState.PROCEED_NOT_FOUND, "Proceed button missing")
            return False

        try:
            await proceed_btn.scroll_into_view_if_needed()
        except Exception:
            pass

        await proceed_btn.click()
        logger.info("[%s] [IPO] Click executed", account.name)
        tracker.transition_to(ExecutionState.PROCEED_CLICKED)

        # STEP 2: DETECT APPLICATION DETAILS PAGE & VERIFY IPO IDENTITY
        logger.info("[%s] [IPO] Waiting for Application Details page...", account.name)
        details_detected = False
        body_text = ""

        for _ in range(25):  # poll ~5s
            try:
                body_text = await page.evaluate("() => document.body.innerText || ''")
            except Exception:
                body_text = ""

            has_app_details = "application details" in body_text.lower()
            has_pin_text = "transaction pin" in body_text.lower()
            pin_input = await page.query_selector(selectors.TRANSACTION_PIN_INPUT)

            if has_app_details and (has_pin_text or pin_input is not None):
                details_detected = True
                break

            await asyncio.sleep(0.2)

        if not details_detected:
            logger.error("[%s] Proceed click executed, but Application Details view was NOT detected", account.name)
            tracker.transition_to(ExecutionState.PROCEED_NO_NAVIGATION, "No Application Details view")
            await capture_screenshot(page, account.name, "proceed_no_navigation")
            return False

        logger.info("[%s] [IPO] Application Details page detected", account.name)
        tracker.transition_to(ExecutionState.APPLICATION_DETAILS_DETECTED)

        # Verify IPO Identity in confirmation body text
        effective_ipo_name = (target_ipo_name or "").strip() or (tracker.selected_ipo_name or "").strip()
        if not effective_ipo_name:
            logger.error("[%s] [IPO] No IPO identity available for verification", account.name)
            tracker.transition_to(ExecutionState.UNEXPECTED_PAGE, "Missing IPO identity")
            await capture_screenshot(page, account.name, "missing_ipo_identity")
            return False

        identity_ok = match_ipo_name(effective_ipo_name, body_text)
        logger.info(
            "[%s] [IPO] IPO identity verification for '%s': %s",
            account.name,
            effective_ipo_name,
            "SUCCEEDED" if identity_ok else "FAILED",
        )
        if not identity_ok:
            logger.error("[%s] Expected IPO identity '%s' not verified on confirmation view", account.name, effective_ipo_name)
            tracker.transition_to(ExecutionState.UNEXPECTED_PAGE, f"Mismatched IPO identity: {effective_ipo_name}")
            await capture_screenshot(page, account.name, "unexpected_ipo_identity")
            return False

        tracker.transition_to(ExecutionState.IPO_IDENTITY_VERIFIED, f"Target: {effective_ipo_name}")

        # STEP 3: LOCATE TRANSACTION PIN FIELD
        pin_input = await page.query_selector(selectors.TRANSACTION_PIN_INPUT)
        if not pin_input:
            logger.error("[%s] [IPO] Transaction PIN field missing/invalid", account.name)
            tracker.transition_to(ExecutionState.TRANSACTION_PIN_NOT_FOUND, "PIN field missing")
            await capture_screenshot(page, account.name, "pin_field_missing")
            return False

        logger.info("[%s] [IPO] Transaction PIN field found", account.name)
        tracker.transition_to(ExecutionState.TRANSACTION_PIN_DETECTED)

        # STEP 4: LOAD & VALIDATE CONFIGURED PIN
        pin_value = str(account.pin or "").strip()
        if len(pin_value) != 4 or not pin_value.isdigit():
            logger.error("[%s] [IPO] Transaction PIN missing/invalid (Must be exactly 4 numeric digits)", account.name)
            tracker.transition_to(ExecutionState.TRANSACTION_PIN_INVALID, "PIN missing or invalid length")
            await capture_screenshot(page, account.name, "pin_invalid")
            return False

        # STEP 5: ENTER TRANSACTION PIN & DISPATCH EVENTS
        await pin_input.fill(pin_value)
        for evt in ("keydown", "keypress", "input", "keyup", "change", "blur"):
            try:
                await pin_input.dispatch_event(evt)
            except Exception:
                pass
        await page.wait_for_timeout(300)

        # Read back PIN length for verification
        entered_val = await pin_input.input_value()
        pin_verified = len(entered_val) == 4

        logger.info("[%s] [IPO] Transaction PIN valid: TRUE", account.name)
        logger.info("[%s] [IPO] Transaction PIN entered: ****", account.name)
        logger.info("[%s] [IPO] Transaction PIN verification: %s", account.name, "TRUE" if pin_verified else "FALSE")

        if not pin_verified:
            logger.error("[%s] PIN input readback verification failed (len=%d)", account.name, len(entered_val))
            tracker.transition_to(ExecutionState.TRANSACTION_PIN_INVALID, "PIN readback length mismatch")
            await capture_screenshot(page, account.name, "pin_readback_failed")
            return False

        tracker.transition_to(ExecutionState.TRANSACTION_PIN_ENTERED)

        # STEP 6: AUDIT FINAL APPLY/SUBMIT BUTTON
        logger.info("[%s] [IPO] Searching for final Apply/Submit button", account.name)
        await page.wait_for_timeout(500)

        final_btn = await page.query_selector(selectors.FINAL_APPLY_BUTTON)
        if not final_btn:
            # Fallback search for submit button in footer
            final_btn = await page.query_selector("div.card-footer button[type='submit']")

        btn_found = final_btn is not None
        btn_visible = False
        btn_enabled = False

        if final_btn:
            btn_visible = await final_btn.is_visible()
            btn_enabled = not (await final_btn.is_disabled())

        logger.info("[%s] [IPO] Final Apply/Submit button found: %s", account.name, "TRUE" if btn_found else "FALSE")
        logger.info("[%s] [IPO] Final button visible: %s", account.name, "TRUE" if btn_visible else "FALSE")
        logger.info("[%s] [IPO] Final button enabled: %s", account.name, "TRUE" if btn_enabled else "FALSE")

        if not btn_found:
            logger.error("[%s] Final Apply/Submit button not found on PIN view", account.name)
            tracker.transition_to(ExecutionState.FINAL_APPLY_NOT_FOUND, "Final Apply button missing")
            await capture_screenshot(page, account.name, "final_btn_missing")
            return False

        if not btn_enabled or not btn_visible:
            # Try re-dispatching PIN change event once
            logger.warning("[%s] Final Apply button disabled; re-triggering PIN change event...", account.name)
            await pin_input.dispatch_event("input")
            await pin_input.dispatch_event("change")
            await page.wait_for_timeout(500)
            btn_enabled = not (await final_btn.is_disabled())

        if not btn_enabled or not btn_visible:
            logger.error("[%s] [IPO] Validation errors: FOUND (Final Apply button remains disabled)", account.name)
            tracker.transition_to(ExecutionState.FINAL_APPLY_DISABLED, "Final Apply button disabled")
            await capture_screenshot(page, account.name, "final_btn_disabled")
            return False

        logger.info("[%s] [IPO] Validation errors: NONE", account.name)
        tracker.transition_to(ExecutionState.FINAL_APPLY_FOUND, "Final Apply button ready")

        # STEP 7: CLICK FINAL APPLY/SUBMIT BUTTON
        logger.info("[%s] [IPO] Attempting final Apply/Submit click", account.name)
        try:
            await final_btn.scroll_into_view_if_needed()
        except Exception:
            pass

        await final_btn.click()
        logger.info("[%s] [IPO] Final click executed", account.name)
        tracker.transition_to(ExecutionState.FINAL_APPLY_CLICKED)

        # STEP 8: WAIT & VERIFY SERVER CONFIRMATION
        logger.info("[%s] [IPO] Waiting for application confirmation...", account.name)

        confirmation_found = False
        is_success = False
        response_text = ""

        for _ in range(30):  # poll ~6s
            # Check popups / sweetalerts / toasts
            popup_el = await page.query_selector(selectors.SUCCESS_CONFIRMATION_POPUP)
            if popup_el and await popup_el.is_visible():
                txt = (await popup_el.inner_text()).strip()
                if txt:
                    response_text = txt
                    confirmation_found = True
                    break

            # Also check body text changes
            cur_body = await page.evaluate("() => document.body.innerText || ''")
            cur_body_lower = cur_body.lower()

            if any(k in cur_body_lower for k in ("application submitted", "successfully applied", "application report", "share application detail")):
                response_text = cur_body[:300]
                confirmation_found = True
                break

            await asyncio.sleep(0.2)

        if confirmation_found:
            txt_lower = response_text.lower()
            fail_keywords = ("error", "invalid pin", "incorrect pin", "already applied", "failed", "unsuccessful", "insufficient balance")
            has_fail = any(k in txt_lower for k in fail_keywords)

            if not has_fail:
                is_success = True

        if is_success:
            logger.info("[%s] [IPO] Application confirmation detected: TRUE", account.name)
            logger.info("[%s] [IPO] FINAL APPLICATION SUCCESSFUL | Message: %s", account.name, response_text[:120].replace('\n', ' '))
            tracker.transition_to(ExecutionState.APPLICATION_CONFIRMATION_DETECTED)
            tracker.transition_to(ExecutionState.APPLICATION_SUCCESS, f"Response: {response_text[:50]}")
            await capture_screenshot(page, account.name, "submission_success")
            return True
        else:
            fail_reason = response_text if confirmation_found else "Confirmation popup timeout"
            logger.error("[%s] [IPO] FINAL APPLICATION FAILED | Reason: %s", account.name, fail_reason[:150].replace('\n', ' '))
            tracker.transition_to(ExecutionState.APPLICATION_SUBMISSION_FAILED, fail_reason[:60])
            await capture_screenshot(page, account.name, "submission_failed")
            return False

    except Exception as exc:
        logger.error("[%s] Exception during full submission pipeline: %s", account.name, exc, exc_info=True)
        tracker.transition_to(ExecutionState.FINAL_APPLY_CLICK_FAILED, str(exc))
        await capture_screenshot(page, account.name, "submission_exception")
        return False


# Alias for backward compatibility
click_proceed_and_verify_pin_stage = execute_full_submission_pipeline
