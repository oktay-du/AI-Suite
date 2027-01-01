"""Compatibility entry point for the isolated HTTP and MCP smoke tests."""

import json
import unittest

from test_suite_interfaces import Interfaces

if __name__ == "__main__":
    result = unittest.TextTestRunner().run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Interfaces)
    )
    print(json.dumps({"ok": result.wasSuccessful(), "checks": result.testsRun}))
    raise SystemExit(not result.wasSuccessful())
