"""D4 native stateful integrated lifecycle, exact qualified Studio37 SVG runtime."""
import unittest
import digest_session as d
from full_genesis_gate import S0,S50,INITIAL,T50,STATE0,STATE50
from test_d4_lifecycle import lifecycle

class StatefulLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):d.verify_runtime()
    def test_stateful_full_lifecycle(self):
        lifecycle(self,S0,S50,stateful=True,expected_first=(INITIAL,STATE0),expected_second=(T50,STATE50))
