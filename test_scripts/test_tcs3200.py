cat << 'EOF' > test_tcs3200.py
import time
import RPi.GPIO as GPIO

# BOARD pinout matching SPADE Wiring sheet
PIN_S0 = 7
PIN_S1 = 29
PIN_S2 = 31
PIN_S3 = 32
PIN_OUT = 33
PIN_LED = 36

SAMPLE_WINDOW_SEC = 0.15


def setup_gpio():
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BOARD)

    for pin in (PIN_S0, PIN_S1, PIN_S2, PIN_S3, PIN_LED):
        GPIO.setup(pin, GPIO.OUT)

    GPIO.setup(PIN_OUT, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    # 20% output frequency scaling (S0=HIGH, S1=LOW)
    GPIO.output(PIN_S0, GPIO.HIGH)
    GPIO.output(PIN_S1, GPIO.LOW)

    # Turn on white illumination LEDs
    GPIO.output(PIN_LED, GPIO.HIGH)


def measure_frequency(s2_state, s3_state, duration=SAMPLE_WINDOW_SEC):
    GPIO.output(PIN_S2, s2_state)
    GPIO.output(PIN_S3, s3_state)
    time.sleep(0.01)

    pulses = 0
    prev_state = GPIO.input(PIN_OUT)
    start_time = time.perf_counter()
    end_time = start_time + duration

    while time.perf_counter() < end_time:
        curr_state = GPIO.input(PIN_OUT)
        if prev_state == 0 and curr_state == 1:
            pulses += 1
        prev_state = curr_state

    elapsed = time.perf_counter() - start_time
    return pulses / elapsed if elapsed > 0 else 0.0


def main():
    setup_gpio()
    print("=== SPADE TCS3200 Colorimetric Live Test ===")
    print("LEDs ON (Pin 36). Press Ctrl+C to stop.\n")

    try:
        while True:
            red_hz = measure_frequency(GPIO.LOW, GPIO.LOW)
            green_hz = measure_frequency(GPIO.HIGH, GPIO.HIGH)
            blue_hz = measure_frequency(GPIO.LOW, GPIO.HIGH)
            clear_hz = measure_frequency(GPIO.HIGH, GPIO.LOW)

            print(
                f"Red: {red_hz:8.1f} Hz | "
                f"Green: {green_hz:8.1f} Hz | "
                f"Blue: {blue_hz:8.1f} Hz | "
                f"Clear: {clear_hz:8.1f} Hz"
            )
            time.sleep(0.4)

    except KeyboardInterrupt:
        print("\nTurning off LEDs and cleaning up GPIO...")
    finally:
        GPIO.output(PIN_LED, GPIO.LOW)
        GPIO.cleanup()


if __name__ == "__main__":
    main()
EOF
python test_tcs3200.py