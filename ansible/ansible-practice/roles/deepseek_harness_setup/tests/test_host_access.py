"""Render with the role defaults; check the host-access and auth boundaries."""
from pathlib import Path
import unittest

from jinja2 import Environment, StrictUndefined
import yaml

ROLE = Path(__file__).resolve().parents[1]


class HostAccessTest(unittest.TestCase):
    def test_rendered_compose(self):
        env = Environment(undefined=StrictUndefined)
        values = yaml.safe_load((ROLE / "defaults/main/main.yml").read_text())
        values.update(main_domain="example.com", project_dir="/opt/services",
                      ansible_managed="Ansible managed")
        for key in ("service_dir", "deepseek_domain", "deepseek_url"):
            values[key] = env.from_string(values[key]).render(values)
        dotenv = env.from_string((ROLE / "templates/.env.j2").read_text()).render(values)
        substitutions = dict(line.split("=", 1) for line in dotenv.splitlines()
                             if line and not line.startswith("#"))
        compose = env.from_string((ROLE / "templates/docker-compose.yml.j2").read_text()).render(values)
        for key, value in substitutions.items():
            compose = compose.replace("${" + key + "}", value)
        self.assertNotIn("${", compose)
        service = yaml.safe_load(compose)["services"]["deepseek-harness"]
        self.assertEqual(service["user"], "0:0")
        self.assertEqual(service["working_dir"], "/host")
        self.assertIn("/:/host:rw,rslave", service["volumes"])
        self.assertIn("./home:/home/node", service["volumes"])
        self.assertEqual(set(service["cap_add"]), {"DAC_OVERRIDE", "DAC_READ_SEARCH", "SYS_CHROOT"})
        self.assertEqual(service["cap_drop"], ["ALL"])
        self.assertNotIn("privileged", service)
        self.assertTrue(service["read_only"])
        self.assertIn("no-new-privileges:true", service["security_opt"])
        self.assertEqual(service["environment"]["DSH_PERMISSION_MODE"], "danger-full-access")
        self.assertEqual(service["environment"]["DSH_HOST_NODE"], "/usr/bin/node")
        self.assertEqual(service["environment"]["DSH_HOST_HOME"], "/opt/services/deepseek-harness/home")
        entrypoint = (ROLE / "files/entrypoint.sh").read_text()
        self.assertIn("exec chroot /host /usr/bin/env", entrypoint)
        self.assertIn('HOME="$DSH_HOST_HOME"', entrypoint)
        self.assertIn('DSH_HOME="$DSH_HOST_HOME/.dsh"', entrypoint)
        self.assertIn('"$DSH_HOST_NODE" --expose-internals', entrypoint)
        self.assertIn("traefik.http.routers.deepseek-harness.middlewares=web-auth@docker",
                      service["labels"])
        self.assertEqual(service["environment"]["DSH_VERSION"], values["deepseek_dsh_version"])
        self.assertNotIn(values["deepseek_dsh_version"], ("latest", "alpha", "next"))


if __name__ == "__main__":
    unittest.main()
