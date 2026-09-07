import argparse
import sys
from pathlib import Path
from typing import Optional, List

BASE_URL = "https://meroshare.cdsc.com.np"

# Project Root (parent of Bot directory)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BOT_DIR = PROJECT_ROOT / "Bot"

# Output directory inside Bot
LOGS_DIR = BOT_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)


class AppConfig:
    def __init__(self, accounts_path: str, ipo_name: Optional[str], browser_path: Optional[str], headed: bool, workers: int):
        self.accounts_path = Path(accounts_path)
        self.ipo_name = ipo_name
        self.browser_path = browser_path
        self.headed = headed
        self.workers = max(1, workers)

    @classmethod
    def from_args(cls, args: Optional[List[str]] = None) -> "AppConfig":
        parser = argparse.ArgumentParser(
            description="MeroShare IPO Bot - Reliable State-Driven IPO Automation",
            formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        )
        parser.add_argument(
            "--accounts",
            default=None,
            help="Path to accounts.json file",
        )
        parser.add_argument(
            "--ipo",
            default=None,
            help="Target IPO name or partial title (e.g. 'Beni Hydropower')",
        )
        parser.add_argument(
            "--browser",
            default=None,
            help="Path to custom browser executable",
        )
        parser.add_argument(
            "--headed",
            action="store_true",
            default=False,
            help="Display browser GUI window during execution",
        )
        parser.add_argument(
            "--workers",
            type=int,
            default=1,
            help="Number of concurrent worker tasks",
        )

        parsed = parser.parse_args(args)

        # Resolve accounts path
        acc_path = parsed.accounts
        if not acc_path:
            # Check candidate locations
            candidates = [
                BOT_DIR / "config" / "accounts.json",
                BOT_DIR / "accounts.json",
                PROJECT_ROOT / "accounts.json",
            ]
            for candidate in candidates:
                if candidate.exists():
                    acc_path = str(candidate)
                    break
            if not acc_path:
                acc_path = str(BOT_DIR / "accounts.json")

        return cls(
            accounts_path=acc_path,
            ipo_name=parsed.ipo,
            browser_path=parsed.browser,
            headed=parsed.headed,
            workers=parsed.workers,
        )
