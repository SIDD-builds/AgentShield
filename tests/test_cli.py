from typer.testing import CliRunner

from agentshield import __version__
from agentshield.cli import app


def test_version():
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout
