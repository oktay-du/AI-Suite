# Security policy

This is a pre-release source snapshot. There is no supported public binary or update channel.

For a security report, use **Security → Report a vulnerability** in the official repository when private reporting is available. Until then, contact the maintainer privately through an established channel. Do not post sensitive details in an issue. Provide the affected revision, platform, impact and a minimal example using synthetic data.

## Local trust boundaries

- Run as an unprivileged user on a trusted single-user machine. Keep Gradio, inference services, companion applications and the API on loopback. Avoid tunnels, public sharing and port forwarding.
- The HTTP API requires a secret in SUITE_API_TOKEN for actions. Health and discovery are local and readable without credentials. Use a separate port. Never put tokens in a prompt, command argument, issue or repository.
- The desktop, CLI and MCP can access files and start programs with your permissions. Keep GPU locks and confirmations enabled. Review tools before granting access. Treat model output, notes and downloaded content as untrusted.
- Use trusted local files. The optional HHEM integration can execute model-supplied Python only after explicit opt-in via SUITE_TRUST_LOCAL_HHEM=1. Review every file first. Keep this disabled by default.
- Review every network integration before enabling it. CPU preparation contacts GitHub and Hugging Face. An existing runtime directory is reused. Never share settings, token files, logs, indexes, vaults, backups or crash reports.
- Keep update signing keys offline. Authenticate the repository and public key out of band. Never distribute a private updater or laptop adapter.

## Known release blocker

The lock includes Pillow 13.0.0. The dependency audit reports [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). No patched version was listed in the scan. Avoid untrusted media, keep releases blocked and rerun the audit after updating the lock. No advisory is suppressed.

The current advisory concerns integer division and remainder in Pillow ImageMath. The regression suite checks for direct use of ImageMath in the application. Transitive callers and external plugins remain outside that check. The dependency gate remains active.

Local service requests handled by suite_transport require loopback HTTP and disable proxies and redirects. Explicit external downloads use a limited HTTPS host list and strip credentials on redirects. Optional model loaders require a separate review of local weights, file provenance and any custom code. Hash verification of a downloaded package is useful only with a trusted reference. Desktop candidates are unsigned.
