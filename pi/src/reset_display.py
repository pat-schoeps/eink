import RPi.GPIO as GPIO
import time

RESET_PIN = 17
BUSY_PIN = 24

def reset_display():
    """Hardware reset the IT8951 display controller."""
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(RESET_PIN, GPIO.OUT)
    GPIO.setup(BUSY_PIN, GPIO.IN)

    # Pulse reset low then high
    GPIO.output(RESET_PIN, GPIO.LOW)
    time.sleep(0.1)
    GPIO.output(RESET_PIN, GPIO.HIGH)
    time.sleep(0.5)

    # Wait for BUSY to go low (ready)
    start = time.time()
    while GPIO.input(BUSY_PIN) == 1:
        if time.time() - start > 5:
            print("Warning: Display BUSY timeout after reset")
            break
        time.sleep(0.05)

    # Don't cleanup - let IT8951 library take over
    return True

if __name__ == "__main__":
    reset_display()
    print("Display reset complete")
