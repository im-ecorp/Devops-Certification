# Matrix Setup Role

Deploys a [Matrix Synapse](https://github.com/element-hq/synapse) homeserver with PostgreSQL, the [mautrix-telegram](https://github.com/mautrix/telegram) bridge (`bridgev2`), and an optional [Element Web](https://github.com/element-hq/element-web) client behind Traefik using Docker Compose.

## Architecture

- **Synapse (`matrixdotorg/synapse:{{ matrix_synapse_image_tag }}`)**: Matrix homeserver joined to `web_net` and `app_net`, exposed via Traefik labels on `{{ matrix_main_domain }}`. Serves `/.well-known/matrix/server` for port-443 federation delegation when `matrix_serve_server_wellknown` is `true`.
- **PostgreSQL (`postgres:{{ matrix_postgres_image_tag }}`)**: Shared database container on `app_net` initialized with `UTF8` / `C` locale (required by Synapse), hosting separate `synapse` and `mautrix_telegram` databases.
- **Telegram Bridge (`dock.mau.dev/mautrix/telegram:{{ matrix_telegram_image_tag }}`)**: Go `bridgev2` appservice joined only to `app_net`, registered with Synapse via `telegram-registration.yaml` (and optional `doublepuppet-registration.yaml` for automatic double-puppeting). Runs with `--no-update` against a read-only `config.yaml` so Ansible remains the source of truth.
- **Element Web (`vectorim/element-web:{{ matrix_element_image_tag }}`)**: Optional web client joined to `web_net`, exposed via Traefik labels on `{{ matrix_element_domain }}` and preconfigured for `{{ matrix_main_url }}`.

## Variables

Key non-secret variables are defined in `defaults/main/main.yml`:

| Variable | Default | Description |
|---|---|---|
| `matrix_synapse_image_tag` | `"v1.163.0"` | Synapse Docker image tag |
| `matrix_postgres_image_tag` | `"18.4"` | PostgreSQL Docker image tag |
| `matrix_telegram_image_tag` | `"v0.2611.0"` | mautrix-telegram Docker image tag |
| `matrix_element_image_tag` | `"v1.12.36"` | Element Web Docker image tag |
| `restart_policy` | `"unless-stopped"` | Container restart policy |
| `service_dir` | `"{{ project_dir }}/matrix"` | Service directory on target host |
| `matrix_main_domain` | `"matrix.{{ main_domain }}"` | Public domain evaluated by Traefik `Host()` rule |
| `matrix_main_url` | `"https://{{ matrix_main_domain }}"` | Public HTTPS URL of Synapse |
| `matrix_server_name` | `"{{ matrix_main_domain }}"` | Matrix `server_name` used in MXIDs |
| `matrix_admin_create` | `true` | Create the initial Matrix user automatically if missing |
| `matrix_admin_username` | `"Hossein"` | Initial Matrix user localpart (lowercased by Synapse) |
| `matrix_admin_is_admin` | `true` | Grant Synapse server admin privileges to the initial user |
| `matrix_synapse_port` | `8008` | Internal HTTP listener port for Synapse |
| `matrix_max_upload_size` | `"25M"` | Maximum upload size accepted by Synapse |
| `matrix_local_media_lifetime` | `"90d"` | Retention lifetime for local/bridged media (empty = keep forever) |
| `matrix_remote_media_lifetime` | `"14d"` | Retention lifetime for cached remote media |
| `matrix_enable_registration` | `false` | Allow public registration (keep `false` in production) |
| `matrix_federation_enabled` | `true` | Enable Matrix federation |
| `matrix_serve_server_wellknown` | `true` | Serve `/.well-known/matrix/server` from Synapse |
| `matrix_telegram_enabled` | `true` | Deploy and register `mautrix-telegram` |
| `matrix_telegram_port` | `29317` | Internal HTTP port for `mautrix-telegram` |
| `matrix_telegram_bot_username` | `"telegrambot"` | Bridge bot localpart |
| `matrix_telegram_command_prefix` | `"!tg"` | Bridge command prefix in non-management rooms |
| `matrix_telegram_encryption_allow` | `true` | Enable End-to-Bridge Encryption support |
| `matrix_telegram_encryption_default` | `true` | Enable E2EE by default on newly created Telegram portal rooms |
| `matrix_telegram_double_puppet_enabled` | `true` | Enable automatic appservice double-puppeting |
| `matrix_telegram_admin_mxid` | `"@{{ matrix_admin_username | lower }}:{{ matrix_server_name }}"` | Matrix user ID with bridge admin permissions |
| `matrix_telegram_sync_create_limit` | `50` | Maximum portal rooms created per periodic sync |
| `matrix_telegram_sync_login_sync_limit` | `50` | Most recent chats synced immediately on login |
| `matrix_telegram_takeout_dialog_sync` | `true` | Use Telegram Takeout to fetch the full chat list |
| `matrix_telegram_member_max_initial_sync` | `200` | Initial member cap synced per Telegram group |
| `matrix_telegram_contact_avatars` | `true` | Sync personal Telegram contact avatars |
| `matrix_telegram_backfill_enabled` | `true` | Backfill recent history when bridging/reconnecting |
| `matrix_telegram_backfill_max_initial_messages` | `25` | Initial messages backfilled per new portal |
| `matrix_telegram_max_download_size` | `20971520` | Max bridged media download size in bytes (20 MiB) |
| `matrix_element_enabled` | `true` | Deploy Element Web client |
| `matrix_element_domain` | `"element.{{ main_domain }}"` | Public domain for Element Web |

## Secrets (vault)

Secrets live in `defaults/main/vault.yml`, encrypted with `ansible-vault`:

```bash
ansible-vault edit roles/matrix_setup/defaults/main/vault.yml
```

| Variable | Description |
|---|---|
| `matrix_db_password` | PostgreSQL password for Synapse (`synapse` user) |
| `matrix_admin_password` | Password for the initial Matrix admin user (`matrix_admin_username`) |
| `matrix_telegram_db_password` | PostgreSQL password for `mautrix-telegram` |
| `matrix_registration_shared_secret` | Synapse shared registration secret |
| `matrix_macaroon_secret_key` | Synapse macaroon signing secret |
| `matrix_form_secret` | Synapse form HMAC secret |
| `matrix_telegram_as_token` | Appservice token (`telegram-registration.yaml`) |
| `matrix_telegram_hs_token` | Homeserver token (`telegram-registration.yaml`) |
| `matrix_telegram_double_puppet_as_token` | Double-puppeting appservice token |
| `matrix_telegram_double_puppet_hs_token` | Double-puppeting homeserver token |
| `matrix_telegram_pickle_key` | E2EE pickle key for `mautrix-telegram` |
| `matrix_telegram_api_id` | Telegram API ID from [my.telegram.org/apps](https://my.telegram.org/apps) |
| `matrix_telegram_api_hash` | Telegram API hash from [my.telegram.org/apps](https://my.telegram.org/apps) |

`matrix_telegram_api_id` and `matrix_telegram_api_hash` are initialized empty and **must** be set in `vault.yml` before deploying when `matrix_telegram_enabled` is `true`.

## Prerequisites and configuration

- Docker Engine and the Compose v2 plugin installed (`docker_setup` role).
- `traefik_setup` deployed separately (`web_net` and `myproduction` ACME resolver).
- DNS records for `{{ matrix_main_domain }}` and (if enabled) `{{ matrix_element_domain }}` pointing at the target host.
- `community.docker` collection installed (`ansible-galaxy collection install -r requirements.yml`).

## Playbook execution

Run from the Ansible project root:

```bash
ansible-playbook playbooks/matrix.yml --list-hosts --limit <host>
ansible-playbook playbooks/matrix.yml --limit <host>
```

Tags: `install_matrix`, `setup_matrix`, `preparing`, `docker`, `pull`, and `deploy`.

## Post-deployment setup

1. **Create the first Matrix admin user** (with public registration disabled):

   ```bash
   docker exec -it matrix-synapse register_new_matrix_user -c /data/homeserver.yaml http://127.0.0.1:8008
   ```

   Create user `admin` (matching `matrix_telegram_admin_mxid`) and answer `yes` to make it a server administrator.

2. **Link your Telegram account**:
   - Sign in to Element Web at `https://{{ matrix_element_domain }}` (or any Matrix client pointed at `{{ matrix_main_url }}`).
   - Start a direct chat with `@{{ matrix_telegram_bot_username }}:{{ matrix_server_name }}`.
   - Send `login` and follow the bot's prompts (phone number, verification code, and 2FA password if enabled).
   - Once logged in, Telegram chats sync to Matrix and messages can be sent/received in both directions.
