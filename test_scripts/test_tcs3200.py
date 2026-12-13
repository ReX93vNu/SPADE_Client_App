import time
import RPi.GPIO as GPIO

# BOARD pinout matching SPADE Wiring sheet
PIN_S0 = 7
PIN_S1 = 29
PIN_S2 = 31
PIN_S3 = 32
PIN_OUT = 33
PIN_WHITE_LED = 36  # TCS3200 onboard white LEDs
PIN_RED_LED = 16    # External Red LED (BCM GPIO 23)

USE_RED_LED = True  # True = Red LED (Pin 16) ON, White LEDs (Pin 36) OFF
SAMPLE_WINDOW_SEC = 0.15


def setup_gpio():
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BOARD)

    for pin in (PIN_S0, PIN_S1, PIN_S2, PIN_S3):
        GPIO.setup(pin, GPIO.OUT)

    GPIO.setup(PIN_WHITE_LED, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(PIN_RED_LED, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(PIN_OUT, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    # 20% output frequency scaling (S0=HIGH, S1=LOW)
    GPIO.output(PIN_S0, GPIO.HIGH)
    GPIO.output(PIN_S1, GPIO.LOW)

    # Turn on the selected illumination source
    if USE_RED_LED:
        GPIO.output(PIN_RED_LED, GPIO.HIGH)
    else:
        GPIO.output(PIN_WHITE_LED, GPIO.HIGH)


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
    active_led = "Red LED (Pin 16)" if USE_RED_LED else "White LEDs (Pin 36)"
    print("=== SPADE TCS3200 Colorimetric Live Test ===")
    print(f"Active Light: {active_led}. Press Ctrl+C to stop.\n")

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
        print("\nTurning off LEDs...")
    finally:
        GPIO.output(PIN_RED_LED, GPIO.LOW)
        GPIO.output(PIN_WHITE_LED, GPIO.LOW)
        # Clean up only signal pins so Pins 16 and 36 stay driven LOW
        GPIO.cleanup([PIN_S0, PIN_S1, PIN_S2, PIN_S3, PIN_OUT])


if __name__ == "__main__":
    main()