---
name: sec-sops-encrypt
description: Use when provisioning an age identity, editing a SOPS-encrypted secret, wiring it into Home Manager or diagnosing decryption and recipient warnings.
---

# Manage SOPS secrets with age

Keep private keys, decrypted contents and internal endpoints out of source,
command arguments, diffs and logs. For standalone age-encrypted dotfiles,
follow the ops-chezmoi skill. Run project commands in the approved direnv
environment.

## Provision an identity

Check for `~/.config/sops/age/keys.txt` without displaying it. On a fresh
host run `zsh -f scripts/provision-secrets.sh` in a private terminal. The
hidden prompt accepts one native age identity and validates it with
`age-keygen -y`. The script preserves an existing file and creates a new
one with mode 600.

A post-quantum warning during `task switch` signals use of a legacy key.
Read the age migration section in the nix-config README before changing
recipients. Keep the old identity offline for recovery. Verify a new key
separately with SOPS, sops-nix, chezmoi and backup restores on each host.
The active configuration expects a single identity.

## Edit a secret

1. Confirm the target file is covered by the appropriate creation rule in
   `.sops.yaml`. Use the SOPS editor in a private terminal. Set `EDITOR`
   first if necessary.

   ```sh
   export SOPS_AGE_KEY_FILE="$HOME/.config/sops/age/keys.txt"
   sops secrets/ops-agent.yaml
   ```

2. Add the value under its intended key in the editor and save. Check
   decryption without printing the document.

   ```sh
   sops decrypt secrets/ops-agent.yaml >/dev/null
   ```

3. Declare the key in `home-manager/modules/sops.nix`. Resolve the file
   relative to the module and use slashes for nested key names.

   ```nix
   secrets."ops_agent/jira_token" = {
     sopsFile = ../../secrets/ops-agent.yaml;
     path = "${config.home.homeDirectory}/.config/ops-agent/jira-token";
   };
   ```

4. Have the consumer read the exact materialized path. Check the encrypted
   change and stage new encrypted files so Git-backed flakes include them.
   Run `task check:secret-hygiene` and the relevant configuration checks.
5. When activation is requested, use `task switch` following the platform
   instructions. On macOS run activation in Apple Terminal. Verify that
   the intended consumer can read the file without logging its contents.

## Diagnose failures

- A missing key during evaluation usually means the SOPS document and
  module use different nested paths. Check both before switching again.
- If no identity matches, check the selected identity file, its permissions,
  the recipient list and tool versions. An unrelated new identity cannot
  recover an existing document. Restore access to the intended key first.
- For an authorized recipient change, review the rules in `.sops.yaml`
  and use `sops updatekeys`. Rotate the document data key separately after
  removing a recipient. See the [SOPS key management guide](https://getsops.io/docs/usage/key-management/).
- If decryption succeeds but the file is missing after activation, check
  the configured destination and the activation result. Inspect diagnostics
  in an isolated terminal and keep sensitive output private.
