"""Fee calculation for LoanPay, which depends on the payments that Amount covers."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from xrpl.asyncio.clients import XRPLRequestFailureException
from xrpl.asyncio.transaction.main import _calculate_fee_per_transaction_type
from xrpl.models import IssuedCurrencyAmount, LoanPay, LoanPayFlag, Response
from xrpl.models.response import ResponseStatus

_MODULE = "xrpl.asyncio.transaction.main"
_ACCOUNT = "r9LqNeG6qHxjeUocjvVki2XR35weJ9mZgQ"
_ISSUER = "ra5nK24KXen9AHvsdFTKHSANinZseWnPcX"
_LOAN_ID = "A" * 64
_LOAN = {"PeriodicPayment": "500000", "PaymentRemaining": 24}


class TestLoanPayFee(IsolatedAsyncioTestCase):
    async def _fee(
        self, amount, loan=_LOAN, flags=None, error="entryNotFound", **kwargs
    ) -> int:
        client = Mock()
        client._request_impl = AsyncMock(
            return_value=Response(
                status=ResponseStatus.SUCCESS if loan else ResponseStatus.ERROR,
                result={"node": loan} if loan else {"error": error},
            )
        )
        tx = LoanPay(account=_ACCOUNT, loan_id=_LOAN_ID, amount=amount, flags=flags)
        with patch(f"{_MODULE}.get_fee", new=AsyncMock(return_value="10")):
            return int(await _calculate_fee_per_transaction_type(tx, client, **kwargs))

    async def test_standard_cost_per_five_payments(self):
        for payments, fee in [(1, 10), (5, 10), (6, 20), (10, 20), (11, 30), (24, 50)]:
            with self.subTest(payments=payments):
                self.assertEqual(await self._fee(str(payments * 500000)), fee)

    async def test_at_most_twenty_times_the_standard_cost(self):
        loan = {**_LOAN, "PaymentRemaining": 500}
        self.assertEqual(await self._fee(str(500 * 500000), loan), 200)

    async def test_amount_less_than_one_payment(self):
        self.assertEqual(await self._fee("1"), 10)

    async def test_partial_payment_counts_only_for_an_overpayment(self):
        amount = str(5 * 500000 + 1)
        self.assertEqual(await self._fee(amount), 10)
        self.assertEqual(
            await self._fee(amount, flags=LoanPayFlag.TF_LOAN_OVERPAYMENT), 20
        )

    async def test_full_and_late_payments_pay_the_standard_cost(self):
        for flag in (
            LoanPayFlag.TF_LOAN_FULL_PAYMENT,
            LoanPayFlag.TF_LOAN_LATE_PAYMENT,
        ):
            with self.subTest(flag=flag):
                self.assertEqual(await self._fee(str(11 * 500000), flags=flag), 10)

    async def test_few_remaining_payments(self):
        loan = {**_LOAN, "PaymentRemaining": 5}
        self.assertEqual(await self._fee(str(11 * 500000), loan), 10)

    async def test_signatures_are_part_of_the_standard_cost(self):
        fee = await self._fee(str(6 * 500000), signers_count=2)
        self.assertEqual(fee, 2 * (10 + 2 * 10))

    async def test_service_fee_and_rounding_to_the_loan_scale(self):
        # A regular payment is 33.34 + 0.66 = 34
        loan = {
            "PeriodicPayment": "33.3333333",
            "LoanServiceFee": "0.66",
            "LoanScale": -2,
            "PaymentRemaining": 24,
        }
        for value, fee in [("203.99", 10), ("204", 20)]:
            with self.subTest(value=value):
                amount = IssuedCurrencyAmount(
                    currency="USD", issuer=_ISSUER, value=value
                )
                self.assertEqual(await self._fee(amount, loan), fee)

    async def test_unknown_loan(self):
        self.assertEqual(await self._fee(str(6 * 500000), loan=None), 10)

    async def test_other_request_failures_are_raised(self):
        with self.assertRaises(XRPLRequestFailureException):
            await self._fee(str(6 * 500000), loan=None, error="tooBusy")

    async def test_float_value(self):
        # 0.6 / 0.1 is less than 6 in binary floating point
        loan = {"PeriodicPayment": "0.1", "LoanScale": -1, "PaymentRemaining": 24}
        amount = IssuedCurrencyAmount(currency="USD", issuer=_ISSUER, value=0.6)
        self.assertEqual(await self._fee(amount, loan), 20)
