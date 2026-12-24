import time
import requests
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

# Connection Timeouts: (Connect Timeout: 5s, Read Timeout: 20s)
HTTP_TIMEOUT = (5, 20)


class PayChanguService:
    """
    PayChangu Integration Service
    Handles Collections (Mobile Money Direct Charge & Hosted Standard Checkout) and Payouts.
    Official Docs: https://developer.paychangu.com/
    """
    # PAYMENT / COLLECTION URLS
    BASE_MOBILE_URL = "https://api.paychangu.com/mobile-money/payments/initialize"
    BASE_CARD_URL = "https://api.paychangu.com/payment"
    BASE_MOBILE_VERIFY_URL = "https://api.paychangu.com/mobile-money/payments/{charge_id}/verify"
    BASE_HOSTED_VERIFY_URL = "https://api.paychangu.com/verify-payment/{tx_ref}"

    # PAYOUT URLS
    BASE_MOBILE_PAYOUT_URL = "https://api.paychangu.com/mobile-money/payouts/initialize"
    BASE_BANK_PAYOUT_URL = "https://api.paychangu.com/direct-charge/payouts/initialize"

    # OPERATOR REFERENCE IDS (9-digit prefixes without leading 0)
    OPERATORS = {
        "airtel_money": {
            "prefixes": ("99", "98"),
            "id": "20be6c20-adeb-4b5b-a7ba-0769820df4fb",
            "name": "Airtel Money",
        },
        "tnm_mpamba": {
            "prefixes": ("88", "89"),
            "id": "27494cb5-ba9e-437f-a114-4e7a7686bcca",
            "name": "TNM Mpamba",
        },
    }

    def _headers(self):
        secret_key = (getattr(settings, "PAYCHANGU_SECRET_KEY", "") or "").strip()
        return {
            "Authorization": f"Bearer {secret_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _get_email(self, payment):
        if hasattr(payment, "donor_email") and payment.donor_email:
            return payment.donor_email.strip()
        if hasattr(payment, "user") and getattr(payment.user, "email", None):
            return payment.user.email.strip()
        return "donations@lasudo.org"

    def _get_names(self, payment):
        full_name = (getattr(payment, "donor_name", "") or "").strip()
        if full_name:
            parts = full_name.split(" ", 1)
            first_name = parts[0]
            last_name = parts[1] if len(parts) > 1 else "Donor"
            return first_name, last_name
        return "Anonymous", "Donor"

    def _normalize_phone(self, phone: str):
        """
        Normalizes +26599..., 26599..., 099..., or 99... into the 9-digit format
        expected by PayChangu Direct Charge (e.g. '991234567') and resolves operator ID.
        """
        digits = "".join(ch for ch in str(phone) if ch.isdigit())

        if digits.startswith("265") and len(digits) >= 12:
            digits = digits[3:]
        if digits.startswith("0") and len(digits) == 10:
            digits = digits[1:]

        if len(digits) != 9:
            raise ValueError(
                "Enter a valid Malawi mobile number (e.g. 0991234567 or 0881234567)."
            )

        for op in self.OPERATORS.values():
            if any(digits.startswith(prefix) for prefix in op["prefixes"]):
                return {
                    "phone": digits,
                    "local_phone": f"0{digits}",
                    "operator_id": op["id"],
                    "operator_name": op["name"],
                }

        raise ValueError(
            "Unsupported network. Use Airtel Money (099/098) or TNM Mpamba (088/089)."
        )

    def _handle_response(self, response):
        try:
            data = response.json()
        except Exception:
            logger.error(f"[PAYCHANGU NON-JSON] HTTP {response.status_code}: {response.text[:300]}")
            return {
                "success": False,
                "status_code": response.status_code,
                "error": f"Gateway returned non-JSON response (HTTP {response.status_code}).",
            }

        api_status = str(data.get("status", "")).lower()
        if response.status_code in (200, 201) and api_status not in ("failed", "error"):
            return {"success": True, "data": data}

        err_msg = data.get("message") or data.get("error") or "Payment request rejected by gateway."
        if isinstance(err_msg, dict):
            flat_errors = []
            for field, msgs in err_msg.items():
                if isinstance(msgs, list):
                    flat_errors.append(f"{field}: {', '.join(str(m) for m in msgs)}")
                else:
                    flat_errors.append(f"{field}: {msgs}")
            err_msg = " | ".join(flat_errors)

        logger.warning(f"[PAYCHANGU REJECTED] HTTP {response.status_code}: {data}")
        return {
            "success": False,
            "status_code": response.status_code,
            "error": str(err_msg),
            "raw": data,
        }

    def initiate_mobile_money(self, payment, phone_number):
        """Initiates a Direct Charge Mobile Money USSD push prompt."""
        try:
            phone_data = self._normalize_phone(phone_number)
            first_name, last_name = self._get_names(payment)
            clean_amount = str(int(float(payment.amount)))

            payload = {
                "amount": clean_amount,
                "currency": getattr(payment, "currency", "MWK"),
                "mobile": phone_data["phone"],
                "mobile_money_operator_ref_id": phone_data["operator_id"],
                "charge_id": str(payment.payment_reference),
                "email": self._get_email(payment),
                "first_name": first_name,
                "last_name": last_name,
            }

            response = requests.post(
                self.BASE_MOBILE_URL,
                json=payload,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT,
            )
            return self._handle_response(response)
        except ValueError as e:
            return {"success": False, "error": str(e)}
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Mobile payment {payment.payment_reference} timed out.")
            return {"success": False, "error": "PayChangu gateway timed out. Please try again."}
        except Exception as e:
            logger.error(f"[PAYCHANGU ERROR] Mobile collection error: {str(e)}")
            return {"success": False, "error": str(e)}

    def initiate_card_payment(self, payment, redirect_url=None):
        """Initializes a PayChangu Hosted Standard Checkout session (/payment)."""
        try:
            first_name, last_name = self._get_names(payment)
            clean_amount = str(int(float(payment.amount)))
            cause_title = payment.cause.title if getattr(payment, "cause", None) else "General Community Support"

            payload = {
                "amount": clean_amount,
                "currency": getattr(payment, "currency", "MWK"),
                "email": self._get_email(payment),
                "first_name": first_name,
                "last_name": last_name,
                "tx_ref": str(payment.payment_reference),
                "callback_url": redirect_url,
                "return_url": redirect_url,
                "customization": {
                    "title": "LASUDO Donation",
                    "description": f"Contribution toward {cause_title}",
                },
            }

            response = requests.post(
                self.BASE_CARD_URL,
                json=payload,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT,
            )
            return self._handle_response(response)
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Card checkout {payment.payment_reference} timed out.")
            return {"success": False, "error": "PayChangu checkout timed out. Please try again."}
        except Exception as e:
            logger.error(f"[PAYCHANGU ERROR] Card payment error: {str(e)}")
            return {"success": False, "error": str(e)}

    def verify_payment(self, charge_id):
        """Verifies a Direct Mobile Money charge by charge_id."""
        try:
            url = self.BASE_MOBILE_VERIFY_URL.format(charge_id=charge_id)
            response = requests.get(url, headers=self._headers(), timeout=HTTP_TIMEOUT)
            return self._handle_response(response)
        except requests.exceptions.Timeout:
            return {"success": False, "error": "Payment verification timed out."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def verify_hosted_payment(self, tx_ref):
        """Verifies a Hosted Standard Checkout transaction by tx_ref."""
        try:
            url = self.BASE_HOSTED_VERIFY_URL.format(tx_ref=tx_ref)
            response = requests.get(url, headers=self._headers(), timeout=HTTP_TIMEOUT)
            return self._handle_response(response)
        except requests.exceptions.Timeout:
            return {"success": False, "error": "Hosted payment verification timed out."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_mobile_payout(self, withdrawal):
        """Executes a Mobile Money Payout via PayChangu API."""
        try:
            phone_data = self._normalize_phone(withdrawal.account_number)
            user = withdrawal.user
            first_name = user.first_name if user.first_name else "Customer"
            last_name = user.last_name if user.last_name else f"User{user.id}"
            email = user.email if user.email else "payouts@lasudo.org"
            unique_charge_id = f"WD-MOB-{withdrawal.id}-{int(time.time())}"

            payload = {
                "mobile": phone_data["phone"],
                "mobile_money_operator_ref_id": phone_data["operator_id"],
                "amount": f"{float(withdrawal.amount):.2f}",
                "charge_id": unique_charge_id,
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
            }

            response = requests.post(
                self.BASE_MOBILE_PAYOUT_URL,
                json=payload,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT,
            )
            return response.json()
        except Exception as e:
            logger.error(f"[PAYCHANGU PAYOUT ERROR] Mobile payout #{withdrawal.id} failed: {str(e)}")
            return {"status": "failed", "message": str(e)}

    def send_bank_payout(self, withdrawal):
        """Executes a Bank Transfer Payout via PayChangu Direct Charge API."""
        try:
            user = withdrawal.user
            email = user.email if user.email else "payouts@lasudo.org"
            unique_charge_id = f"WD-BNK-{withdrawal.id}-{int(time.time())}"

            payload = {
                "payout_method": "bank_transfer",
                "bank_uuid": withdrawal.bank_uuid,
                "amount": f"{float(withdrawal.amount):.2f}",
                "charge_id": unique_charge_id,
                "bank_account_name": withdrawal.account_holder_name,
                "bank_account_number": withdrawal.account_number,
                "email": email,
            }

            response = requests.post(
                self.BASE_BANK_PAYOUT_URL,
                json=payload,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT,
            )
            return response.json()
        except Exception as e:
            logger.error(f"[PAYCHANGU PAYOUT ERROR] Bank payout #{withdrawal.id} failed: {str(e)}")
            return {"status": "failed", "message": str(e)}