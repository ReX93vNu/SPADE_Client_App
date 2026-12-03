cat << 'EOF' > test_bnc_adc.py
import statistics
import time
import board
import busio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn

# Voltage divider: BNC Po -> 5.1k -> A1 -> 2k -> GND
R1_KOHM = 5.1
R2_KOHM = 2.0
DIVIDER_SCALE = (R1_KOHM + R2_KOHM) / R2_KOHM  # 3.55x
SAMPLES_PER_READ = 15


def main():
    i2c = busio.I2C(board.SCL, board.SDA)
    ads = ADS.ADS1115(i2c, address=0x48)
    ads.gain = 1  # +/- 4.096V range (safe for 3.3V VDD)

    channel_a1 = AnalogIn(ads, getattr(ADS, "P1", 1))
    baseline_bnc_v = None

    print("=== SPADE BNC / ADS1115 Live Test (Channel A1 | 5.1k/2k Divider) ===")
    print("Swap pH, Nitrate ISE, or Potassium ISE into BNC. Press Ctrl+C to stop.\n")

    try:
        while True:
            adc_voltages = []
            raw_counts = []

            for _ in range(SAMPLES_PER_READ):
                adc_voltages.append(channel_a1.voltage)
                raw_counts.append(channel_a1.value)
                time.sleep(0.01)

            avg_adc_v = statistics.mean(adc_voltages)
            avg_raw = int(statistics.mean(raw_counts))
            bnc_v = avg_adc_v * DIVIDER_SCALE

            if baseline_bnc_v is None:
                baseline_bnc_v = bnc_v

            delta_mv = (bnc_v - baseline_bnc_v) * 1000.0
            approx_ph = 7.0 + ((2.50 - bnc_v) / 0.05916)

            warn = " [WARNING: A1 > 1.45V (BNC > 5.15V)!]" if avg_adc_v >= 1.45 else ""
            print(
                f"Raw: {avg_raw:5d} | "
                f"A1 (Divided): {avg_adc_v:.3f} V | "
                f"BNC Po: {bnc_v:.3f} V | "
                f"Shift: {delta_mv:+7.1f} mV | "
                f"Est pH: {approx_ph:5.2f}{warn}"
            )
            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nStopped BNC/ADC test.")


if __name__ == "__main__":
    main()
EOF
python test_bnc_adc.py