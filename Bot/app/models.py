from dataclasses import dataclass
from enum import Enum
from typing import Optional, Dict, Any


class ExecutionState(Enum):
    # Success Progression States
    LOGIN_STARTED = "LOGIN_STARTED"
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    ASBA_LOADED = "ASBA_LOADED"
    IPO_FOUND = "IPO_FOUND"
    IPO_FORM_LOADED = "IPO_FORM_LOADED"
    BANK_SELECTED = "BANK_SELECTED"
    SAVING_ACCOUNT_SELECTED = "SAVING_ACCOUNT_SELECTED"
    BRANCH_SELECTED = "BRANCH_SELECTED"
    KITTA_SELECTED = "KITTA_SELECTED"
    AMOUNT_VERIFIED = "AMOUNT_VERIFIED"
    CRN_FILLED = "CRN_FILLED"
    DECLARATION_ACCEPTED = "DECLARATION_ACCEPTED"
    FORM_VALIDATED = "FORM_VALIDATED"
    PROCEED_FOUND = "PROCEED_FOUND"
    PROCEED_CLICKED = "PROCEED_CLICKED"
    APPLICATION_DETAILS_DETECTED = "APPLICATION_DETAILS_DETECTED"
    IPO_IDENTITY_VERIFIED = "IPO_IDENTITY_VERIFIED"
    TRANSACTION_PIN_DETECTED = "TRANSACTION_PIN_DETECTED"
    TRANSACTION_PIN_ENTERED = "TRANSACTION_PIN_ENTERED"
    FINAL_APPLY_FOUND = "FINAL_APPLY_FOUND"
    FINAL_APPLY_CLICKED = "FINAL_APPLY_CLICKED"
    APPLICATION_CONFIRMATION_DETECTED = "APPLICATION_CONFIRMATION_DETECTED"
    APPLICATION_SUCCESS = "APPLICATION_SUCCESS"

    # Status / Handled States
    ALREADY_APPLIED = "ALREADY_APPLIED"
    INELIGIBLE_OR_CLOSED = "INELIGIBLE_OR_CLOSED"

    # Explicit Failure States
    LOGIN_FAILED = "LOGIN_FAILED"
    ASBA_FAILED = "ASBA_FAILED"
    IPO_NOT_FOUND = "IPO_NOT_FOUND"
    FORM_NOT_LOADED = "FORM_NOT_LOADED"
    BANK_FAILED = "BANK_FAILED"
    SAVING_ACCOUNT_FAILED = "SAVING_ACCOUNT_FAILED"
    BRANCH_FAILED = "BRANCH_FAILED"
    KITTA_FAILED = "KITTA_FAILED"
    AMOUNT_FAILED = "AMOUNT_FAILED"
    CRN_FAILED = "CRN_FAILED"
    DECLARATION_FAILED = "DECLARATION_FAILED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    PROCEED_NOT_FOUND = "PROCEED_NOT_FOUND"
    PROCEED_DISABLED = "PROCEED_DISABLED"
    PROCEED_CLICK_FAILED = "PROCEED_CLICK_FAILED"
    PROCEED_NO_NAVIGATION = "PROCEED_NO_NAVIGATION"
    TRANSACTION_PIN_NOT_FOUND = "TRANSACTION_PIN_NOT_FOUND"
    TRANSACTION_PIN_INVALID = "TRANSACTION_PIN_INVALID"
    FINAL_APPLY_NOT_FOUND = "FINAL_APPLY_NOT_FOUND"
    FINAL_APPLY_DISABLED = "FINAL_APPLY_DISABLED"
    FINAL_APPLY_CLICK_FAILED = "FINAL_APPLY_CLICK_FAILED"
    APPLICATION_SUBMISSION_FAILED = "APPLICATION_SUBMISSION_FAILED"
    APPLICATION_CONFIRMATION_NOT_FOUND = "APPLICATION_CONFIRMATION_NOT_FOUND"
    UNEXPECTED_PAGE = "UNEXPECTED_PAGE"
    SYSTEM_ERROR = "SYSTEM_ERROR"


@dataclass
class Account:
    name: str
    dp: str
    username: str
    password: str
    crn: str
    pin: str
    kitta: int = 10

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Account":
        return cls(
            name=str(data.get("name") or data.get("username") or "Account"),
            dp=str(data.get("dp", "")),
            username=str(data.get("username", "")),
            password=str(data.get("password", "")),
            crn=str(data.get("crn", "")),
            pin=str(data.get("pin", "")),
            kitta=int(data.get("kitta", 10)),
        )

    def masked_crn(self) -> str:
        if not self.crn:
            return ""
        if len(self.crn) <= 4:
            return "*" * len(self.crn)
        return "*" * (len(self.crn) - 4) + self.crn[-4:]

    def masked_username(self) -> str:
        if not self.username:
            return ""
        if len(self.username) <= 2:
            return "*" * len(self.username)
        return self.username[:2] + "*" * (len(self.username) - 2)

    def __repr__(self) -> str:
        return f"Account(name='{self.name}', dp='{self.dp}', username='{self.masked_username()}', crn='{self.masked_crn()}', kitta={self.kitta})"
