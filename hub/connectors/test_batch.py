import json
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import Mock

from batch import HERE, execute, plan


def response(source, status, calls):
    data = json.dumps({"source": source, "status": status, "calls": calls})
    return CompletedProcess([], 0 if status == "complete" else 2, stdout=data)


class BatchTest(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((HERE / "pilot.json").read_text())
        self.jobs = plan(self.catalog)

    def test_failure_isolation(self):
        runner = Mock(side_effect=[response("PUB-003", "failed", 1),
                                   response("NEWS-BR-GOV", "complete", 1)])
        result = execute(self.jobs, Path("/unused"), 4, runner)
        self.assertEqual([j["status"] for j in result["jobs"]], ["failed", "complete"])
        self.assertEqual((result["status"], result["calls"]), ("partial", 2))

    def test_unknown_cost_reserves_full_allowance(self):
        runner = Mock(return_value=CompletedProcess([], 1, stdout=""))
        result = execute(self.jobs, Path("/unused"), 2, runner)
        self.assertEqual(result["jobs"][0]["reserved_calls"], 2)
        self.assertIsNone(result["jobs"][0]["calls"])
        self.assertEqual(result["jobs"][1]["status"], "deferred")
        runner.assert_called_once()

    def test_disabled_and_reserved_parameters(self):
        self.catalog["jobs"][0]["enabled"] = False
        self.assertEqual(len(plan(self.catalog)), 1)
        self.catalog["jobs"][1]["options"]["max-calls"] = 100
        with self.assertRaises(ValueError):
            plan(self.catalog)
