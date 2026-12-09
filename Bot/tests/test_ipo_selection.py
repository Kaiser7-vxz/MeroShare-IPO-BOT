import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from Bot.app.config import AppConfig
from Bot.app.main import process_account_task
from Bot.app.meroshare.asba import navigate_and_open_ipo_form
from Bot.app.meroshare.state_machine import StateTracker
from Bot.app.meroshare.verification import execute_full_submission_pipeline
from Bot.app.models import Account, ExecutionState


def make_account() -> Account:
    return Account(
        name="Test User",
        dp="GLOBAL IME CAPITAL LIMITED",
        username="123456",
        password="secret",
        crn="12345678",
        pin="1234",
        kitta=10,
    )


def make_asba_item(text: str, button_text: str | None = "Apply", disabled: bool = False):
    item = MagicMock()
    item.inner_text = AsyncMock(return_value=text)

    if button_text is None:
        item.query_selector = AsyncMock(return_value=None)
        btn = None
    else:
        btn = MagicMock()
        btn.inner_text = AsyncMock(return_value=button_text)
        btn.is_disabled = AsyncMock(return_value=disabled)
        btn.click = AsyncMock()
        item.query_selector = AsyncMock(return_value=btn)

    return item, btn


def make_asba_page(items):
    page = MagicMock()
    page.url = "https://meroshare.cdsc.com.np/#/asba"
    asba_link = MagicMock()
    asba_link.is_visible = AsyncMock(return_value=True)
    asba_link.click = AsyncMock()

    async def query_selector(sel):
        if "asba" in sel:
            return asba_link
        return None

    page.query_selector = AsyncMock(side_effect=query_selector)
    page.query_selector_all = AsyncMock(return_value=items)
    page.wait_for_selector = AsyncMock(return_value=MagicMock())
    page.wait_for_timeout = AsyncMock()
    page.goto = AsyncMock()
    return page


class TestIPOSelectionAndVerification(unittest.IsolatedAsyncioTestCase):
    @patch("Bot.app.meroshare.asba.capture_screenshot", new_callable=AsyncMock)
    async def test_auto_selection_picks_first_eligible_and_skips_applied(self, _mock_ss):
        item1, btn1 = make_asba_item("Already Applied Hydro Ltd\nOrdinary Shares\nEdit", "Edit")
        item2, btn2 = make_asba_item("Disabled Power Ltd\nOrdinary Shares\nApply", "Apply", disabled=True)
        item3, btn3 = make_asba_item("Himalayan Power Limited\nOrdinary Shares\nApply", "Apply", disabled=False)
        item4, btn4 = make_asba_item("Second Open IPO Ltd\nOrdinary Shares\nApply", "Apply", disabled=False)

        page = make_asba_page([item1, item2, item3, item4])
        acc = make_account()
        tracker = StateTracker(acc)

        ok = await navigate_and_open_ipo_form(page, acc, None, tracker)

        self.assertTrue(ok)
        self.assertEqual(tracker.current_state, ExecutionState.IPO_FORM_LOADED)
        self.assertEqual(tracker.selected_ipo_name, "Himalayan Power Limited")
        btn1.click.assert_not_awaited()
        btn2.click.assert_not_awaited()
        btn3.click.assert_awaited_once()
        btn4.click.assert_not_awaited()

    @patch("Bot.app.meroshare.asba.capture_screenshot", new_callable=AsyncMock)
    async def test_manual_selection_selects_requested_ipo(self, _mock_ss):
        item1, btn1 = make_asba_item("Himalayan Power Limited\nOrdinary Shares\nApply", "Apply")
        item2, btn2 = make_asba_item("Target Hydropower Limited\nOrdinary Shares\nApply", "Apply")

        page = make_asba_page([item1, item2])
        acc = make_account()
        tracker = StateTracker(acc)

        ok = await navigate_and_open_ipo_form(page, acc, "Target Hydropower", tracker)

        self.assertTrue(ok)
        self.assertEqual(tracker.selected_ipo_name, "Target Hydropower Limited")
        btn1.click.assert_not_awaited()
        btn2.click.assert_awaited_once()

    @patch("Bot.app.meroshare.asba.capture_screenshot", new_callable=AsyncMock)
    async def test_no_available_ipo_gracefully_stops(self, _mock_ss):
        page = make_asba_page([])
        acc = make_account()
        tracker = StateTracker(acc)

        ok = await navigate_and_open_ipo_form(page, acc, None, tracker)

        self.assertFalse(ok)
        self.assertEqual(tracker.current_state, ExecutionState.IPO_NOT_FOUND)
        self.assertIsNone(tracker.selected_ipo_name)

    @patch("Bot.app.meroshare.asba.capture_screenshot", new_callable=AsyncMock)
    async def test_all_ipos_already_applied_gracefully_skips(self, _mock_ss):
        item1, _ = make_asba_item("Alpha Hydro Ltd\nEdit", "Edit")
        item2, _ = make_asba_item("Beta Hydro Ltd\nNo button", None)
        page = make_asba_page([item1, item2])
        acc = make_account()
        tracker = StateTracker(acc)

        ok = await navigate_and_open_ipo_form(page, acc, None, tracker)

        self.assertFalse(ok)
        self.assertEqual(tracker.current_state, ExecutionState.ALREADY_APPLIED)

    @patch("Bot.app.meroshare.verification.capture_screenshot", new_callable=AsyncMock)
    async def test_verification_identity_mismatch_stops_without_submit(self, _mock_ss):
        page = MagicMock()
        proceed_btn = MagicMock()
        proceed_btn.scroll_into_view_if_needed = AsyncMock()
        proceed_btn.click = AsyncMock()
        pin_input = MagicMock()

        async def query_selector(sel):
            if "Proceed" in sel:
                return proceed_btn
            if "transactionPIN" in sel:
                return pin_input
            return None

        page.query_selector = AsyncMock(side_effect=query_selector)
        # Confirmation page shows a DIFFERENT IPO (even containing 'beni' to verify no hardcoded bypass)
        page.evaluate = AsyncMock(
            return_value="Application Details\nSome Other Beni Company Limited\nTransaction Pin"
        )

        acc = make_account()
        tracker = StateTracker(acc)
        tracker.selected_ipo_name = "Himalayan Power Limited"

        ok = await execute_full_submission_pipeline(page, acc, None, tracker)

        self.assertFalse(ok)
        self.assertEqual(tracker.current_state, ExecutionState.UNEXPECTED_PAGE)
        pin_input.fill.assert_not_called()

    @patch("Bot.app.meroshare.verification.capture_screenshot", new_callable=AsyncMock)
    async def test_verification_succeeds_with_selected_ipo_identity(self, _mock_ss):
        page = MagicMock()
        proceed_btn = MagicMock()
        proceed_btn.scroll_into_view_if_needed = AsyncMock()
        proceed_btn.click = AsyncMock()

        pin_input = MagicMock()
        pin_input.fill = AsyncMock()
        pin_input.dispatch_event = AsyncMock()
        pin_input.input_value = AsyncMock(return_value="1234")

        final_btn = MagicMock()
        final_btn.is_visible = AsyncMock(return_value=True)
        final_btn.is_disabled = AsyncMock(return_value=False)
        final_btn.scroll_into_view_if_needed = AsyncMock()
        final_btn.click = AsyncMock()

        popup = MagicMock()
        popup.is_visible = AsyncMock(return_value=True)
        popup.inner_text = AsyncMock(return_value="Share application submitted successfully")

        async def query_selector(sel):
            if "Proceed" in sel:
                return proceed_btn
            if "transactionPIN" in sel:
                return pin_input
            if "Apply" in sel or "card-footer" in sel:
                return final_btn
            if "swal2-popup" in sel:
                return popup
            return None

        page.query_selector = AsyncMock(side_effect=query_selector)
        page.evaluate = AsyncMock(
            return_value="Application Details\nHimalayan Power Limited\nOrdinary Shares\nTransaction Pin"
        )
        page.wait_for_timeout = AsyncMock()

        acc = make_account()
        tracker = StateTracker(acc)
        tracker.selected_ipo_name = "Himalayan Power Limited"

        ok = await execute_full_submission_pipeline(page, acc, tracker.selected_ipo_name, tracker)

        self.assertTrue(ok)
        self.assertEqual(tracker.current_state, ExecutionState.APPLICATION_SUCCESS)
        final_btn.click.assert_awaited_once()

    async def test_end_to_end_pipeline_headed_and_headless_auto_and_manual(self):
        scenarios = [
            (["--headed", "--workers", "1"], None, "Auto Selected Hydro Ltd"),
            (["--workers", "1"], None, "Auto Selected Hydro Ltd"),
            (["--headed", "--workers", "1", "--ipo", "Manual Hydro"], "Manual Hydro", "Manual Hydro"),
            (["--workers", "1", "--ipo", "Manual Hydro"], "Manual Hydro", "Manual Hydro"),
        ]

        for cli_args, expected_arg, expected_verified in scenarios:
            config = AppConfig.from_args(cli_args)
            acc = make_account()
            browser_manager = MagicMock()
            browser_manager.create_isolated_context = AsyncMock(return_value=(MagicMock(), MagicMock()))
            browser_manager.stop_context = AsyncMock()
            semaphore = asyncio.Semaphore(1)

            async def fake_asba(_page, _acc, ipo_name, tracker):
                self.assertEqual(ipo_name, expected_arg)
                tracker.selected_ipo_name = "Auto Selected Hydro Ltd" if ipo_name is None else "Manual Hydro Limited"
                tracker.transition_to(ExecutionState.IPO_FORM_LOADED)
                return True

            async def fake_verify(_page, _acc, target_ipo_name, tracker):
                self.assertEqual(target_ipo_name, expected_verified)
                tracker.transition_to(ExecutionState.APPLICATION_SUCCESS)
                return True

            with (
                patch("Bot.app.main.execute_login", new=AsyncMock(return_value=True)),
                patch("Bot.app.main.navigate_and_open_ipo_form", side_effect=fake_asba),
                patch("Bot.app.main.fill_and_validate_ipo_form", new=AsyncMock(return_value=True)),
                patch("Bot.app.main.execute_full_submission_pipeline", side_effect=fake_verify),
            ):
                tracker = await process_account_task(acc, config, browser_manager, semaphore)
                self.assertEqual(tracker.current_state, ExecutionState.APPLICATION_SUCCESS)
                browser_manager.stop_context.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
