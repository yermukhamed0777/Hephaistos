# Security policy

## Reporting a security vulnerability

**As of 2026-12-18, GitHub private vulnerability reporting is disabled for
`yermukhamed0777/Hephaistos`.** On that date,
`gh api repos/yermukhamed0777/Hephaistos/private-vulnerability-reporting`
returned `{"enabled":false}`. No private security contact address is listed
in the repository. Do not post exploit details, attack payloads, credentials,
private URLs, or other sensitive material in a public issue, discussion, or
pull request.

Because there is currently no enabled private reporting channel, open a short
public issue titled `Request private security reporting channel` that contains
**no vulnerability details**. Ask the repository maintainers to enable private
reporting or arrange a private channel before you send technical details. Do
not include enough information in that public issue to reproduce or exploit
the problem.

If GitHub private reporting is enabled in the future, use the repository's
**Report a vulnerability** button instead of a public issue.

There is no promise of a response time, fix deadline, bounty, or
confidentiality guarantee in this file.

## What is a security issue?

For this project, security concerns include:

- unintended code execution or network access caused by reading a case,
  catalog, result envelope, or report input;
- unintended reads, writes, overwrites, or path traversal (for example,
  bypassing the export command's refusal to overwrite existing files);
- exposure of secrets or private data in generated output or release artifacts;
- tampering with, or unintended content in, a published or built artifact.

Ordinary crashes, validation failures, and numerical differences are handled
as bugs unless they cross one of the boundaries above.

## Numerical defects and model limitations are different

Please do **not** use the security path for these; open a normal issue or use
the issue forms described in [CONTRIBUTING.md](CONTRIBUTING.md):

- **Numerical defect:** a result that disagrees with the documented equations
  or unit conversions, a wrong selection/tie-break, an incorrect exit code, or
  an ambiguity/fallback error in catalog modulus or density resolution. Include
  a minimal synthetic case, exact command, expected result and independent
  check where possible.
- **Material evidence issue:** a catalog-backed candidate is rejected for
  missing or inapplicable yield evidence, or product-form/thickness handling is
  unclear. The catalog fixtures are synthetic and are not security data.
- **Model limitation:** the solver assumes small-deflection Euler–Bernoulli
  bending with an ideal clamp, constant properties and static tip loading. It
  excludes shear deformation, self-weight, stress concentrations, fatigue and
  plastic redistribution. The lack of physical bench validation (see
  [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5)) is a
  known limitation, not a vulnerability.
- **Optional tools:** FreeCAD and CalculiX are external programs, not bundled
  dependencies. Report vulnerabilities in those tools to their own projects
  unless the problem is in Hephaistos's integration.

## Scope and versions

The current published release line is v0.3.0 (`hephaistos-metron==0.3.0` on
PyPI). Unreleased development branches, including the v0.4.0 candidate, are
not published releases. This repository declares no security backport window
or support schedule. When reporting an issue that is not sensitive, include
the version output, installation method, operating system, Python version and
exact command. If you are unsure whether something is sensitive, omit the
sensitive details until a private channel is available.
