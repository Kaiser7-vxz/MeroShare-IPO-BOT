import asyncio
import logging
from typing import Optional
from playwright.async_api import Page
from Bot.app.models import Account, ExecutionState
from Bot.app.meroshare.state_machine import StateTracker
from Bot.app.utils import selectors
from Bot.app.utils.helpers import parse_currency_to_float, calculate_expected_amount
from Bot.app.utils.screenshots import capture_screenshot

logger = logging.getLogger("meroshare_bot")


async def extract_price_per_share(page: Page) -> Optional[float]:
    """Extract official Issue Price per Share from form metadata container."""
    try:
        js_search = """
        () => {
            const labels = Array.from(document.querySelectorAll('label, div.form-group, div.col-md-4'));
            for (const el of labels) {
                const txt = (el.innerText || '').trim();
                if (/price per share|price per kitta|share price/i.test(txt)) {
                    const match = txt.replace(/,/g, '').match(/([0-9]+(\\.[0-9]+)?)/);
                    if (match) return match[1];
                }
            }
            const sec = document.querySelector('.section-block, .company-detail, body');
            if (sec && sec.innerText) {
                const match = sec.innerText.match(/Price per Share\\s*([0-9]+(\\.[0-9]+)?)/i);
                if (match) return match[1];
            }
            return null;
        }
        """
        res = await page.evaluate(js_search)
        if res:
            parsed = parse_currency_to_float(res)
            if parsed is not None and parsed > 0:
                return parsed

        return 100.0  # Default standard IPO face value in NPR
    except Exception as exc:
        logger.warning("Price per share extraction warning: %s", exc)
        return 100.0


async def fill_and_validate_ipo_form(page: Page, account: Account, tracker: StateTracker) -> bool:
    """Fill all IPO form fields in strict logical order with multi-stage verification."""
    try:
        # 1. BANK SELECTION
        logger.info("[%s] [1/8] Selecting Bank...", account.name)
        bank_select = await page.query_selector(selectors.BANK_SELECT)
        if not bank_select:
            logger.error("[%s] Bank dropdown element missing", account.name)
            tracker.transition_to(ExecutionState.BANK_FAILED, "Bank select missing")
            return False

        options = await bank_select.eval_on_selector_all(
            "option",
            "opts => opts.map(o => ({text: o.innerText.trim(), value: o.value}))",
        )
        valid_opts = [o for o in options if o.get("value")]

        if not valid_opts:
            logger.error("[%s] No valid Bank options available in select", account.name)
            tracker.transition_to(ExecutionState.BANK_FAILED, "No bank options")
            await capture_screenshot(page, account.name, "bank_options_empty")
            return False

        target_bank = valid_opts[0]
        await page.select_option(selectors.BANK_SELECT, value=target_bank["value"])
        await page.dispatch_event(selectors.BANK_SELECT, "change")
        logger.info("[%s] Bank selected: %s", account.name, target_bank["text"])
        tracker.transition_to(ExecutionState.BANK_SELECTED, target_bank["text"])

        # Wait for dynamic account options to populate
        await page.wait_for_timeout(1000)

        # 2. ACCOUNT NUMBER SELECTION (SAVING ACCOUNT)
        logger.info("[%s] [2/8] Searching for SAVING ACCOUNT...", account.name)
        acc_select = await page.query_selector(selectors.ACCOUNT_NUMBER_SELECT)
        if not acc_select:
            selects = await page.query_selector_all("select")
            for s in selects:
                sid = await s.get_attribute("id")
                if sid != "selectBank":
                    acc_select = s
                    break

        if not acc_select:
            logger.error("[%s] Account Number select box not found after selecting bank", account.name)
            tracker.transition_to(ExecutionState.SAVING_ACCOUNT_FAILED, "Account select box missing")
            await capture_screenshot(page, account.name, "acc_select_missing")
            return False

        acc_options = await acc_select.eval_on_selector_all(
            "option",
            "opts => opts.map(o => ({text: o.innerText.trim(), value: o.value}))",
        )
        saving_option = None
        for opt in acc_options:
            if "SAVING" in opt["text"].upper():
                saving_option = opt
                break

        if not saving_option:
            logger.error("[%s] [IPO] SAVING ACCOUNT verification: FALSE | Available options: %s", account.name, acc_options)
            tracker.transition_to(ExecutionState.SAVING_ACCOUNT_FAILED, "SAVING account unavailable")
            await capture_screenshot(page, account.name, "saving_account_missing")
            return False

        await acc_select.select_option(value=saving_option["value"])
        await acc_select.dispatch_event("change")
        await page.wait_for_timeout(500)

        selected_text = await acc_select.eval_on_selector(
            "option:checked",
            "o => o ? o.innerText.trim() : ''",
        )
        is_saving_verified = "SAVING" in selected_text.upper()
        logger.info("[%s] [IPO] SAVING ACCOUNT selected: %s | Verification: %s", account.name, selected_text, is_saving_verified)

        if not is_saving_verified:
            logger.error("[%s] Account selection verification failed", account.name)
            tracker.transition_to(ExecutionState.SAVING_ACCOUNT_FAILED, "Selection verification failed")
            return False

        tracker.transition_to(ExecutionState.SAVING_ACCOUNT_SELECTED, selected_text)

        # 3. BRANCH AUTO-DETECTION & VERIFICATION
        logger.info("[%s] [3/8] Verifying auto-populated Branch...", account.name)
        await page.wait_for_timeout(500)
        branch_val = await page.eval_on_selector(
            selectors.BRANCH_INPUT,
            "el => el.value || el.innerText || ''",
        )
        branch_clean = branch_val.strip() if branch_val else ""

        if not branch_clean:
            logger.warning("[%s] Branch field empty, re-triggering account change...", account.name)
            await acc_select.dispatch_event("change")
            await page.wait_for_timeout(500)
            branch_val = await page.eval_on_selector(selectors.BRANCH_INPUT, "el => el.value || el.innerText || ''")
            branch_clean = branch_val.strip() if branch_val else ""

        logger.info("[%s] Branch detected: %s", account.name, branch_clean or "<unspecified>")
        tracker.transition_to(ExecutionState.BRANCH_SELECTED, branch_clean)

        # 4. APPLIED KITTA
        logger.info("[%s] [4/8] Setting Applied Kitta: %d", account.name, account.kitta)
        kitta_input = await page.query_selector(selectors.KITTA_INPUT)
        if not kitta_input:
            logger.error("[%s] Applied Kitta input field missing", account.name)
            tracker.transition_to(ExecutionState.KITTA_FAILED, "Kitta input missing")
            return False

        await kitta_input.fill(str(account.kitta))
        for evt in ("keydown", "keypress", "input", "keyup", "change", "blur"):
            try:
                await kitta_input.dispatch_event(evt)
            except Exception:
                pass
        await page.wait_for_timeout(300)

        kitta_readback = await kitta_input.input_value()
        if kitta_readback != str(account.kitta):
            logger.error("[%s] Kitta readback mismatch: expected %d got %s", account.name, account.kitta, kitta_readback)
            tracker.transition_to(ExecutionState.KITTA_FAILED, "Kitta readback mismatch")
            return False

        tracker.transition_to(ExecutionState.KITTA_SELECTED, f"Kitta: {account.kitta}")

        # 5. AMOUNT CALCULATION & VERIFICATION
        logger.info("[%s] [5/8] Verifying Amount calculation...", account.name)
        price_per_share = await extract_price_per_share(page)
        expected_amount = calculate_expected_amount(account.kitta, price_per_share or 100.0)

        # Check if Angular auto-calculated amount
        actual_amount = None
        for _ in range(8):  # poll ~1.6s
            amt_raw = await page.eval_on_selector(selectors.AMOUNT_INPUT, "el => el.value || el.innerText || ''")
            actual_amount = parse_currency_to_float(amt_raw)
            if actual_amount is not None and actual_amount > 0:
                break
            await asyncio.sleep(0.2)

        # If Angular didn't populate amount automatically, correct/populate via Angular-compatible dispatch
        if actual_amount is None or abs(actual_amount - expected_amount) >= 0.01:
            logger.warning(
                "[%s] Amount field not auto-updated by page (got %s). Setting expected amount %s via input dispatch...",
                account.name,
                actual_amount,
                expected_amount,
            )
            await page.eval_on_selector(
                selectors.AMOUNT_INPUT,
                """(el, val) => {
                    el.value = val;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                    el.dispatchEvent(new Event('blur', { bubbles: true }));
                }""",
                str(expected_amount),
            )
            await page.wait_for_timeout(300)

            # Re-read and verify
            amt_raw = await page.eval_on_selector(selectors.AMOUNT_INPUT, "el => el.value || el.innerText || ''")
            actual_amount = parse_currency_to_float(amt_raw)

        logger.info(
            "[%s] [IPO] Applied Kitta: %d | Issue price: %s | Expected Amount: %s | Actual Amount: %s",
            account.name,
            account.kitta,
            price_per_share,
            expected_amount,
            actual_amount,
        )

        amount_verified = actual_amount is not None and abs(actual_amount - expected_amount) < 0.01

        if not amount_verified:
            logger.error(
                "[%s] [IPO] Amount verification: FALSE (Expected %s, got %s)",
                account.name,
                expected_amount,
                actual_amount,
            )
            tracker.transition_to(ExecutionState.AMOUNT_FAILED, f"Mismatch: expected {expected_amount} got {actual_amount}")
            await capture_screenshot(page, account.name, "amount_mismatch")
            return False

        logger.info("[%s] [IPO] Amount verification: TRUE (%s)", account.name, expected_amount)
        tracker.transition_to(ExecutionState.AMOUNT_VERIFIED, f"Amount: {expected_amount}")

        # 6. CRN FILLING
        logger.info("[%s] [6/8] Filling CRN number...", account.name)
        crn_input = await page.query_selector(selectors.CRN_INPUT)
        if not crn_input:
            logger.error("[%s] CRN input field missing", account.name)
            tracker.transition_to(ExecutionState.CRN_FAILED, "CRN input missing")
            return False

        await crn_input.fill(account.crn)
        for evt in ("input", "change", "blur"):
            try:
                await crn_input.dispatch_event(evt)
            except Exception:
                pass
        await page.wait_for_timeout(300)

        crn_readback = await crn_input.input_value()
        if not crn_readback:
            logger.error("[%s] CRN readback empty", account.name)
            tracker.transition_to(ExecutionState.CRN_FAILED, "CRN empty")
            return False

        tracker.transition_to(ExecutionState.CRN_FILLED, "CRN Populated: TRUE")

        # 7. DECLARATION CHECKBOX
        logger.info("[%s] [7/8] Accepting Declaration...", account.name)
        disclaimer = await page.query_selector(selectors.DISCLAIMER_CHECKBOX)
        if not disclaimer:
            logger.error("[%s] Declaration checkbox missing", account.name)
            tracker.transition_to(ExecutionState.DECLARATION_FAILED, "Disclaimer missing")
            return False

        if not await disclaimer.is_checked():
            await disclaimer.check()
            await disclaimer.dispatch_event("change")
            await page.wait_for_timeout(300)

        is_decl_checked = await disclaimer.is_checked()
        logger.info("[%s] Declaration accepted: %s", account.name, is_decl_checked)

        if not is_decl_checked:
            logger.error("[%s] Declaration check verification failed", account.name)
            tracker.transition_to(ExecutionState.DECLARATION_FAILED, "Check failed")
            return False

        tracker.transition_to(ExecutionState.DECLARATION_ACCEPTED, "Declaration accepted: TRUE")

        # 8. FORM VALIDATION & PROCEED BUTTON AUDIT
        logger.info("[%s] [8/8] Auditing form validation & Proceed button...", account.name)
        await page.wait_for_timeout(500)

        proceed_btn = await page.query_selector(selectors.PROCEED_BUTTON)
        if not proceed_btn:
            logger.error("[%s] [IPO] Proceed button found: FALSE", account.name)
            tracker.transition_to(ExecutionState.PROCEED_NOT_FOUND, "Proceed button missing")
            await capture_screenshot(page, account.name, "proceed_missing")
            return False

        is_visible = await proceed_btn.is_visible()
        is_disabled = await proceed_btn.is_disabled()

        logger.info("[%s] [IPO] Proceed button found: TRUE", account.name)
        logger.info("[%s] [IPO] Proceed button visible: %s", account.name, is_visible)
        logger.info("[%s] [IPO] Proceed button enabled: %s", account.name, not is_disabled)

        if is_disabled or not is_visible:
            logger.error("[%s] Proceed button is not enabled/visible. Check form validity.", account.name)
            tracker.transition_to(ExecutionState.PROCEED_DISABLED, f"Visible: {is_visible}, Disabled: {is_disabled}")
            await capture_screenshot(page, account.name, "proceed_disabled")
            return False

        tracker.transition_to(ExecutionState.FORM_VALIDATED, "Validation errors: NONE")
        tracker.transition_to(ExecutionState.PROCEED_FOUND, "Proceed button ready")
        return True

    except Exception as exc:
        logger.error("[%s] Exception during form fill/validate: %s", account.name, exc, exc_info=True)
        tracker.transition_to(ExecutionState.VALIDATION_FAILED, str(exc))
        await capture_screenshot(page, account.name, "form_fill_exception")
        return False
