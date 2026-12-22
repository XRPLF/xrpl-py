"""High-level reliable submission methods with XRPL transactions."""

import asyncio
from typing import Optional, Union

from typing_extensions import Final

from xrpl.asyncio.clients import Client
from xrpl.asyncio.ledger import get_latest_validated_ledger_sequence
from xrpl.asyncio.transaction.main import (
    _MISSING_COUNTERPARTY_SIGNATURE_ERROR,
    _check_fee,
    _is_loan_set_missing_counterparty_signature,
)
from xrpl.asyncio.transaction.main import autofill as _autofill
from xrpl.asyncio.transaction.main import (
    sign,
    submit,
)
from xrpl.clients import XRPLRequestFailureException
from xrpl.constants import XRPLException
from xrpl.models.requests import Tx
from xrpl.models.response import Response
from xrpl.models.transactions.transaction import Transaction
from xrpl.wallet.main import Wallet

_LEDGER_CLOSE_TIME: Final[int] = 1


class XRPLReliableSubmissionException(XRPLException):
    """General XRPL Reliable Submission Exception."""

    pass


async def _wait_for_final_transaction_outcome(
    transaction_hash: str,
    client: Client,
    prelim_result: str,
    last_ledger_sequence: int,
    *,
    debug: bool = False,
) -> Response:
    """
    The core logic of reliable submission.  Polls the ledger until the result of the
    transaction can be considered final, meaning it has either been included in a
    validated ledger, or the transaction's LastLedgerSequence has been surpassed by the
    latest ledger sequence (meaning it will never be included in a validated ledger).

    See `LastLedgerSequence
    <https://xrpl.org/docs/concepts/transactions/reliable-transaction-submission#lastledgersequence>`_
    for more information.
    """
    await asyncio.sleep(_LEDGER_CLOSE_TIME)

    # read before querying the transaction, so a transaction validated in any ledger
    # up to this one is found by the query below
    current_ledger_sequence = await get_latest_validated_ledger_sequence(client)

    # query transaction by hash
    transaction_response = await client._request_impl(Tx(transaction=transaction_hash))
    if not transaction_response.is_successful():
        # txnNotFound: the transaction may still be queued and not yet processed
        if transaction_response.result["error"] != "txnNotFound":
            raise XRPLRequestFailureException(transaction_response.result)
    elif transaction_response.result.get("validated"):
        # result is in a validated ledger, outcome is final
        return_code = transaction_response.result["meta"]["TransactionResult"]
        if debug:
            print(
                "Checking transaction status. . . validated in ledger "
                f"{transaction_response.result['ledger_index']} with code {return_code}."
            )
        if return_code != "tesSUCCESS":
            raise XRPLReliableSubmissionException(f"Transaction failed: {return_code}")
        return transaction_response

    if current_ledger_sequence > last_ledger_sequence:
        if debug:
            print(
                "Checking transaction status. . . expired without validation "
                f"(ledger {current_ledger_sequence} / {last_ledger_sequence})."
            )
        raise XRPLReliableSubmissionException(
            f"The latest validated ledger sequence {current_ledger_sequence} is "
            f"greater than LastLedgerSequence {last_ledger_sequence} in "
            f"the transaction. Prelim result: {prelim_result}"
        )

    # outcome is not yet final
    if debug:
        print(
            "Checking transaction status. . . not yet validated "
            f"(ledger {current_ledger_sequence} / {last_ledger_sequence})."
        )
    return await _wait_for_final_transaction_outcome(
        transaction_hash, client, prelim_result, last_ledger_sequence, debug=debug
    )


async def _send_reliable_submission(
    transaction: Transaction,
    client: Client,
    *,
    fail_hard: bool = False,
    debug: bool = False,
) -> Response:
    """
    Asynchronously submits a transaction and verifies that it has been included in a
    validated ledger (or has errored/will not be included for some reason).

    `See Reliable Transaction Submission
    <https://xrpl.org/reliable-transaction-submission.html>`_

    Note: This cannot be used with a standalone rippled node, because ledgers do not
    close automatically.

    Args:
        transaction: the signed transaction to submit to the ledger. Requires a
            `last_ledger_sequence` param.
        client: the network client used to submit the transaction to a rippled node.
        fail_hard: an optional boolean. If True, and the transaction fails for
            the initial server, do not retry or relay the transaction to other
            servers. Defaults to False.
        debug: an optional boolean. If True, print status updates to the
            console as the transaction is submitted and validated.
            Defaults to False.

    Returns:
        The response from a validated ledger.

    Raises:
        XRPLReliableSubmissionException: if the transaction fails, is malformed, is
            missing a `last_ledger_sequence` param, or is a LoanSet without the
            counterparty's signature.
    """
    if transaction.last_ledger_sequence is None:
        raise XRPLReliableSubmissionException(
            "Transaction must have a `last_ledger_sequence` param."
        )
    # Checked here too, so this raises XRPLReliableSubmissionException as the
    # temBAD_SIGNER result would.
    if _is_loan_set_missing_counterparty_signature(transaction):
        raise XRPLReliableSubmissionException(_MISSING_COUNTERPARTY_SIGNATURE_ERROR)
    transaction_hash = transaction.get_hash()
    submit_response = await submit(transaction, client, fail_hard=fail_hard)
    prelim_result = submit_response.result["engine_result"]
    if prelim_result[0:3] == "tem":
        error_message = submit_response.result["engine_result_message"]
        raise XRPLReliableSubmissionException(f"{prelim_result}: {error_message}")

    if debug:
        print(f"Initial engine result: {prelim_result}")
        for disposition in ("kept", "applied", "queued", "broadcast"):
            value = bool(submit_response.result.get(disposition))
            print(f"Transaction {disposition}: {value}")

    return await _wait_for_final_transaction_outcome(
        transaction_hash,
        client,
        prelim_result,
        transaction.last_ledger_sequence,
        debug=debug,
    )


async def _get_signed_tx(
    transaction: Union[Transaction, str],
    client: Client,
    wallet: Optional[Wallet] = None,
    check_fee: bool = True,
    autofill: bool = True,
    signers_count: Optional[int] = None,
    sponsor_signers_count: Optional[int] = None,
) -> Transaction:
    """
    Sets up a transaction to be submitted by optionally autofilling, signing,
        and checking the fee validity.

    Args:
        transaction: the transaction or transaction blob to be signed if unsigned.
        client: the network client to autofill from.
        wallet: an optional wallet with which to sign the transaction. This is
            only needed if the transaction is unsigned.
        check_fee: an optional bolean indicating whether to check if the fee is
            higher than the expected transaction type fee. Defaults to True.
        autofill: an optional boolean indicating whether to autofill the
            transaction. Defaults to True.
        signers_count: the expected number of signers for this transaction.
            Only used when the transaction is multisigned; leave unset otherwise.
        sponsor_signers_count: the expected number of keys the sponsor will
            multi-sign with. Only used when the sponsor multi-signs; leave unset
            for a pre-funded sponsorship or a single-signing sponsor.

    Returns:
        The signed transaction.

    Raises:
        XRPLException: if the transaction is unsigned and a wallet is not
            provided for signing.
    """
    if isinstance(transaction, str):
        transaction = Transaction.from_blob(transaction)

    if transaction.is_signed():
        return transaction

    # Attempts to validate fee, autofill, and sign the transaction when unsigned.
    if not wallet:
        raise XRPLException(
            "Wallet must be provided when submitting an unsigned transaction"
        )

    if check_fee:
        await _check_fee(
            transaction,
            client,
            signers_count=signers_count,
            sponsor_signers_count=sponsor_signers_count,
        )

    if autofill:
        transaction = await _autofill(
            transaction,
            client,
            signers_count=signers_count,
            sponsor_signers_count=sponsor_signers_count,
        )

    if transaction.signers:
        return sign(transaction, wallet, multisign=True)

    return sign(transaction, wallet, multisign=False)


async def submit_and_wait(
    transaction: Union[Transaction, str],
    client: Client,
    wallet: Optional[Wallet] = None,
    *,
    check_fee: bool = True,
    autofill: bool = True,
    fail_hard: bool = False,
    signers_count: Optional[int] = None,
    sponsor_signers_count: Optional[int] = None,
    debug: bool = False,
) -> Response:
    """
    Signs a transaction locally if the transaction is unsigned, then submits,
    and verifies that it has been included in a validated ledger (or has errored/
    will not be included for some reason).
    `See Reliable Transaction Submission for a full explanation of this workflow
    <https://xrpl.org/reliable-transaction-submission.html>`_

    Args:
        transaction: the signed/unsigned transaction (or transaction blob) to
            be submitted.
        client: the network client with which to submit the transaction.
        wallet: an optional wallet with which to sign the transaction. This is
            only needed if the transaction is unsigned.
        check_fee: an optional bolean indicating whether to check if the fee is
            higher than the expected transaction type fee. Defaults to True.
        autofill: an optional boolean indicating whether to autofill the
            transaction. Defaults to True.
        fail_hard: an optional boolean. If True, and the transaction fails for
            the initial server, do not retry or relay the transaction to other
            servers. Defaults to False.
        signers_count: the expected number of signers for this transaction.
            Only used when the transaction is multisigned; leave unset otherwise.
        sponsor_signers_count: the expected number of keys the sponsor will
            multi-sign with. Only used when the sponsor multi-signs; leave unset
            for a pre-funded sponsorship or a single-signing sponsor.
        debug: an optional boolean. If True, print status updates to the
            console as the transaction is signed, submitted, and validated.
            Defaults to False.

    Returns:
        The response from the ledger.
    """
    if debug:
        print("Signing and autofilling transaction...")
    signed_transaction = await _get_signed_tx(
        transaction,
        client,
        wallet,
        check_fee,
        autofill,
        signers_count=signers_count,
        sponsor_signers_count=sponsor_signers_count,
    )
    if debug:
        print(f"Submitting transaction {signed_transaction}")
    return await _send_reliable_submission(
        signed_transaction, client, fail_hard=fail_hard, debug=debug
    )
