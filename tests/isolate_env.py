"""Keep the user's own trust file out of the tests that run the hook or the export.

The hook and kb_export.py turn the trust check on when ~/.config/skill-knowledge-base/trust.json
exists or KB_TRUST_FILE is set. A developer who uses the trust check has that file, so these
tests run with an empty HOME and no KB_TRUST_FILE. Import setUpModule and tearDownModule.
"""
import os
import tempfile
from unittest import mock

_env = mock.patch.dict(os.environ, {"HOME": tempfile.mkdtemp()})


def setUpModule():
    _env.start()
    os.environ.pop("KB_TRUST_FILE", None)


def tearDownModule():
    _env.stop()  # restores HOME and KB_TRUST_FILE as they were
