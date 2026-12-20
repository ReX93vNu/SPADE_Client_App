"""52Pi UPS Plus (EP-0136) I2C helper for battery telemetry and clean shutdown."""

import shutil
import subprocess
import sys

UPS_I2C_BUS = 1
UPS_I2C_ADDR = 0x17

REG_BAT_V_L = 0x05
REG_BAT_V_H = 0x06
REG_TYPEC_V_L = 0x07
REG_TYPEC_V_H = 0x08
REG_MICRO_V_L = 0x09
REG_MICRO_V_H = 0x0A
REG_BAT_CAP_L = 0x13
REG_BAT_CAP_H = 0x14
REG_SHUTDOWN_CD = 0x18
REG_BACK_TO_AC = 0x19

CHARGER_DETECT_MV = 4000

# Calibrated 18650 voltage -> % curves (mV, %) aligned with 3500 mV graceful shutdown
_DISCHARGE_CURVE = (
    (3500, 0),
    (3575, 10),
    (3650, 25),
    (3750, 45),
    (3850, 65),
    (3950, 80),
    (4040, 90),
    (4120, 100),
)

_CHARGE_CURVE = (
    (3580, 0),
    (3680, 10),
    (3780, 25),
    (3880, 45),
    (3970, 65),
    (4050, 80),
    (4130, 90),
    (4200, 100),
)


def _voltage_to_percent(vbat_mv, charging=False):
    curve = _CHARGE_CURVE if charging else _DISCHARGE_CURVE
    if vbat_mv <= curve[0][0]:
        return 0
    if vbat_mv >= curve[-1][0]:
        return 100
    for (v_lo, p_lo), (v_hi, p_hi) in zip(curve, curve[1:]):
        if v_lo <= vbat_mv <= v_hi:
            ratio = (vbat_mv - v_lo) / (v_hi - v_lo)
            return int(round(p_lo + ratio * (p_hi - p_lo)))
    return 0


def _find_i2c_tool(tool_name):
    for candidate in (
        shutil.which(tool_name),
        f"/usr/sbin/{tool_name}",
        f"/usr/bin/{tool_name}",
        f"/sbin/{tool_name}",
    ):
        if candidate and shutil.which(candidate):
            return candidate
    return None


def _get_smbus_class():
    for module_name in ("smbus2", "smbus"):
        try:
            module = __import__(module_name)
            return module.SMBus
        except Exception:
            continue
    return None


def _read_registers_smbus(registers, bus_num=UPS_I2C_BUS, addr=UPS_I2C_ADDR):
    smbus_cls = _get_smbus_class()
    if smbus_cls is None:
        return None

    values = {}
    bus = smbus_cls(bus_num)
    try:
        for reg in registers:
            values[reg] = bus.read_byte_data(addr, reg)
    finally:
        try:
            bus.close()
        except Exception:
            pass
    return values


def _read_registers_cli(registers, bus_num=UPS_I2C_BUS, addr=UPS_I2C_ADDR):
    i2cget = _find_i2c_tool("i2cget")
    if not i2cget:
        return None

    values = {}
    for reg in registers:
        res = subprocess.run(
            [i2cget, "-y", str(bus_num), hex(addr), hex(reg)],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if res.returncode != 0:
            return None
        values[reg] = int(res.stdout.strip(), 16)
    return values


def _write_register(reg, value, bus_num=UPS_I2C_BUS, addr=UPS_I2C_ADDR):
    smbus_cls = _get_smbus_class()
    if smbus_cls is not None:
        bus = smbus_cls(bus_num)
        try:
            bus.write_byte_data(addr, reg, value & 0xFF)
            return True
        finally:
            try:
                bus.close()
            except Exception:
                pass

    i2cset = _find_i2c_tool("i2cset")
    if not i2cset:
        return False

    res = subprocess.run(
        [i2cset, "-y", str(bus_num), hex(addr), hex(reg), hex(value & 0xFF)],
        capture_output=True,
        text=True,
        timeout=2,
        check=False,
    )
    return res.returncode == 0


def read_ups_status(bus_num=UPS_I2C_BUS, addr=UPS_I2C_ADDR):
    """Returns {'percent': int, 'charging': bool} from the 52Pi UPS Plus, or None."""
    if not sys.platform.startswith("linux"):
        return None

    registers = (
        REG_BAT_V_L,
        REG_BAT_V_H,
        REG_TYPEC_V_L,
        REG_TYPEC_V_H,
        REG_MICRO_V_L,
        REG_MICRO_V_H,
        REG_BAT_CAP_L,
        REG_BAT_CAP_H,
    )

    try:
        data = _read_registers_smbus(registers, bus_num=bus_num, addr=addr)
        if data is None:
            data = _read_registers_cli(registers, bus_num=bus_num, addr=addr)
        if not data:
            return None

        typec_mv = (data[REG_TYPEC_V_H] << 8) | data[REG_TYPEC_V_L]
        micro_mv = (data[REG_MICRO_V_H] << 8) | data[REG_MICRO_V_L]
        charging = (typec_mv > CHARGER_DETECT_MV) or (micro_mv > CHARGER_DETECT_MV)

        vbat_mv = (data[REG_BAT_V_H] << 8) | data[REG_BAT_V_L]
        if vbat_mv > 0:
            percent = _voltage_to_percent(vbat_mv, charging=charging)
        else:
            raw_percent = (data[REG_BAT_CAP_H] << 8) | data[REG_BAT_CAP_L]
            percent = max(0, min(100, int(raw_percent)))

        return {"percent": percent, "charging": charging}
    except Exception:
        return None


def prepare_ups_shutdown(cutoff_delay_seconds=30, bus_num=UPS_I2C_BUS, addr=UPS_I2C_ADDR):
    """Keeps Back-to-AC disabled and arms the UPS power-cut countdown before OS halt."""
    if not sys.platform.startswith("linux"):
        return False

    delay = max(10, min(255, int(cutoff_delay_seconds)))
    try:
        _write_register(REG_BACK_TO_AC, 0, bus_num=bus_num, addr=addr)
        return _write_register(REG_SHUTDOWN_CD, delay, bus_num=bus_num, addr=addr)
    except Exception:
        return False
