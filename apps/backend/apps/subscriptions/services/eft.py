import re
import secrets

from django.conf import settings


def recipient():
    bank = settings.EFT_RECIPIENT
    if (all(bank.get(key) for key in ("bank_name", "account_holder", "account_type"))
            and re.fullmatch(r"[0-9]{6,16}", bank.get("account_number", ""))
            and re.fullmatch(r"[0-9]{6}", bank.get("branch_code", ""))):
        return bank
    return None


def reference():
    return "MZ" + secrets.token_hex(6).upper()
