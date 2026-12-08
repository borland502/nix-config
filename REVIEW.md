# Reviewing changes to this configuration

Use the [repository guide](AGENTS.md) for project conventions. When reviewing
a change, follow it from its source to the hosts and users it affects.

- **Flake inputs and packages.** Check that changed inputs and lock-file
  revisions agree. For a shared package, look for a Linux and a macOS build.
  When removing a workaround, check that the operation that needed it succeeds.
- **Activation.** Trace changes to files, services, or Homebrew through the
  affected host's activation order. A successful build verifies the output.
  Claims about login, hardware, or running services need a runtime check.
- **Public-repository content.** Check newly tracked files, examples, and
  generated output for private endpoints or credentials. The
  [secrets guide](README.md#secrets) describes where sensitive values belong.
