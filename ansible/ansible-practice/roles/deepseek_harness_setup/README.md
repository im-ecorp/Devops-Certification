# DeepSeek Harness

Runs the published Node image with `@deepseek-ai/dsh` installed in persistent
`home/.dsh-runtime`. The version in `defaults/main/main.yml` is pinned to npm's
`latest` channel as verified when updated; `alpha` is a separate channel.

## Host filesystem access

The container mounts the server root and uses `chroot` to launch dsh in that
root. Inside DeepSeek, `/root`, `/opt`, `/etc` and every other absolute path mean
the real server paths, not container paths. No `/host` prefix is needed.
Docker still supervises the process and provides its isolated network and Traefik
labels; this is intentionally NOT filesystem isolation.

New sessions default to `danger-full-access`, independent of their workspace.
They can read, create, modify and delete files throughout the server without
sandbox-approval prompts. Read-only mounts, immutable files and kernel
restrictions still apply. Host commands run as root.

```text
List /root/mygit.
Inspect /opt/EXAMPLE/docker-compose.yml without modifying it.
```

The server must already have a compatible Node runtime (22 or newer), selected
by `deepseek_host_node`. The role fails before deployment if it is unavailable;
it does not replace the host's Node installation. The application package remains
installed in the existing persistent home. `/home/node` is a compatibility symlink
to that home, created only if no conflicting path exists.

Existing sessions retain saved permission presets. In an old chat, run
`/permission danger-full-access` once, or start a fresh chat and select the
`danger-full-access` preset if the UI has a saved default overriding deployment
settings. Old workspaces and history are not rewritten or deleted.

**Security:** this is administrative host access, not an isolation boundary.
Chat tools can expose host credentials and modify or delete server data. Only
trusted users should have access. Keep HTTPS, Traefik BasicAuth and dsh's own
session authentication enabled. The outer container root stays read-only and
only DAC overrides plus `SYS_CHROOT` are added; these are not a boundary against
host file changes after chroot. The existing home, workspace and login-token
synchronization are preserved. Ordinary `docker exec` starts outside chroot and
still sees container paths; inspect the dsh process root or use
`docker exec deepseek-harness chroot /host <command>` for matching diagnostics.

## Deployment

Run from the Ansible project root and limit the play to the intended server:

```sh
ansible-playbook playbooks/deepseek.yml --list-hosts --limit play2go-cactus
ansible-playbook playbooks/deepseek.yml --syntax-check --limit play2go-cactus
ansible-playbook playbooks/deepseek.yml --limit play2go-cactus
```

Before deployment, make a verified backup of the service directory (including
`home` and `workspace`) and record the current container image ID. Recreating
the service interrupts active chats; do not delete volumes. Restore the saved
configuration and home snapshot together if rollback is needed, because running
as root can create root-owned files within the existing Node-owned home.

## Local regression check

With Jinja2 and PyYAML available:

```sh
python3 roles/deepseek_harness_setup/tests/test_host_access.py
```

Also render `.env.j2` and `docker-compose.yml.j2` and run `docker compose config`;
the regression test is not a replacement for Compose or live tool verification.
