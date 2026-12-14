# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [[Unreleased]]

### Fixed

- `keypairs.sign` no longer quotes the private key in the error it raises for a malformed key. Both signing paths parsed the key with `int(key, 16)` before validating it, and that `ValueError` embeds the string it failed to parse, so a malformed key reached any log or error reporter that recorded the exception. `transaction.sign` inherited the leak by passing the wallet's private key through. Both paths now validate the key first and raise an `XRPLKeypairsException` that omits it, and secp256k1 additionally rejects a key outside the range `[1, group order)` ([#967](https://github.com/XRPLF/xrpl-py/issues/967)).

  This tightens what `sign` accepts. Both algorithms now require a key body of exactly 64 hexadecimal characters — optionally prefixed with `ED` for Ed25519 or `00` for secp256k1 — where previously any string that `int(key, 16)` could parse was accepted, including a short one such as `"1"`. Callers holding a shorter hexadecimal key must left-pad the body to 64 characters before passing it to `sign`.
- `Wallet.from_secret_numbers` no longer quotes a malformed secret-number block in the error it raises. It parsed each block with `int()` before checking the block's length, so an oversized malformed block could be quoted in full, along with any recovery material it contained. The length and digit checks now run before parsing. This completes the error-message hardening started for `Wallet.__init__` in [#987](https://github.com/XRPLF/xrpl-py/issues/987).

  Note that an error reporter configured to capture traceback *locals* can still record a private key from the signing frames, even though no exception message contains one. Ordinary traceback formatting does not capture locals; applications that enable local capture must redact key material themselves.

## [[5.2.1]]

### Fixed

- `autofill` now sets `NetworkID` on networks with an ID above 1024 that run an untagged xrpld build, such as the `xrplf/xrpld:develop` image. These builds report version `0.0.0-dev+<commit>`, which `autofill` treated as older than 1.11.0, so the network rejected every autofilled transaction with `telREQUIRES_NETWORK_ID`.
- `autofill` now gives `VaultCreate` the network base fee instead of one owner reserve (0.2 XRP on Mainnet). rippled has charged `VaultCreate` the base fee since 3.0.0 ([XRPLF/rippled#5954](https://github.com/XRPLF/rippled/pull/5954)).
- `sign_loan_set_by_counterparty` and `combine_loanset_counterparty_signers` now accept a `LoanSet` whose `Account` is multisigned. They previously raised `Transaction must be first signed by first party.` because they only looked for a `TxnSignature`, so a loan broker with a signer list could not originate a loan. They now also reject an `Account` signature that rippled rejects: a `TxnSignature` without a `SigningPubKey`, or `Signers` alongside a `SigningPubKey` or `TxnSignature`.
- `submit` and `sign_and_submit` now raise an `XRPLException`, and `submit_and_wait` an `XRPLReliableSubmissionException`, naming `CounterpartySignature` and `sign_loan_set_by_counterparty` when a `LoanSet` is submitted without the counterparty's signature. rippled rejects such a LoanSet with `temBAD_SIGNER` and the unrelated message `No signer may duplicate account or other signers`.
- Flags given as a dict now raise an `XRPLModelException` when a flag set to `True` is not valid for the transaction type, instead of being silently encoded as `Flags: 0` ([#1016](https://github.com/XRPLF/xrpl-py/issues/1016)). Use the `UPPER_SNAKE_CASE` names from the transaction's `FlagInterface`, not rippled-style names such as `tfImmediateOrCancel`.
- `LoanSetFlag`, `LoanManageFlag` and `AMMClawbackFlag` are now exported, and `TF_INNER_BATCH_TXN` now works in dict form for every transaction type, so these flags take effect when given as a dict. `LoanPay` now accepts `TF_INNER_BATCH_TXN`, so a `LoanPay` can go in a `Batch`.
- `LoanSet` and `VaultCreate` validation now rejects the values rippled rejects in preflight, and `LoanSet` reports a wrongly typed integer field as an `XRPLModelException` instead of a `TypeError`.
- Fixed two signature-malleability issues in `xrpl.core.keypairs.is_valid_message`. An Ed25519 signature with a non-canonical scalar (`S >= L`) or a small-order component in `R`, and a secp256k1 signature with a non-minimal (non-BIP 66) DER encoding or a high `S` value were accepted as valid even though rippled rejects them. `is_valid_message` now applies rippled's own canonicality rules before verifying, so it agrees with rippled (and `channel_verify`), closing an off-chain trust-boundary divergence. As in rippled, small-order Ed25519 public keys are not rejected outright, and some signatures still verify against them. Key derivation and signing are unchanged.
- Fixed `Currency` codec misclassifying malformed ISO-look-alike currency codes as standard ISO format. Previously, only `buffer[0]` was checked; codes with nonzero reserved bytes outside position 0 (e.g. `0000000000000000000000005553440000000001`) were incorrectly returned as the ISO label (e.g. `"USD"`) instead of the raw 40-char hex string. The fix validates the entire reserved-byte region at once, consistent with rippled and xrpl.js behavior.
- Fixed `submit_and_wait` raising `XRPLReliableSubmissionException` for a transaction that was validated in its `LastLedgerSequence` ledger. It now looks the transaction up before declaring it expired, and treats it as expired only once the latest validated ledger is past `LastLedgerSequence`.
- `encode` and `decode` now support MPT path steps (`mpt_issuance_id`, path-step type `0x40`), with or without an `issuer`. When encoding, the `issuer` must match the issuer in the `mpt_issuance_id`. `decode` now raises `XRPLBinaryCodecException` on a path-step type byte with an unrecognized bit set, where it previously decoded it incorrectly. `Transaction.from_blob` raises on a transaction with an MPT path step, because the `PathStep` model doesn't support `mpt_issuance_id` yet.

## [[5.2.0]]

### Added

- Support for the `LendingProtocolV1_1` amendment.
- Add `encode_for_signing_counterparty` / `encode_for_multisigning_counterparty` and `encode_for_signing_sponsor` / `encode_for_multisigning_sponsor` for the role-specific signing prefixes introduced by `fixCleanup3_4_0`.

### Changed

- Support the `fixCleanup3_4_0` signing prefixes.
- Regenerate `definitions.json` from rippled 3.4.0: adds new fields (e.g. `VaultKind`, `SubscriptionDate`, `RedemptionDate`) and removes Hook/Emit field definitions, as Hooks is no longer supported.

## [[5.1.0]]

### Added

- Support for `Confidential MPT` (XLS-0096). The optional native cryptography (proof generation and balance decryption) is provided by the separate `xrpl.ext.confidential` extension.
- Added support for the Sponsored Fees and Reserves (XLS-68)
- Support for `Dynamic Multi-Purpose Tokens` (XLS-94)
- Add support for Batch (XLS-56) `BatchV1_1` signing.

### Removed

- Drop support for the older `Batch` signing format (never live on any network, so no existing signatures are affected).

## [[5.0.0]]

### BREAKING CHANGE

- Dropped support for Python 3.8 (EOL October 2024) and Python 3.9 (EOL October 2025). The minimum supported Python version is now 3.10.
- Ensure consistent use of ED25519 as the default cryptographic algorithm in `Wallet.from_secret_numbers` method. This change ensures consistency across the entire Wallet class, where ED25519 is used as the default Cryptographic signing algorithm.
- `Wallet.from_seed` and `Wallet.from_secret` no longer default to `ED25519` when `algorithm` is omitted. The algorithm is now inferred from the seed prefix: `sEd...` seeds derive an ED25519 keypair, all other family seeds (`s...`) derive a SECP256K1 keypair. This fixes the long-standing case where ingesting a secp256k1 family seed without an explicit algorithm silently produced an ED25519 keypair for an unrelated account. Callers that previously relied on the ED25519 default being applied to an `s...` family seed must now pass `algorithm=CryptoAlgorithm.ED25519` explicitly to keep deriving the same keypair. Callers that pass an explicit `algorithm` are unaffected. `Wallet.create`, `Wallet.from_entropy`, and `Wallet.from_secret_numbers` continue to default to ED25519 (they generate a fresh seed rather than ingesting one, so there is no prefix to infer from).

### Fixed

- Fixed correct mapping of `sfMutableFlags`, `sfStartDate`, and `sfPreviousPaymentDueDate` fields in the binary codec `definitions.json`.
- Fixed `Amount` codec to correctly handle large integers with trailing zeros (precision is counted by significant digits, not total digits).
- Fixed `Amount.to_json` to preserve significant digits when an IOU value's canonical `Decimal` stringifies as an integer or in scientific notation; previously the decoder applied `rstrip("0")` unconditionally and silently truncated values such as `1000000000000000` to `"1"`.
- Fixed async WebSocket handler so a single malformed JSON frame is skipped instead of terminating the handler task and silencing the client for the remainder of the connection (issue #977).
- Fixed WebSocket request-ID generation to use a cryptographic RNG (`secrets.randbelow`) and widened the ID range from `1_000_000` to `2**62`, making birthday-paradox collisions astronomically unlikely (expected collision after ~2\*\*31 requests instead of ~1,177) (issue #986).

## [[4.5.0]]

### Added

- Added `sign_loan_set_by_counterparty` helper function to sign LoanSet transactions as the counterparty (supports both single-sign and multi-sign modes)
- Added `combine_loanset_counterparty_signers` helper function to combine multiple counterparty signatures for multi-sign LoanSet transactions
- Added `compute_signature` helper function to compute transaction signatures with optional multi-sign support
- Introduce the binary-codec for the new rippled type titled "Int32". This type is used to represent the LoanScale field relating to the Lending Protocol.

### Fixed

- Updates `Number` codec with mantissa range normalization ([10^18, 10^19 - 1]) and appropriate overflow/underflow checks
- Fix `Request.from_xrpl` by aliasing it to `Request.from_dict`

## [[4.4.0]] - 2025-12-16

### Added

- Support for the Lending Protocol (XLS-66d)

## [[4.3.1]] - 2025-11-12

### Added

- Add `encode_mptoken_metadata` and `decode_mptoken_metadata` helper functions to encode and decode MPTokenMetadata as per XLS-89 standard.

### Fixed

- Removed snippets files from the xrpl-py code repository. Updated the README file to point to the correct location on XRPL.org.
- [Breaking change] Fix `MPTokenMetadata` type to adhere to the XLS-89 standard. Since XLS-89 is still in a forming state and undergoing changes, this breaking change is being released as a bug fix via patch version bump. If you are using `MPTokenMetadata` in your code, please verify that it adheres to the updated type definition.
- [Breaking change] Fix `validate_mptoken_metadata` to correctly validate MPTokenMetadata as per XLS-89 standard. Since XLS-89 is still in a forming state and undergoing changes, this breaking change is being released as a bug fix via patch version bump. If you are using `validateMPTokenMetadata` in your code, expect it to change as per the XLS-89 standard.
- Fixed the binary-codec issues pertaining to the serialization of the `MPTCurrency` rippled type. (Reference PR: https://github.com/XRPLF/xrpl-py/pull/870)

## [[4.3.0]] - 2025-07-29

### Added

- Support for `Token Escrow` (XLS-85d)
- Support for `NFTokenMintOffer` (XLS-52)
- Support for `Permissioned DEX` (XLS-81)
- Add warning messages to `MPTokenIssuanceCreate` and `VaultCreate` transaction as per [XLS-89d](https://github.com/XRPLF/XRPL-Standards/tree/master/XLS-0089d-multi-purpose-token-metadata-schema).

## [4.2.0] - 2025-6-09

### Added

- Improved validation for models to also check param types
- Support for `Single Asset Vault` (XLS-65d)
- Support for `Account Permission` and `Account Permission Delegation` (XLS-74d, XLS-75d)
- Support for the `Batch` amendment (XLS-56d)

### Fixed

- Add `MPTCurrency` support in `Issue` (rippled internal type)
- Fix the implementation error in get_latest_open_ledger_sequence method. The change uses the "current" ledger for extracting sequence number
- Increase default maximum payload size for websocket client
- Fix the default behavior of flags field when preparing transactions. By default, flags are not part of the transaction if not explicitly provided
- Add support for `amm_info` to `Request.from_dict`
- Improve error handling for `amm_info`
- Handle autofilling better when multisigning transactions
- Improve typing for transaction-related helper functions
- Improve handling of `TicketSequence`
- Fix issue with failing on a higher than expected fee
- Improve multi-sign fee calculations

## [4.1.0] - 2025-2-13

### Added

- Support for `Deep Freeze` (XLS-77d)
- Support for `PermissionedDomains` (XLS-80)
- Support `AMMClawback` amendment (XLS-73d)
- Support for the `simulate` RPC ([XLS-69](https://github.com/XRPLF/XRPL-Standards/tree/master/XLS-0069d-simulate))

### Fixed

- `Sign`, `SignFor`, and `SignAndSubmit` methods now properly handle WebSocket clients

## [4.0.0] - 2024-12-23

### Added

- Support for the Multi-Purpose Tokens (MPT) amendment (XLS-33)
- Add `include_deleted` to ledger_entry request
- Add support for XLS-70d (Credentials)

### BREAKING CHANGE:

- Remove Python 3.7 support to fix dependency installation and use 3.8 as new default.

### Fixed

- Grab the FeeSettings values from the latest validated ledger. Remove hard-coded reference to 10 drops as the reference transaction cost.

## [3.0.0] - 2024-07-16

### BREAKING CHANGE

- Use rippled API v2 as default in requests

### Added

- Support for the DeliverMax field in Payment transactions
- Support for the `feature` RPC

### Fixed

- Allow empty strings for the purpose of removing fields in DIDSet transaction
- Use `NetworkID` in faucet processing to produce a non-ambiguous URL for faucet hosts.

### Removed

- Remove deprecated `full`, `accounts`, and `type` parameters from ledger request model

## [2.6.0] - 2024-06-03

### Added

- Support for the Price Oracles amendment (XLS-47).
- Add `nfts_by_issuer` clio-only API definition
- Included `ctid` field in the `tx` request.
- `from_xrpl` method accepts input dictionary keys exclusively in the proper XRPL format.
- Support for DynamicNFT amendment (XLS-46)

### Fixed

- Added support for `XChainModifyBridge` flag maps (fixing an issue with `NFTokenCreateOffer` flag names)
- Fixed `XChainModifyBridge` validation to allow just clearing of `MinAccountCreateAmount`
- Added support for IDE auto-completion of model constructors
- Currency codes with special characters not being allowed by IssuedCurrency objects.
- Construction of Wallet throws an "Invalid Seed" error, if the secret is not decode-able.
- Rectify the incorrect usage of a transaction flag name: Update `TF_NO_DIRECT_RIPPLE` to `TF_NO_RIPPLE_DIRECT`
- Add the missing `AMMDeposit` Flag `TF_TWO_ASSET_IF_EMPTY`

### Removed:

- Remove Hooks faucet since it's now on the Xahau testnet.

## [2.5.0] - 2023-11-30

### Added

- Support for the DID amendment (XLS-40).
- Support for `server_definitions` RPC

### Fixed

- Exported `get_nftoken_id` and `parse_nftoken_id` at the `xrpl.utils` level
- Fixed issue in `get_nftoken_id` where error is opaque when there are no `NFTokenPage`s

### Changed

- Removed sidechain-net1 Devnet faucet support as it has been decommissioned. Users should instead use the bridge between Devnet and sidechain-net2 for testing.
- Removed amm-devnet faucet support as is will soon be decommissioned

## [2.4.0] - 2023-09-27

### Added

- Added new syntax for `SetFee` pseudo transaction sent after the [XRPFees](https://xrpl.org/known-amendments.html#xrpfees) amendment. (Backwards compatible)
- Support for [XLS-38d (XChainBridge)](https://github.com/XRPLF/XRPL-Standards/tree/master/XLS-38d-XChainBridge)

### Fixed

- Update request models related to AMM
- Better error handling for when a `Wallet` is passed into an account or destination field
- Fixed AMMBid fields (BidMin, BidMax) with correct type IssuedCurrencyAmount

## [2.3.0] - 2023-08-24

### Added

- Add AMM support [XLS-30](https://github.com/XRPLF/XRPL-Standards/discussions/78)

## [2.2.0] - 2023-08-07

### Added

- Added new `Clawback` transaction as per [XLS-39](https://github.com/XRPLF/XRPL-Standards/discussions/94)

## [2.1.0] - 2023-07-24

### Fixed

- Replaced alias for `classic_address` with separate property to work around this mypy issue:
  https://github.com/python/mypy/issues/6700

## [2.0.0] - 2023-07-05

### BREAKING CHANGE

- The default signing algorithm in the `Wallet` was changed from secp256k1 to ed25519

### Added:

- Wallet support for regular key compatibility
- Added new ways of wallet generation: `from_seed`, `from_secret`, `from_entropy`, `from_secret_numbers`
- Added `address` alias to `Wallet.classic_address`
  - Replaced `Wallet.classic_address` with `Wallet.address` to avoid confusion. (`classic_address` is the same as your XRPL account `address`, and is only called classic since it's an older standard than `x-address`)
- Added `network_id` to clients in order to use the `Client` with networks beyond mainnet

### Changed:

- Updated params for `Wallet` class constructor
- `Wallet.address` is now readonly
- Removed `sequence` from `Wallet` class
- Core keypairs generate seed must take in hexstring instead of bytestring
- Core keypairs formatting for `ED25519` is now padded with zeros if length of keystring is less than 64
- Removed deprecated request wrappers (the preferred method is to directly do client.request instead)
- `AccountSetFlagInterface` now operates on transaction `tf` flags (as opposed to `asf` flags)
- `sign` is now synchronous instead of async (done by removing the optional `check_fee` param & moving checks up to other functions)
- In order to be internally consistent, all signing/submitting functions will follow the parameter order of `transaction`, `client`, `wallet`, and then other parameters. (This is because `wallet` is optional for `submit_and_wait` and so must come after `client`)
- `XRP.to_amount` now converts from XRP to drops, instead of expecting a drops amount

### Fixed:

- Added a sort of the account IDs in `multisign`, so that the `multisign` always works.
- Add `ledger_hash` and `ledger_index` to `account_nfts`, `nft_buy_offers`, and `nft_sell_offers` requests.
- Add `nft_page` to `ledger_entry` request.

### Removed:

- `send_reliable_submission` has been replaced by `submit_and_wait`
- Longer aliases for signing/submitting functions have been removed. Specifically
  - `submit_transaction` is now `submit`
  - `safe_sign_transaction` is now `sign`
  - `safe_sign_and_submit_transaction` is now `sign_and_submit`
    - The param order for `sign_and_submit` moves `wallet` after `client` to be consistent with `submit_and_wait`
  - `safe_sign_and_autofill_transaction` is now `autofill_and_sign`
    - The param order for `autofill_and_sign` moves `wallet` after `client` to be consistent with `submit_and_wait`
- Removed deprecated request functions which were just wrappers around `Client.request()`. Specifically this includes:
  - `get_account_info`
  - `get_account_transactions`
  - `get_account_payment_transactions`
  - `get_transaction_from_hash`

## [1.9.0] - 2023-06-13

### Added:

- Added `submit_and_wait` to sign (if needed), autofill, submit a transaction and wait for its final outcome
- `submit` and `send_reliable_submission` now accept an optional boolean param `fail_hard` (if `True` halt the submission if it's not immediately validated)
- Added sidechain devnet support to faucet generation
- Added `user_agent` and `usage_context` to `generate_faucet_wallet`

### Changed:

- Allowed keypairs.sign to take a hex string in addition to bytes

### Fixed:

- Refactored `does_account_exist` and `get_balance` to avoid deprecated methods and use `ledger_index` parameter
- Fixed crashes in the `SignerListSet` validation
- Improved error messages in `send_reliable_submission`
- Better error handling in reliable submission

### Removed:

- RPCs and utils related to the old sidechain design

## [1.8.0] - 2023-04-10

### Added:

- Created function alias to `safe_sign_transaction` called `sign` - safe originally used to indicate local offline signing (keys aren't exposed)
- Created function alias to `safe_sign_and_autofill_transaction` called `autofill_and_sign` to reflect order of operations
- Created function alias to `submit_transaction` called `submit`
- Created function alias to `safe_sign_and_submit_transaction` called `sign_and_submit`
- AccountSetFlags for disallowing incoming objects (e.g. `asf_disallow_incoming_trustline`)
- Added `getNFTokenID` to get the NFTokenID after minting a token.
- Added `LedgerEntryType` enum and added `type` field to `Ledger` and `LedgerData` requests
- Added the algorithm used to encode a wallet's seed to the wallet.

### Changed:

- `check_fee` now has a higher limit that is less likely to be hit
- When connected hooks v2 testnet generate_faucet_wallet now defaults to using the faucet instead of requiring specification
- Deprecated `get_account_info`, `get_transaction_from_hash`, `get_account_payment_transactions` for direct requests
- Private function `request_impl` has been renamed to `_request_impl`. Users should always use `request` over `request_impl`.
- Removed nft-devnet faucet support as it has been decommissioned ([Blog Post](https://xrpl.org/blog/2023/nft-devnet-decommission.html))

### Fixed:

- Properly type the instance functions of NestedModel
- Add additional check to `txnNotFound` error from `reliable_submission` due to race condition
- Add `nft_offer` type in `AccountObjects`
- Handle errors better in `send_reliable_submission`
- Made `send_reliable_submission` wait the full duration until `LastLedgerSequence` passes by

## [1.7.0] - 2022-10-12

### Added:

- Support for ExpandedSignerList amendment that expands the maximum signer list to 32 entries
- Function to parse the final account balances from a transaction's metadata
- Function to parse order book changes from a transaction's metadata
- Support for Ed25519 seeds that don't use the `sEd` prefix
- Support for Automated Market Maker (AMM) transactions and requests as defined in XLS-30.
- Add docs to`get_account_transactions` explaining how to allow pagination through all transaction history [#462]
- Common field `ticket_sequence` to Transaction class

### Fixed:

- Typing for factory classmethods on models
- Use properly encoded transactions in `Sign`, `SignFor`, and `SignAndSubmit`
- Fix Sphinx build errors due to incompatible version bumps

## [1.6.0] - 2022-06-02

### Added:

- Support for dynamic fee calculation
- Function to parse account balances from a transaction's metadata
- Better error handling for invalid client URL
- Exported SubscribeBook

### Fixed

- Resolve `txnNotFound` error with `send_reliable_submission` when waiting for a submitted malformed transaction
- Small typing mistake in GenericRequest
- Fix bug in GenericRequest.to_dict()

## [1.5.0] - 2022-04-25

### Added

- Support setting flags with booleans. For each transaction type supporting flags there is a `FlagInterface` to set the flags with booleans.
- `federator_info` RPC support
- Helper method for creating a cross-chain payment to/from a sidechain
- Helper method for parsing an NFTokenID

### Fixed

- Updated NFT names to match new 1.9.0 rippled names
- `xrpl.asyncio.clients` exports (now includes `request_to_websocket`, `websocket_to_response`)
- Adds optional `owner` field to NFTokenBurn
- Allows lower-case currency codes

## [1.4.0] - 2022-02-24

### Added

- Sync and async `generate_faucet_wallet` functions now support a custom
  faucet host

## [1.3.0] - 2021-12-17

### Added

- Support for the [XLS-20 NFT proposal](https://github.com/XRPLF/XRPL-Standards/discussions/46)
- `xrpl.models.amounts.get_amount_value` helper function
- `xrpl.utils.str_to_hex` and `xrpl.utils.hex_to_str` helpers
- `ledger_index` optional param for all the main account methods
- `TicketCreate` transaction model
- `GenericRequest` model for unsupported request types
- Methods to convert between `IssuedCurrency` and `IssuedCurrencyAmount`
- Support for ints and floats in the `IssuedCurrency` and `IssuedCurrencyAmount` models (and ints for `XRP`)
- `max_fee` and `fee_type` optional params for `get_fee`
- `autofill`, a new public method that populates the `fee`, `sequence`, and `last_ledger_sequence` fields of a transaction, based on the current state retrieved from the server the Client is connected to. It also converts all X-Addresses to classic addresses.
- Exports `Transaction`, `Response`, pseudo-transactions at the `xrpl.models` level

### Fixed

- Improves typing of `Response.result`
- Makes the default ledger version for `get_next_valid_seq_number` `current` instead of `validated`
- Stops erroring on non-`tesSUCCESS` responses in reliable transaction submission
- Removes runtime asserts in websocket clients that were used for type checks only
- Adds missing top-level `py.typed` file for exceptions and constants
- Fix issue where unsupported currency codes weren't being correctly processed in the binary codec
- Fixes issue with UNLModify encoding (due to a bug in rippled)
- Makes the account delete fee dynamic, based on the ledger's reserve, instead of hard-coded
- Fee scaling based on load on the ledger
- Fixes potential issue with conflicting Decimal contexts
- Fixes bug where autofilling using an `xAddress` with `None` in the Destination Tag threw a KeyError

## [1.2.0] - 2021-11-09

### Added

- Support for Python 3.10

### Fixed

- Improves documentation on using websocket clients.
- Fixes an issue sending NoRippleCheck requests
- Allows projects that use xrpl-py as a dependency to use typing

## [1.1.1] - 2021-07-02

### Fixed

- Fixes an issue encoding some non-standard currency values
- Corrects installation instructions in documentation

## [1.1.0] - 2021-06-16

### Added

- Option for `Transaction.flags` to be a `List` of `int`s instead of just an `int`
- Instance method in `Transaction` objects to calculate their hashes locally
- Additional reliability to `send_reliable_submission` by getting the hash before submitting
- Pseudo-transaction models
- Optional parameters for `get_transaction_from_hash`: `binary`, `min_ledger` and `max_ledger`
- Enum for `PaymentChannelClaim` flags
- Optional parameter to check if the `Transaction` fee is not too high before signing it
- Additional X-Address support in the binary codec and account sugar
- Method to the `Wallet` class that generates the X-Address for the wallet's account
- Async versions of all high-level functionality within the `xrpl.asyncio` package
- Web socket client under `xrpl.clients.WebsocketClient`
- Async web socket client under `xrpl.asyncio.clients.AsyncWebsocketClient`
- A general `from_dict` method for `Request` models, analogous to `Transaction.from_dict`

### Fixed

- Typos in docs/tests
- Improved readability of the README/documentation
- Expose `xrpl.utils` at the top level
- Expose `xrpl.accounts.get_account_root`
- Issue with calculating IOU precision
- Invalid X-Addresses in the XRPL Binary Codec now error with `XRPLBinaryCodecException` instead of `ValueError`
- Issues with converting certain dictionaries to/from a model using `BaseModel.from_dict`
- Better error message reporting

## [1.0.0] - 2021-03-31

### Added

- Initial release! Please open up an issue in our repo if you have any
  feedback or issues to report.
