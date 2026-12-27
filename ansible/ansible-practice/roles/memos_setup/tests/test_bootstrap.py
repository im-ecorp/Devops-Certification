"""Local regression checks; run with pytest from the project root."""
import json
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROLE = Path(__file__).resolve().parents[1]


def test_routing_is_closed_until_bootstrap_is_verified():
    compose = yaml.safe_load((ROLE / 'files/docker-compose.yml').read_text())
    assert 'traefik.enable=${memos_route_enabled}' in compose['services']['memos']['labels']
    assert './config:/etc/memos/config:ro' in compose['services']['memos']['volumes']

    env = Environment(loader=FileSystemLoader(ROLE / 'templates'), undefined=StrictUndefined)
    defaults = yaml.safe_load((ROLE / 'defaults/main/main.yml').read_text())
    defaults.update(memos_domain='note.example.com', memos_url='https://note.example.com')
    for enabled in (False, True):
        rendered = env.get_template('.env.j2').render(defaults, memos_route_enabled=enabled)
        assert f'memos_route_enabled={str(enabled).lower()}' in rendered

    config_doc = json.loads(env.get_template('memos-instance.json.j2').render(defaults))
    settings_by_name = {s['name']: s for s in config_doc['instanceSettings']}
    assert settings_by_name['instance/settings/ACCESS']['accessSetting']['accessMode'] == 'INSTANCE_ACCESS_MODE_PRIVATE'
    assert settings_by_name['instance/settings/GENERAL']['generalSetting']['disallowUserRegistration'] is True
    assert settings_by_name['instance/settings/GENERAL']['generalSetting']['disallowPasswordAuth'] is False
    lifecycle_by_res = {lc['resource']: lc for lc in config_doc['lifecycle']}
    assert 'generalSetting.customProfile' in lifecycle_by_res['instance/settings/GENERAL']['ignoreChanges']

    tasks = yaml.safe_load((ROLE / 'tasks/bootstrap.yml').read_text())
    create = next(t for t in tasks if t['name'] == 'Create initial Memos administrator')
    assert create['no_log'] is True
    assert create['ansible.builtin.uri']['url'].endswith('/api/users')
    assert create['ansible.builtin.uri']['body']['password'] == '{{ memos_admin_password }}'
    assert 'needsSetup' in str(create['when'])
    names = [t['name'] for t in tasks]
    assert names.index('Verify Memos has an administrator') < names.index('Enable Memos public routing')
    assert not any('PATCH' in str(t) for t in tasks)
    login = next(t for t in tasks if t['name'] == 'Verify initial Memos administrator login')
    assert login['ansible.builtin.uri']['url'].endswith('/api/auth/signin')


def test_extra_var_cannot_enable_fresh_route_before_bootstrap(tmp_path):
    """Ansible extra-vars outrank set_fact; an overridden gate must fail closed."""
    import os
    import subprocess

    state = yaml.safe_load((ROLE / 'tasks/bootstrap-state.yml').read_text())
    gate_tasks = [t for t in state if t['name'] in (
        'Set safe Memos routing state',
        'Reject unsafe Memos routing overrides',
    )]
    assert len(gate_tasks) == 2
    playbook = tmp_path / 'gate.yml'
    playbook.write_text(yaml.safe_dump([{
        'hosts': 'localhost', 'gather_facts': False, 'connection': 'local',
        'vars': {'memos_existing_admin_verified': False}, 'tasks': gate_tasks,
    }]))
    ansible = os.environ.get('ANSIBLE_PLAYBOOK', 'ansible-playbook')
    base = [ansible, '-i', 'localhost,', str(playbook), '--limit', 'localhost']
    env = {**os.environ, 'LC_ALL': 'C.UTF-8', 'LANG': 'C.UTF-8'}
    safe = subprocess.run(base, cwd=ROLE.parents[1], env=env, capture_output=True, text=True)
    assert safe.returncode == 0, safe.stderr
    overridden = subprocess.run(base + ['-e', 'memos_route_enabled=true'],
                                cwd=ROLE.parents[1], env=env, capture_output=True, text=True)
    assert overridden.returncode != 0
    assert 'failed=1' in overridden.stdout


def test_existing_users_without_active_admin_keep_route_closed():
    state = yaml.safe_load((ROLE / 'tasks/verify-existing.yml').read_text())
    condition = next(t['ansible.builtin.set_fact']['memos_existing_admin_verified']
                     for t in state if t['name'] == 'Preserve routing only for an initialized Memos instance')
    assert "get('role', '') == 'ADMIN'" in condition
    assert "get('state', '') == 'NORMAL'" in condition
    assert 'needsSetup == false' in condition
    assert 'memos_db_admin_count' in condition

    db_check = yaml.safe_load((ROLE / 'tasks/check-db-admin.yml').read_text())
    cmd = next(t for t in db_check if t['name'] == 'Count active Memos administrators in database')
    script = cmd['ansible.builtin.command']['argv'][2]
    assert "role = 'ADMIN' AND row_status = 'NORMAL'" in script
