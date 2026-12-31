"""The tool hub header helper: local Infisical first, else one ssh relay, never a second hop."""

import importlib.util
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from typing import Any
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "mcp_auth_header", ROOT / "hooks" / "mcp_auth_header.py"
)
assert SPEC and SPEC.loader
helper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helper)


def done(stdout: str, code: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr="")


class HeaderHelperTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.host_file = pathlib.Path(folder.name) / "mcp-token-host"
        patches: list[Any] = [
            mock.patch.object(helper, "HOST_FILE", self.host_file),
            mock.patch.object(helper, "token", return_value=None),
            mock.patch.object(helper.shutil, "which", return_value="/usr/bin/ssh"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def run_main(
        self, argv: list[str], ssh: object
    ) -> tuple[dict[str, str], mock.Mock]:
        out = io.StringIO()
        with (
            mock.patch.object(helper.subprocess, "run", side_effect=ssh) as run,
            mock.patch.object(helper.sys, "argv", ["helper", *argv]),
            redirect_stdout(out),
        ):
            self.assertEqual(helper.main(), 0)
        return json.loads(out.getvalue()), run

    def test_local_token_wins_and_ssh_is_not_called(self) -> None:
        self.host_file.write_text("devbox\n")
        with mock.patch.object(helper, "token", return_value="abc"):
            header, run = self.run_main([], lambda *a, **k: done("{}"))
        self.assertEqual(header, {"Authorization": "Bearer abc"})
        run.assert_not_called()

    def test_no_token_and_no_host_file_prints_empty(self) -> None:
        header, run = self.run_main([], lambda *a, **k: done("{}"))
        self.assertEqual(header, {})
        run.assert_not_called()

    def test_relay_runs_this_helper_on_the_named_host_once(self) -> None:
        self.host_file.write_text("devbox\n")
        header, run = self.run_main(
            [], lambda *a, **k: done('{"Authorization": "Bearer remote-token"}\n')
        )
        self.assertEqual(header, {"Authorization": "Bearer remote-token"})
        command = run.call_args.args[0]
        self.assertEqual(command[0], "/usr/bin/ssh")
        self.assertIn("BatchMode=yes", command)
        self.assertEqual(command[-2:], ["devbox", "python3 - --no-relay"])
        self.assertIn("def relayed", run.call_args.kwargs["input"])

    def test_the_relayed_run_never_relays_again(self) -> None:
        self.host_file.write_text("devbox\n")
        header, run = self.run_main(["--no-relay"], lambda *a, **k: done("{}"))
        self.assertEqual(header, {})
        run.assert_not_called()

    def test_a_host_that_ssh_would_read_as_an_option_is_refused(self) -> None:
        for value in ("-oProxyCommand=id", "dev box", "a;b", "", "x" * 64):
            self.host_file.write_text(value)
            self.assertIsNone(helper.relay_host(), value)
        header, run = self.run_main([], lambda *a, **k: done("{}"))
        self.assertEqual(header, {})
        run.assert_not_called()

    def test_bad_relay_output_prints_empty(self) -> None:
        self.host_file.write_text("devbox")
        replies = [
            done("not json"),
            done("[]"),
            done('{"Authorization": "Basic abc"}'),
            done('{"Authorization": "Bearer a b"}'),
            done('{"Authorization": "Bearer a,b"}'),
            done(json.dumps({"Authorization": 'Bearer a"b'})),
            done('{"Authorization": "Bearer a=b"}'),
            done('{"Authorization": "Bearer ="}'),
            done('{"Authorization": "Bearer ok", "X-Other": "1"}'),
            done('{"Authorization": "Bearer ok", "Authorization": "Bearer ok"}'),
            done('{"Authorization": "Basic abc", "Authorization": "Bearer ok"}'),
            done('[["Authorization", "Bearer ok"]]'),
            done('{"Authorization": "Bearer ok"}', code=255),
        ]
        for reply in replies:
            header, _ = self.run_main([], lambda *a, reply=reply, **k: reply)
            self.assertEqual(header, {}, reply.stdout)

    def test_a_host_file_that_is_not_utf8_is_refused(self) -> None:
        self.host_file.write_bytes("devbox".encode("utf-16"))
        self.assertIsNone(helper.relay_host())
        header, run = self.run_main([], lambda *a, **k: done("{}"))
        self.assertEqual(header, {})
        run.assert_not_called()

    def test_both_lookups_fit_one_deadline(self) -> None:
        self.host_file.write_text("devbox")
        clock = iter([100.0, 103.0])
        with (
            mock.patch.object(
                helper.time, "monotonic", side_effect=lambda: next(clock)
            ),
            mock.patch.object(helper, "token", return_value=None) as local,
        ):
            header, run = self.run_main(
                [], lambda *a, **k: done('{"Authorization": "Bearer t"}')
            )
        self.assertEqual(header, {"Authorization": "Bearer t"})
        # With a relay host the local read gets a share, and the relay gets what is left of 9 s.
        local.assert_called_once_with(helper.LOCAL_SHARE_SECONDS)
        self.assertEqual(run.call_args.kwargs["timeout"], 6.0)
        self.assertIn("ConnectTimeout=6", run.call_args.args[0])
        self.assertLessEqual(helper.DEADLINE_SECONDS, 9.5)

    def test_no_time_left_skips_the_relay(self) -> None:
        self.host_file.write_text("devbox")
        clock = iter([100.0, 108.8])
        with mock.patch.object(
            helper.time, "monotonic", side_effect=lambda: next(clock)
        ):
            header, run = self.run_main(
                [], lambda *a, **k: done('{"Authorization": "Bearer t"}')
            )
        self.assertEqual(header, {})
        run.assert_not_called()

    def test_without_a_relay_host_the_local_read_keeps_its_20_seconds(self) -> None:
        with mock.patch.object(helper, "token", return_value="abc") as local:
            header, _ = self.run_main([], lambda *a, **k: done("{}"))
        self.assertEqual(header, {"Authorization": "Bearer abc"})
        local.assert_called_once_with(helper.LOCAL_ONLY_SECONDS)
        self.assertEqual(helper.LOCAL_ONLY_SECONDS, 20.0)

    def test_remote_shell_greeting_before_the_answer_is_ignored(self) -> None:
        self.host_file.write_text("devbox")
        out = 'Welcome to devbox\nlast login: today\n{"Authorization": "Bearer t"}\n'
        header, _ = self.run_main([], lambda *a, **k: done(out))
        self.assertEqual(header, {"Authorization": "Bearer t"})
        # Only the last line counts: an answer followed by other text is refused.
        header, _ = self.run_main(
            [], lambda *a, **k: done('{"Authorization": "Bearer t"}\nbye\n')
        )
        self.assertEqual(header, {})

    def test_an_undecodable_local_env_file_still_tries_the_relay(self) -> None:
        self.host_file.write_text("devbox")
        with tempfile.TemporaryDirectory() as directory:
            env_file = pathlib.Path(directory) / "environment.sh"
            env_file.write_bytes(b"\xff\xfeINFISICAL_PROJECT_ID=x")
            with (
                mock.patch.object(helper, "ENV_FILE", env_file),
                mock.patch.dict(helper.os.environ, {}, clear=False),
            ):
                helper.os.environ.pop("INFISICAL_PROJECT_ID", None)
                self.assertIsNone(helper.infisical_project())
                header, _ = self.run_main(
                    [], lambda *a, **k: done('{"Authorization": "Bearer t"}')
                )
        self.assertEqual(header, {"Authorization": "Bearer t"})

    def test_ssh_ignores_the_alias_interactive_settings_and_bad_bytes(self) -> None:
        self.host_file.write_text("devbox")
        header, run = self.run_main(
            [], lambda *a, **k: done('{"Authorization": "Bearer t"}')
        )
        self.assertEqual(header, {"Authorization": "Bearer t"})
        command = run.call_args.args[0]
        self.assertIn("RemoteCommand=none", command)
        self.assertIn("ClearAllForwardings=yes", command)
        self.assertIn("-a", command)
        self.assertIn("SessionType=default", command)
        self.assertIn("StdinNull=no", command)
        self.assertIn("-x", command)
        self.assertEqual(command[-2:], ["devbox", "python3 - --no-relay"])
        self.assertEqual(run.call_args.kwargs["errors"], "replace")

    def test_ssh_failure_prints_empty(self) -> None:
        self.host_file.write_text("devbox")

        def boom(*args: object, **kwargs: object) -> None:
            raise subprocess.TimeoutExpired("ssh", 25)

        header, _ = self.run_main([], boom)
        self.assertEqual(header, {})


if __name__ == "__main__":
    unittest.main()
