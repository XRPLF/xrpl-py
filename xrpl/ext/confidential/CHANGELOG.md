# Changelog — xrpl-py-confidential

All notable changes to the `xrpl-py-confidential` add-on (`xrpl.ext.confidential`)
are documented in this file.

This package is versioned and released **independently of core `xrpl-py`**: it ships
the optional native cryptography for Confidential MPT (XLS-0096), and its version
tracks the bundled [mpt-crypto](https://github.com/XRPLF/mpt-crypto) release recorded
in `packaging/confidential/version.env`. Changes to the confidential transaction
models, flags, and binary-codec definitions live in the core `xrpl-py` CHANGELOG,
since those ship in core.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Bumped the pinned [mpt-crypto](https://github.com/XRPLF/mpt-crypto) release
  from `1.0.4` to `1.0.5`, matching the pin xrpld moved to in
  [XRPLF/xrpld#8907](https://github.com/XRPLF/xrpld/pull/8907). The three headers
  these bindings compile against (`mpt_protocol.h`, `secp256k1_mpt.h`,
  `utility/mpt_utility.h`) are byte-identical between the two releases, and
  upstream stays on secp256k1 0.7.1 and OpenSSL 3.6.2 (the only `conan.lock`
  change is a secp256k1 recipe revision), so no binding, API, or proof-format
  changes accompany this bump. `1.0.5` adds a Baby-Step Giant-Step DLP solver in
  a new `bsgs_dlp.h`, which these bindings do not compile against or expose.

## [0.1.0]

### Added

- Initial release of the native Confidential MPT (XLS-0096) add-on, exposed via
  `xrpl.ext.confidential`:
  - `MPTCrypto` — ElGamal keypair generation, Pedersen commitments, Bulletproofs
    range proofs, Schnorr proofs of knowledge, and discrete-log balance decryption.
  - High-level transaction builders exported from `xrpl.ext.confidential`:
    `prepare_confidential_convert`, `prepare_confidential_convert_back`,
    `prepare_confidential_send`, `prepare_confidential_merge_inbox`, and
    `prepare_confidential_clawback`. Async counterparts (`*_async`) are available
    from `xrpl.ext.confidential.transaction_builders`.
  - CFFI bindings to `mpt-crypto` (with secp256k1 and OpenSSL statically linked),
    built via `build_mpt_crypto.py` / `setup_mpt_crypto.sh`.
- Bundles the pinned `mpt-crypto` release recorded in
  `packaging/confidential/version.env`.
