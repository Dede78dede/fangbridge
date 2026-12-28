import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.ram_manager import admit_ram, dynamic_budget

SNAP = {"total_mb": 3420, "available_mb": 1899, "swap_used_mb": 455,
        "psi_memory": {"some_avg10": 0.0, "full_avg10": 0.0}}

class Ram136(unittest.TestCase):
    def test_dynamic_cap_much_higher_than_250_when_idle(self):
        b = dynamic_budget(SNAP)
        self.assertGreater(b["additional_cap_mb"], 1000)
        self.assertEqual(admit_ram(700, snap=SNAP)["decision"], "admit")

    def test_pressure_and_swap_shrink_budget(self):
        s = dict(SNAP, psi_memory={"some_avg10": 9.0, "full_avg10": 2.0})
        self.assertLessEqual(dynamic_budget(s)["additional_cap_mb"], 250)
        s = dict(SNAP, swap_used_mb=2048)
        self.assertLessEqual(dynamic_budget(s)["additional_cap_mb"], 350)

    def test_heavy_one_at_a_time_and_xheavy_gate(self):
        self.assertEqual(admit_ram(500, heavy_running=1, snap=SNAP)["decision"], "deny")
        self.assertEqual(admit_ram(1000, snap=SNAP)["decision"], "deny")
        self.assertEqual(admit_ram(1000, snap=SNAP, operator_gate=True)["decision"], "admit")

if __name__ == "__main__":
    unittest.main()
