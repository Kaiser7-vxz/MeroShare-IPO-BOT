# MeroShare IPO Bot

Applying for an IPO through MeroShare is straightforward. The real hassle starts when you have multiple accounts and need to repeat the same process for each one.

So I built this **Tool** to make that process simpler and less repetitive.

MeroShare IPO Bot uses Python and Playwright to automate the routine parts of the IPO application process across multiple accounts from logging in and selecting the IPO to filling out and verifying the application, entering the Transaction PIN, and confirming the submission.

The goal is simple: **Spend less time repeating the same steps and let the automation handle them.**


## Prerequisites & Setup

### 1. Create and Activate Virtual Environment

```
python3 -m venv ipo-bot
source ipo-bot/bin/activate
````

 ### 2\. Install Dependencies

```
pip install -r Bot/requirements.txt
python -m playwright install chromium
```

---

 ## Configuration

 Create your account configuration from the example file:

```
cp accounts.json.example Bot/accounts.json
```

 Edit `Bot/accounts.json` with your account details.

 ### Example

```
[
  {
    "name": "<your name>",
    "dp": "<bank dp>",
    "username": "<username>",
    "password": "<password>",
    "crn": "<crn no>",
    "pin": "<pin>",
    "kitta": 10
  }
]
```

  **WARNING** :
`accounts.json` contains your private credentials. **Never share this file.**

---

 ## Usage & Commands

 Run the bot from the project root with the virtual environment activated.

 ### Help

```
python script.py -h
```

 ### Headed Mode

 Runs with the browser visible.

 **Specific IPO:**

```
python script.py --headed --workers 1 --ipo "<ipo name>"
```

 **Automatic IPO selection:**

```
python script.py --headed --workers 1
```

 ### Headless Mode

 Runs in the background without showing the browser.

 **Specific IPO:**

```
python script.py --workers 1 --ipo "<ipo name>"
```

 **Automatic IPO selection:**

```
python script.py --workers 1
```

 ### Multiple Workers

 Process multiple accounts concurrently.

```
python script.py --headed --workers 2
```

 With a specific IPO:

```
python script.py --headed --workers 2 --ipo "<ipo name>"
```

---

 ## Command-Line Arguments

 | Argument | Description | Default |
| --- | --- | --- |
| `--ipo` | Target IPO name. If omitted, uses automatic selection. | `None` |
| `--headed` | Show the browser during execution. | `False` |
| `--workers` | Number of accounts processed concurrently. | `1` |
| `--accounts` | Path to the accounts configuration file. | Auto |
| `--browser` | Path to a custom browser executable. | Auto |

---

 ## Logs & Screenshots

 Runtime logs and screenshots are stored in `Bot/logs/`.

 - `app.log` — Application and debugging logs.
- `<AccountName>_<Step>_<Timestamp>.png` - Screenshots captured during important steps and failures.

 Sensitive values such as passwords, PINs, and CRNs are masked in application logs.

---

 ## Troubleshooting

 ### 1. Transaction PIN Invalid or Missing

 Make sure the `pin` value in `accounts.json` contains the correct 4-digit Transaction PIN.

 ### 2. Final Apply Button Not Working

 Make sure the Transaction PIN is valid and that the bot has reached the Transaction PIN page before attempting the final application step.

 ### 3. Amount Mismatch

 The bot calculates the expected amount using:

```
Applied Kitta × IPO Price
```

 For example:

```
10 Kitta × NPR 100 = NPR 1,000
```

 If the calculated amount does not match the selected Kitta, the bot stops and logs the issue.

 ### 4. SAVING ACCOUNT Not Found

 Make sure a valid **SAVING ACCOUNT** is available and linked to your MeroShare profile.

 ### 5. Account Failure Isolation

 If one account fails, the bot records the error and screenshot, closes that account's browser session, and continues processing the remaining accounts.

