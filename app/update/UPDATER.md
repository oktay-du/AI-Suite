# Release verification

An update must match the product, operating system, trust anchor, signed metadata and SHA-256 digest. The repository and Ed25519 public key must be authenticated independently before connecting. Do not commit a private signing key or trust a key supplied by the download itself.

This repository prepares source only. A separate review of the Windows executables, embedded dependencies, notices, channel, signatures, rollback and installer is required for a binary release. Never distribute an updater built with a private adapter.
