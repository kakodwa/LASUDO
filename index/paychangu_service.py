import time
import requests
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

# Connection Timeouts: (Connect Timeout: 5s, Read Timeout: 15s)
HTTP_TIMEOUT = (5, 15)


class PayChanguService:
    """
    PayChangu Integration Service
    Handles Collections (Mobile Money & Card) and Payouts (Mobile Money & Bank Transfers).
    Official Docs: https://developer.paychangu.com/
    """
    # PAYMENT / COLLECTION URLS
    BASE_MOBILE_URL = "https://api.paychangu.com/mobile-money/payments/initialize"
    BASE_CARD_URL = "https://api.paychangu.com/hosted-payment-page"
    BASE_MOBILE_VERIFY_URL = "https://api.paychangu.com/mobile-money/payments/{charge_id}/verify"
    BASE_HOSTED_VERIFY_URL = "https://api.paychangu.com/verify-payment/{tx_ref}"

    # PAYOUT URLS
    BASE_MOBILE_PAYOUT_URL = "https://api.paychangu.com/mobile-money/payouts/initialize"
    BASE_BANK_PAYOUT_URL = "https://api.paychangu.com/direct-charge/payouts/initialize"

    # OPERATOR REFERENCE IDS
    OPERATORS = {
        "airtel_money": {
            "prefixes": ("099", "098", "99", "98"),
            "id": "20be6c20-adeb-4b5b-a7ba-0769820df4fb",
            "name": "Airtel Money",
        },
        "tnm_mpamba": {
            "prefixes": ("088", "089", "88", "89"),
            "id": "27494cb5-ba9e-437f-a114-4e7a7686bcca",
            "name": "TNM Mpamba",
        }
    }

    # =========================
    # HEADERS & HELPERS
    # =========================
    def _headers(self):
        return {
            "Authorization": f"Bearer {settings.PAYCHANGU_SECRET_KEY}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }

    def _get_email(self, payment):
        """Extracts email from either a Donation object (donor_email) or a User-linked payment."""
        if hasattr(payment, "donor_email") and payment.donor_email:
            return payment.donor_email
        if hasattr(payment, "user") and getattr(payment.user, "email", None):
            return payment.user.email
        return "donations@lasudo.org"

    def _get_names(self, payment):
        """Extracts first and last name from a Donation object or falls back safely."""
        full_name = getattr(payment, "donor_name", "").strip()
        if full_name:
            parts = full_name.split(" ", 1)
            first_name = parts[0]
            last_name = parts[1] if len(parts) > 1 else "Donor"
            return first_name, last_name
        return "Anonymous", "Donor"

    # =========================
    # PHONE NUMBER NORMALIZER
    # =========================
    def _normalize_phone(self, phone: str):
        """
        Sanitizes phone input (+265, 265, or 099/088) and resolves operator reference ID.
        """
        clean_phone = str(phone).strip().replace(" ", "").replace("-", "").replace("+", "")

        # Strip country code if provided
        if clean_phone.startswith("265"):
            clean_phone = clean_phone[3:]

        # Ensure standard local zero prefix
        if not clean_phone.startswith("0"):
            clean_phone = f"0{clean_phone}"

        for key, op in self.OPERATORS.items():
            if any(clean_phone.startswith(prefix) for prefix in op["prefixes"]):
                return {
                    "phone": clean_phone,
                    "operator_id": op["id"],
                    "operator_name": op["name"]
                }

        raise ValueError("Invalid phone number. PayChangu supports Airtel Money (099/098) or TNM Mpamba (088/089).")

    # =========================
    # PAYMENT COLLECTIONS
    # =========================
    def initiate_mobile_money(self, payment, phone_number):
        """
        Initiates a direct Mobile Money push prompt (Airtel Money / TNM Mpamba).
        Accepts a Donation instance directly or an adapter object.
        """
        try:
            phone_data = self._normalize_phone(phone_number)
            first_name, last_name = self._get_names(payment)

            payload = {
                "amount": float(payment.amount),
                "currency": getattr(payment, "currency", "MWK"),
                "mobile": phone_data["phone"],
                "mobile_money_operator_ref_id": phone_data["operator_id"],
                "charge_id": payment.payment_reference,
                "email": self._get_email(payment),
                "first_name": first_name,
                "last_name": last_name,
            }

            response = requests.post(
                self.BASE_MOBILE_URL,
                json=payload,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT
            )

            return self._handle_response(response)
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Mobile collection payment {payment.payment_reference} timed out.")
            return {"success": False, "error": "PayChangu collection timed out."}
        except Exception as e:
            logger.error(f"[PAYCHANGU ERROR] Mobile collection error: {str(e)}")
            return {"success": False, "error": str(e)}

    def initiate_card_payment(self, payment, redirect_url=None):
        """
        Initializes a PayChangu Hosted Checkout session (Visa, Mastercard, Bank, Mobile Money).
        """
        try:
            first_name, last_name = self._get_names(payment)

            payload = {
                "public_key": getattr(settings, "PAYCHANGU_PUBLIC_KEY", ""),
                "amount": float(payment.amount),
                "currency": getattr(payment, "currency", "MWK"),
                "email": self._get_email(payment),
                "first_name": first_name,
                "last_name": last_name,
                "tx_ref": payment.payment_reference,
                "callback_url": redirect_url,
                "return_url": redirect_url,
            }

            response = requests.post(
                self.BASE_CARD_URL,
                json=payload,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT
            )

            return self._handle_response(response)
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Card collection payment {payment.payment_reference} timed out.")
            return {"success": False, "error": "PayChangu card page initialization timed out."}
        except Exception as e:
            logger.error(f"[PAYCHANGU ERROR] Card payment error: {str(e)}")
            return {"success": False, "error": str(e)}

    def verify_payment(self, charge_id):
        """
        Verifies a direct Mobile Money collection by charge_id.
        """
        try:
            url = self.BASE_MOBILE_VERIFY_URL.format(charge_id=charge_id)

            response = requests.get(
                url,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT
            )

            return self._handle_response(response)
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Verification for charge {charge_id} timed out.")
            return {"success": False, "error": "Payment verification timed out."}
        except Exception as e:
            logger.error(f"[PAYCHANGU ERROR] Verification error: {str(e)}")
            return {"success": False, "error": str(e)}

    def verify_hosted_payment(self, tx_ref):
        """
        Verifies a PayChangu Hosted Checkout payment by tx_ref.
        """
        try:
            url = self.BASE_HOSTED_VERIFY_URL.format(tx_ref=tx_ref)

            response = requests.get(
                url,
                headers=self._headers(),
                timeout=HTTP_TIMEOUT
            )

            return self._handle_response(response)
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Hosted verification for tx_ref {tx_ref} timed out.")
            return {"success": False, "error": "Hosted payment verification timed out."}
        except Exception as e:
            logger.error(f"[PAYCHANGU ERROR] Hosted verification error: {str(e)}")
            return {"success": False, "error": str(e)}

    def _handle_response(self, response):
        try:
            data = response.json()
        except Exception:
            return {
                "success": False,
                "error": "Invalid JSON response",
                "raw": response.text
            }

        if response.status_code in [200, 201]:
            return {
                "success": True,
                "data": data
            }

        return {
            "success": False,
            "status_code": response.status_code,
            "error": data
        }

    # =========================
    # PAYOUT ROUTINES
    # =========================
    def send_mobile_payout(self, withdrawal):
        """
        Executes a Mobile Money Payout via PayChangu API.
        Enforces (5, 15) connection timeouts.
        """
        try:
            phone_data = self._normalize_phone(withdrawal.account_number)
            user = withdrawal.user

            first_name = user.first_name if user.first_name else "Customer"
            last_name = user.last_name if user.last_name else f"User{user.id}"
            email = user.email if user.email else "payouts@yourdomain.com"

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
                timeout=HTTP_TIMEOUT
            )

            return response.json()
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Mobile payout for withdrawal #{withdrawal.id} timed out.")
            return {
                "status": "failed",
                "message": "PayChangu gateway connection timed out. Request queued for admin review."
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"[PAYCHANGU REQUEST ERROR] Mobile payout for withdrawal #{withdrawal.id} failed: {str(e)}")
            return {
                "status": "failed",
                "message": f"PayChangu connection error: {str(e)}"
            }
        except Exception as e:
            logger.error(f"[PAYCHANGU EXCEPTION] Unexpected error during mobile payout for withdrawal #{withdrawal.id}: {str(e)}")
            return {
                "status": "failed",
                "message": f"Service Exception: {str(e)}"
            }

    def send_bank_payout(self, withdrawal):
        """
        Executes a Bank Transfer Payout via PayChangu Direct Charge API.
        Enforces (5, 15) connection timeouts.
        """
        try:
            user = withdrawal.user
            email = user.email if user.email else "payouts@yourdomain.com"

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
                timeout=HTTP_TIMEOUT
            )

            return response.json()
        except requests.exceptions.Timeout:
            logger.error(f"[PAYCHANGU TIMEOUT] Bank payout for withdrawal #{withdrawal.id} timed out.")
            return {
                "status": "failed",
                "message": "PayChangu gateway connection timed out. Request queued for admin review."
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"[PAYCHANGU REQUEST ERROR] Bank payout for withdrawal #{withdrawal.id} failed: {str(e)}")
            return {
                "status": "failed",
                "message": f"PayChangu connection error: {str(e)}"
            }
        except Exception as e:
            logger.error(f"[PAYCHANGU EXCEPTION] Unexpected error during bank payout for withdrawal #{withdrawal.id}: {str(e)}")
            return {
                "status": "failed",
                "message": f"Service Exception: {str(e)}"
            }