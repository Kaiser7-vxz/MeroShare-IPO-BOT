import asyncio
import json
import logging
import sys
from typing import List, Dict, Any, Optional
from pathlib import Path

from Bot.app.config import AppConfig
from Bot.app.logging_config import setup_logging
from Bot.app.models import Account, ExecutionState
from Bot.app.browser.manager import BrowserManager
from Bot.app.meroshare.state_machine import StateTracker
from Bot.app.meroshare.login import execute_login
from Bot.app.meroshare.asba import navigate_and_open_ipo_form
from Bot.app.meroshare.form import fill_and_validate_ipo_form
from Bot.app.meroshare.verification import execute_full_submission_pipeline

logger = logging.getLogger("meroshare_bot")


def load_accounts_from_file(filepath: Path) -> List[Account]:
    if not filepath.exists():
        raise FileNotFoundError(f"Accounts file not found at: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("accounts.json must contain a JSON array of account objects")

    return [Account.from_dict(item) for item in data]


async def process_account_task(
    account: Account,
    config: AppConfig,
    browser_manager: BrowserManager,
    semaphore: asyncio.Semaphore,
) -> StateTracker:
    """Process single account through isolated Playwright context."""
    async with semaphore:
        tracker = StateTracker(account)
        logger.info("=" * 60)
        logger.info("Starting automation for account: %s", account.name)

        context, page = await browser_manager.create_isolated_context(account.name)

        try:
            # 1. Login
            login_ok = await execute_login(page, account, tracker)
            if not login_ok:
                logger.error("[%s] Automation halted at Login stage", account.name)
                return tracker

            # 2. ASBA & IPO selection
            asba_ok = await navigate_and_open_ipo_form(page, account, config.ipo_name, tracker)
            if not asba_ok:
                if tracker.current_state in (ExecutionState.ALREADY_APPLIED, ExecutionState.INELIGIBLE_OR_CLOSED):
                    logger.info("[%s] Account skipped cleanly at ASBA stage (%s).", account.name, tracker.current_state.value)
                else:
                    logger.error("[%s] Automation halted at ASBA / IPO Selection stage", account.name)
                return tracker

            # 3. Form filling & validation
            form_ok = await fill_and_validate_ipo_form(page, account, tracker)
            if not form_ok:
                logger.error("[%s] Automation halted at Form Fill / Validation stage", account.name)
                return tracker

            # 4. Full Submission Pipeline: Proceed -> Transaction PIN -> Final Apply -> Confirmation
            resolved_ipo_name = config.ipo_name or tracker.selected_ipo_name
            logger.info(
                "[%s] Passing selected IPO identity '%s' to verification stage",
                account.name,
                resolved_ipo_name,
            )
            submission_ok = await execute_full_submission_pipeline(
                page, account, resolved_ipo_name, tracker
            )
            if not submission_ok:
                logger.error("[%s] Automation halted at Transaction PIN / Final Submission stage", account.name)
                return tracker

            logger.info("[%s] Application completed successfully", account.name)
            return tracker

        except Exception as exc:
            logger.error("[%s] Unhandled exception during processing: %s", account.name, exc, exc_info=True)
            tracker.transition_to(ExecutionState.SYSTEM_ERROR, str(exc))
            return tracker

        finally:
            await browser_manager.stop_context(context, account.name)


async def async_main(args: Optional[List[str]] = None) -> int:
    config = AppConfig.from_args(args)
    setup_logging()

    logger.info("=" * 60)
    logger.info("MeroShare IPO Bot Engine Started")
    logger.info(
        "Accounts File: %s | Workers: %d | Headed: %s | Target IPO: %s",
        config.accounts_path,
        config.workers,
        config.headed,
        config.ipo_name or "Auto-match active",
    )

    try:
        accounts = load_accounts_from_file(config.accounts_path)
    except Exception as exc:
        logger.error("Failed to load accounts: %s", exc)
        return 1

    if not accounts:
        logger.error("No accounts found in %s", config.accounts_path)
        return 1

    logger.info("Loaded %d account configuration(s)", len(accounts))

    browser_manager = BrowserManager(executable_path=config.browser_path, headed=config.headed)
    await browser_manager.start()

    semaphore = asyncio.Semaphore(config.workers)

    try:
        tasks = [
            process_account_task(acc, config, browser_manager, semaphore)
            for acc in accounts
        ]
        trackers = await asyncio.gather(*tasks)

        # Print Batch Summary
        logger.info("=" * 60)
        logger.info("BATCH EXECUTION SUMMARY")
        logger.info("=" * 60)

        success_count = 0
        already_applied_count = 0
        ineligible_count = 0
        failure_count = 0

        for t in trackers:
            if t.is_completed():
                success_count += 1
                status_str = "SUCCESS"
            elif t.current_state == ExecutionState.ALREADY_APPLIED:
                already_applied_count += 1
                status_str = "ALREADY APPLIED (Skipped)"
            elif t.current_state == ExecutionState.INELIGIBLE_OR_CLOSED:
                ineligible_count += 1
                status_str = "INELIGIBLE (Skipped)"
            else:
                failure_count += 1
                status_str = f"FAILED ({t.current_state.value})"

            logger.info("Account: %-25s | Final State: %s", t.account.name, status_str)

        logger.info("-" * 60)
        logger.info(
            "Total Processed: %d | Successful Applications: %d | Already Applied: %d | Ineligible: %d | Failed: %d",
            len(trackers),
            success_count,
            already_applied_count,
            ineligible_count,
            failure_count,
        )
        logger.info("=" * 60)

        return 0 if failure_count == 0 else 1

    finally:
        await browser_manager.close()


def main() -> None:
    sys.exit(asyncio.run(async_main()))


if __name__ == "__main__":
    main()
