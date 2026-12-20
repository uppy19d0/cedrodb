"""Smoke-test a built CLI image, including persistence between containers."""

import json
import subprocess
import sys
import uuid


def main():
    image = sys.argv[1] if len(sys.argv) > 1 else "cedrodb:0.9.1"
    volume = "cedrodb-smoke-" + uuid.uuid4().hex

    def docker(*args):
        return subprocess.run(
            ["docker", *args], check=True, text=True, capture_output=True
        ).stdout.strip()

    def cli(*args):
        return docker("run", "--rm", "--network=none", "-v", volume + ":/data", image, *args)

    docker("volume", "create", volume)
    try:
        user = docker("run", "--rm", "--entrypoint", "id", image, "-u")
        assert user == "10001", user
        assert "usage:" in cli()
        print(cli("--version"))
        cli("doctor")
        cli("init")
        cli("put", "smoke", "record", "--value", '{"message":"persistent"}')
        result = json.loads(cli("get", "smoke", "record", "--json"))
        assert result["value"] == {"message": "persistent"}, result
        cli("verify")
        cli("backup", "/data/snapshot.cedrobak")
        cli("restore", "/data/snapshot.cedrobak", "--db", "/data/restored")
        restored = json.loads(cli("get", "smoke", "record", "--db", "/data/restored", "--json"))
        assert restored == result, restored
        print("Docker smoke checks passed: non-root CLI, persistence, verification and restore.")
    finally:
        docker("volume", "rm", volume)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print(error.stdout, file=sys.stderr)
        print(error.stderr, file=sys.stderr)
        raise SystemExit(error.returncode)
