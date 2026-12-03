# Chromium sandbox syscall policy

`seccomp-baseline.json` is an unmodified copy of the containers/common default
policy from **common/v0.67.0**, commit
`078c746c8158d7bdb98377c91ee8ecdf5639fbf2` in
[podman-container-tools/container-libs](https://github.com/podman-container-tools/container-libs/tree/078c746c8158d7bdb98377c91ee8ecdf5639fbf2/common).

- Source: `common/pkg/seccomp/seccomp.json`
- Baseline SHA-256: `2598b3b98e6970f37f917e210202fa8976aefcd99abf8955803a6e35bba17eb4`
- Licence: Apache-2.0; verbatim `common/LICENSE` retained as `LICENSE.seccomp`.
- Licence SHA-256: `b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1`
- Associated upstream seccomp sources retain `Copyright 2013-2018 Docker, Inc.`.

On the inspected Podman 5.8.2 machine, `/usr/share/containers/seccomp.json` matched
these baseline bytes exactly. This identifies the reviewed baseline, not every
Podman installation's policy.

`seccomp-chromium.json` replaces only the two capability-conditioned `chroot`
rules with one unconditional seccomp ALLOW rule for `chroot`. All other rules,
architecture maps and default-deny behaviour are preserved. The offline test
checks this exact semantic difference against the retained baseline. The kernel
still applies its namespace/capability checks; a seccomp allowance grants no
Linux capability.

Chromium's namespace sandbox performs `chroot` inside its new user namespace.
The baseline rule denied that syscall when the outer container dropped all
capabilities, even though its nested namespace had the necessary permission.
This container-specific policy permits that sandbox operation while retaining
rootless Podman, UID 10001, `--cap-drop=ALL`, `no-new-privileges`, and Chromium's
namespace and seccomp-BPF sandboxes. The launcher never changes the engine's
global policy or adds `SYS_ADMIN`, `SYS_CHROOT`, `--privileged`, `--no-sandbox`
or `seccomp=unconfined`.

Review this small policy difference and the upstream baseline when upgrading
Podman or Chromium. A host policy may be stricter than this pinned policy; the
launcher explicitly selects this reviewed file rather than silently claiming to
inherit every future host-policy change. The self-test fails if it cannot confirm
Chromium's namespace and seccomp-BPF sandbox status.
