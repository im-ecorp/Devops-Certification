# LiteLLM setup

Deploy [LiteLLM Proxy](https://github.com/BerriAI/litellm) using its published
Docker image and PostgreSQL, following the [Docker quickstart](https://docs.litellm.ai/docs/proxy/docker_quick_start).
The database stores models, provider credentials, virtual keys, budgets and
spend logs. Models are configured through the Admin UI; no provider credentials
are needed for initial deployment.

## Requirements

- Docker and Docker Compose v2 (`docker_setup`).
- `community.docker` collection (`requirements.yml`).
- Existing Traefik (`traefik_setup`), `web_net` and `app_net`.
- DNS for `litellm.{{ main_domain }}` pointing at the target host.
- `main_domain` and `project_dir` in `inventory/group_vars/all/general.yml`.

## Role variables

See `defaults/main/main.yml`.

| Variable | Default | Description |
|---|---|---|
| `litellm_image_tag` | `v1.115.1` | Pinned upstream LiteLLM image tag |
| `litellm_postgres_image_tag` | `16.14` | PostgreSQL image tag |
| `restart_policy` | `always` | Container restart policy |
| `service_dir` | `{{ project_dir }}/litellm` | Deployment directory |
| `litellm_domain` | `litellm.{{ main_domain }}` | Traefik host rule |
| `litellm_url` | `https://{{ litellm_domain }}` | Public base URL |
| `litellm_port` | `4000` | Internal LiteLLM HTTP port |
| `litellm_db_name` | `litellm` | PostgreSQL database name |
| `litellm_db_user` | `litellm` | PostgreSQL user |
| `litellm_db_port` | `5432` | Internal PostgreSQL port |
| `litellm_admin_user_id` | `litellm-ui-admin` | Dedicated administrator ID |
| `litellm_admin_email` | `litellm-admin@{{ main_domain }}` | Dedicated UI login email |
| `litellm_disable_env_credential_login` | `true` | Disable shared master-key/environment UI login after verifying administrator access |

## Secrets

`defaults/main/vault.yml` contains independently generated encrypted secrets.
To view or edit them locally using the repository vault configuration:

```bash
ansible-vault view roles/litellm_setup/defaults/main/vault.yml
ansible-vault edit roles/litellm_setup/defaults/main/vault.yml
```

| Variable | Description |
|---|---|
| `litellm_master_key` | Master API key (prefix `sk-`), not a UI password after hardening |
| `litellm_admin_initial_password` | Initial password for the dedicated database-backed UI administrator |
| `litellm_salt_key` | Key used to encrypt stored provider credentials (prefix `sk-`) |
| `litellm_db_password` | URL-safe PostgreSQL password |

Generate keys with `openssl rand -hex 32`, prefixing the master and salt keys
with `sk-`. Keep the salt key unchanged: changing it makes saved provider
credentials unreadable. Changing the database password requires coordinated
rotation inside PostgreSQL; changing the environment alone does not rotate it.
Use separate secrets for independent deployments or host-specific overrides.

## Deploy

From the Ansible project directory:

```bash
scripts/check-conventions.py litellm_setup
ansible-playbook playbooks/litellm.yml --syntax-check
ansible-playbook playbooks/litellm.yml --limit play2go-cactus
```

- Admin UI: `https://litellm.w.k8sforfun.com/ui`
- Username: `litellm-admin@w.k8sforfun.com` (or `litellm_admin_email`).
- Initial password: value of `litellm_admin_initial_password` in the vault.
  LiteLLM requires a password change on first sign-in.
- OpenAI-compatible API base URL: `https://litellm.w.k8sforfun.com/v1`
- Liveness endpoint: `/health/liveliness`

Add provider credentials and model deployments in the Admin UI, then create
restricted virtual keys for applications. Do not distribute the master key.

## Admin login hardening

The full playbook creates the dedicated database-backed administrator only if
missing, verifies its identity and password login, then renders `config.yaml`
with `general_settings.disable_env_credential_login: true`. It checks the
live deployment warnings API after restarting. The master key remains usable
for API operations. Existing administrator passwords are never reset by Ansible.
Change the initial password on first login and store the replacement securely.
Thereafter, the initial vault password is not the current UI password.

If the first bootstrap attempt stops before the login check succeeds, the
shared login remains enabled. Fix the login issue and rerun the role. For
controlled recovery only, explicitly set `litellm_disable_env_credential_login`
to `false` and rerun; this temporarily restores master-key UI login.

## Layout and persistence

The role templates `/opt/services/litellm/docker-compose.yml`, `config.yaml`, and a root-only
`.env` file (mode `0600`). Configuration flows through `.env`, including
Traefik host and port labels. No changes to the Traefik role are required.
Neither LiteLLM nor PostgreSQL publishes a host port; only LiteLLM joins
`web_net`, and PostgreSQL joins `app_net` only. The LiteLLM image runs as its
upstream non-root user with a read-only root filesystem, dropped capabilities,
and writable temporary mounts. The `litellm_postgres_data` named volume
persists database contents. Back up PostgreSQL and the encrypted vault together;
do not remove the volume on upgrades.

## Tags

- `install_litellm`, `setup_litellm`: full role.
- `preparing`: networks, directory, Compose and environment.
- `docker`: network setup.
- `pull`: image pull.
- `deploy`: start stack, verify HTTPS and API, bootstrap administrator and enforce UI login security.

## Operations

```bash
cd /opt/services/litellm
docker compose ps
docker compose logs --tail=100 litellm
docker compose logs --tail=100 litellm-db
```

Review upstream release notes and back up the database before updating the image
version in defaults and rerunning the playbook.
