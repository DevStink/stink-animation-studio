# Security

Run projects in an unprivileged workspace using trusted local media binaries. Treat downloaded content as untrusted. The validator limits input size and project structure. It is not an operating-system sandbox. Use an isolated environment with disk and CPU limits for third-party projects. Never point validation or render tools at private credential directories.

The preview verifier invokes the local stream inspector. Check provenance before processing media. Manifests detect accidental changes and have no signature. Keep dependencies current. No credentials are needed.

Please report sensitive issues privately to the repository owner through GitHub private vulnerability reporting when available. Do not put credentials or private projects in a public issue.
