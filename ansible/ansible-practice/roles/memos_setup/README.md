Memos Setup
===========

Deploy [Memos](https://github.com/usememos/memos) with the published
`neosmemo/memos:26.11.3` image, Docker Compose, and Traefik Docker labels.
The default route is `https://note.{{ main_domain }}`.

Requirements
------------

- Docker Engine and Docker Compose v2 on the target (`docker_setup`).
- `community.docker`: install with `ansible-galaxy collection install -r requirements.yml`.
- Existing Traefik (`traefik_setup`) with `web` / `web-secure` entrypoints,
  the `myproduction` certificate resolver, and access to `web_net`.
- `main_domain` and `project_dir` in `inventory/group_vars/all/general.yml`.
- DNS for `note.<main_domain>` pointing to the selected Traefik host, with
  certificate issuance and HTTPS reachability configured.

Role Variables
--------------

| Variable | Default | Purpose |
|---|---|---|
| `memos_image_tag` | `26.11.3` | Pinned upstream CalVer image tag |
| `restart_policy` | `unless-stopped` | Container restart policy |
| `service_dir` | `{{ project_dir }}/memos` | Compose, environment, and configuration directory |
| `memos_domain` | `note.{{ main_domain }}` | Traefik hostname |
| `memos_url` | `https://{{ memos_domain }}` | Canonical URL passed as `MEMOS_INSTANCE_URL` |
| `memos_port` | `5230` | Internal HTTP port; no host port is published |
| `memos_access_mode` | `INSTANCE_ACCESS_MODE_PRIVATE` | Require sign-in; explicit share links remain accessible |
| `memos_disallow_user_registration` | `true` | Disable self-service registration after first-user setup |
| `memos_route_enabled` | `false` | Internal routing gate; set by verified bootstrap tasks, do not override |
| `memos_admin_username` | encrypted Vault | Random initial administrator username |
| `memos_admin_password` | encrypted Vault | Random initial administrator password |

Configuration follows defaults → `.env.j2` → Compose `${var}` interpolation.
SQLite uses `MEMOS_DRIVER=sqlite`; its database and local assets persist in the
explicitly named `memos_data` volume mounted at `/var/opt/memos`.
No external database, cache, or SMTP is needed. Random bootstrap credentials live
in `defaults/main/vault.yml`, encrypted with Ansible Vault. They are sent directly
to the private Memos API with `no_log: true`, never placed in `.env` or Compose.

Access and registration are application settings, not `MEMOS_*` environment
variables. The role templates a declarative configuration document (`memos.api.Configuration`)
into `config/memos-instance.json`, mounted read-only at `/etc/memos/config`.
Memos applies it at startup and protects `ACCESS` and registration settings
(`disallowUserRegistration`, `disallowPasswordAuth`) while ignoring UI branding
and preference fields via `lifecycle.ignoreChanges`. Change the role variables and
rerun the playbook rather than editing access or registration settings in the UI.
Password login remains enabled. This role requires private access for the
automatic account setup.

Deployment
----------

Run from the Ansible project root. Replace `YOUR_HOST` with one inventory hostname:

```bash
ansible-playbook playbooks/memos.yml --list-hosts --limit YOUR_HOST
ansible-playbook playbooks/memos.yml --limit YOUR_HOST
```

The playbook does not install Docker or alter the shared Traefik configuration or
DNS. It creates the standard external networks if absent, deploys Memos, flushes
pending restarts, checks the container health, and verifies `/healthz` over HTTPS.
Public health must return `Service ready.`, not a generic proxy response.

First administrator
-------------------

The role starts fresh instances with `traefik.enable=false` and no published
host port. It reads `/api/instance/profile` over the container's private Docker
address. Only when `needsSetup` is explicitly true does it create the first
administrator using `memos_admin_username` and `memos_admin_password` from Vault.
It verifies password login and the authenticated administrator profile, revokes
the temporary login session, then enables Traefik routing and checks final readiness.
Because Memos 26.10+ hides `admin` from anonymous `/api/instance/profile` requests,
existing instances verify at least one active `ADMIN` user (`NORMAL` state)
read-only in the `memos_data` SQLite database without needing the live password.
Bootstrap failure leaves a fresh instance unrouted. An externally overridden routing gate
that contradicts the verified state is rejected before configuration or deployment.
Only trusted containers should share `web_net`; this gate does not defend
against a compromised peer on that network.

Repeat runs detect an existing active administrator before rendering configuration
and preserve routing without creating accounts or resetting passwords. If users
exist but no active administrator is available, the role fails rather than
reinitializing the database. An existing password changed through Memos stays
unchanged; Vault retains the initial password, not a live password mirror.

Retrieve initial credentials locally from the project root:

```bash
ansible-vault view roles/memos_setup/defaults/main/vault.yml
```

Do not paste the output into chat or logs. The random credentials were generated
once, not on each deployment. If deploying another independent instance, supply
separate per-host Vault credentials. The role deliberately requires private
access and disabled self-registration. Create additional accounts from the
administrator UI and keep sensitive notes Private; explicit share links can
still grant access.

Tags
----

- `install_memos`, `setup_memos`: whole role.
- `preparing`: networks, directories, Compose, environment, and instance settings.
- `docker`: shared Docker networks.
- `pull`: image pull.
- `deploy`: stack deployment, administrator bootstrap, routing gate, and readiness checks.

Run local regression tests with `python -m pytest roles/memos_setup/tests -q`.

`pull` and `deploy` assume configuration already exists. Check mode can preview
configuration changes but skips pull, deployment, restart, and readiness tasks;
it does not prove the service is running.

Backups and upgrades
--------------------

Back up the entire `memos_data` volume and `{{ service_dir }}` before changing the
image tag. Stop writes or use a SQLite-consistent backup; copying a live database
file alone is not a reliable backup. Restore testing is the operator's
responsibility. Never remove the volume to upgrade. Database migrations can make
an image-only rollback unsafe. This role neither schedules upgrades nor creates
backups automatically.

References
----------

- [Docker Compose deployment](https://usememos.com/docs/deploy/docker-compose)
- [Declarative configuration](https://usememos.com/docs/configuration/declarative-configuration)
- [Memos 26.11.3 release](https://github.com/usememos/memos/releases/tag/26.11.3)
