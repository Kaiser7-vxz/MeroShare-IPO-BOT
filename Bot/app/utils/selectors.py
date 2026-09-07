"""Centralized DOM selectors for MeroShare Web Application."""

# Login Page
LOGIN_URL = "https://meroshare.cdsc.com.np/#/login"
DP_SELECT2_TRIGGER = "span.select2-selection"
DP_SEARCH_INPUT = "input.select2-search__field"
DP_RESULT_OPTIONS = "li.select2-results__option"

USERNAME_INPUT = "#username"
PASSWORD_INPUT = "#password"
LOGIN_SUBMIT_BUTTON = "button[type='submit']"
LOGIN_ERROR_ALERT = ".toast-error, .swal2-popup, div.alert-danger, .error-message"
POST_LOGIN_INDICATOR = "a[href='#/asba'], a[routerlink='/asba'], .user-profile-button"

# ASBA Page
ASBA_URL = "https://meroshare.cdsc.com.np/#/asba"
ASBA_NAV_LINK = "a[href='#/asba'], a[routerlink='/asba']"
ASBA_ITEMS_CONTAINER = ".company-list, table tbody tr"
APPLY_BUTTON = "button.btn-issue, .btn-issue, button:has-text('Apply')"

# IPO Application Form Page
PRICE_PER_SHARE_CONTAINER = ".form-group, .col-md-4, .company-detail"
BANK_SELECT = "#selectBank"
ACCOUNT_NUMBER_SELECT = "#accountNumber, select[name='accountNumber']"
BRANCH_INPUT = "#selectBranch"
KITTA_INPUT = "#appliedKitta"
AMOUNT_INPUT = "#amount"
CRN_INPUT = "#crnNumber"
DISCLAIMER_CHECKBOX = "#disclaimer"
PROCEED_BUTTON = "button[type='submit']:has-text('Proceed'), button:has-text('Proceed')"

# Confirmation & Transaction PIN Page
TRANSACTION_PIN_INPUT = "#transactionPIN, input[name='transactionPIN'], input[type='password']"
FINAL_APPLY_BUTTON = "button[type='submit']:has-text('Apply'), button.btn-primary:has-text('Apply')"
BACK_BUTTON = "button[previousstep], button:has-text('Back')"
CONFIRMATION_TITLE = "Application Details"
PROCEED_CONFIRM_TEXTS = [
    "Application Details",
    "IPO",
    "Ordinary Shares",
    "For General Public",
    "Transaction Pin",
    "Please enter your 4 digits transaction PIN to proceed",
]
SUCCESS_CONFIRMATION_POPUP = ".swal2-popup, .swal2-title, .swal2-html-container, .alert-success, .toast-success, .modal-body"
