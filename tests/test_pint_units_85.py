import sys, os, pytest
sys.path.insert(0, "src")
class TestPintUnits85:
    def test_pint_free_ram(self):
        from fangbridge.utils.pint_units import free_ram
        ram = free_ram()
        assert ram is not None
        
    
    def test_pint_check_ram_with_value(self):
        from fangbridge.utils.pint_units import check_ram_threshold
        result = check_ram_threshold(800)  # Pass 800 MB directly
        assert isinstance(result, str)
    
    def test_pint_constants_exist(self):
        from fangbridge.utils.pint_units import RAM_BALANCED, RAM_ECONOMY, RAM_SURVIVAL
        assert RAM_BALANCED is not None
        assert RAM_ECONOMY is not None
        assert RAM_SURVIVAL is not None
    
    def test_pint_disk_constants(self):
        from fangbridge.utils.pint_units import DISK_WARN, DISK_CRITICAL
        assert DISK_WARN is not None
        assert DISK_CRITICAL is not None
