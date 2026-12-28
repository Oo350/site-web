from types import SimpleNamespace

from nitro_monitor.services.hardware import HardwareService


class FakeWMI:
    def Win32_Processor(self):
        return [SimpleNamespace(Name="CPU test", Manufacturer="Fabricant", NumberOfCores=4, NumberOfLogicalProcessors=8, MaxClockSpeed=4200)]

    def Win32_VideoController(self):
        return [SimpleNamespace(Name="GPU test", VideoProcessor="GPU", AdapterRAM=2 * 1024**3, DriverVersion="1.2.3")]

    def Win32_DiskDrive(self):
        return [SimpleNamespace(Model="Disque test", InterfaceType="NVMe", Size=1024**4, SerialNumber="SERIAL", Status="OK")]

    def Win32_BaseBoard(self):
        return [SimpleNamespace(Manufacturer="Carte", Product="Modèle", Version="A", SerialNumber="BOARD")]

    def Win32_SystemDriver(self):
        return [SimpleNamespace(Name="demo.sys", PathName="C:\\demo.sys", State="Running", StartMode="Auto")]

    def Win32_PnPSignedDriver(self):
        return [SimpleNamespace(DeviceName="Périphérique test", DriverProvider="Fournisseur", DriverVersion="4.5.6", InfName="demo.inf")]

    def MSAcpi_ThermalZoneTemperature(self):
        return []


class FakeGPUtil:
    @staticmethod
    def getGPUs():
        return [SimpleNamespace(name="GPU test", load=0.5, memoryUsed=1024, memoryTotal=2048, temperature=60)]


def test_wmi_and_gputil_values_are_mapped() -> None:
    snapshot = HardwareService(wmi_connection=FakeWMI(), gputil=FakeGPUtil()).collect()
    assert snapshot.cpu.name == "CPU test"
    assert snapshot.cpu.cores == 4
    assert snapshot.cpu.logical_cores == 8
    assert snapshot.gpus[0].usage_percent == 50.0
    assert snapshot.gpus[0].memory_used_mb == 1024
    assert snapshot.motherboard is not None
    assert snapshot.motherboard.product == "Modèle"
    assert snapshot.physical_disks[0].model == "Disque test"
    assert snapshot.drivers[-1].version == "4.5.6"


def test_psutil_baseline_is_collected() -> None:
    snapshot = HardwareService().collect()
    assert snapshot.cpu.logical_cores > 0
    assert snapshot.memory.total_bytes > 0
    assert snapshot.generated_at.tzinfo is not None
