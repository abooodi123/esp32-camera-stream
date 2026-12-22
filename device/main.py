"""Streams JPEG frames from an OV2640 camera to a PC over TCP."""

import socket
import struct
import time

import neopixel
import network
from machine import Pin, PWM

import config
from arducam import OV2640Camera
from ov2640_reg import OV2640_160x120_JPEG

SERVER_PORT = 4444
LED_PIN = 38
CAMERA_CLOCK_PIN = 1

OFF = (0, 0, 0)
RED = (255, 0, 0)       # connected and idle, or an error
GREEN = (0, 255, 0)     # streaming
BLUE = (0, 0, 255)      # Wi-Fi connected
YELLOW = (255, 255, 0)  # connecting to Wi-Fi

led = neopixel.NeoPixel(Pin(LED_PIN, Pin.OUT), 1)


def set_color(color):
    led[0] = color
    led.write()


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("Connecting to Wi-Fi...")
        wlan.connect(config.WIFI_SSID, config.WIFI_PASSWORD)
        for _ in range(10):
            if wlan.isconnected():
                break
            set_color(YELLOW)
            time.sleep_ms(500)
            set_color(OFF)
            time.sleep_ms(500)
    if not wlan.isconnected():
        raise OSError("Wi-Fi connection failed")
    print("Wi-Fi connected:", wlan.ifconfig()[0])
    set_color(BLUE)


def read_command(sock):
    """Return the latest command bytes, or None if nothing has arrived."""
    sock.settimeout(0.01)
    try:
        data = sock.recv(1024)
    except OSError:
        return None   # timed out: no command waiting
    finally:
        sock.settimeout(None)
    if not data:
        raise OSError("server closed the connection")
    return data


def send_frame(sock, image):
    # A 4-byte big-endian length tells the server where each JPEG ends
    sock.sendall(struct.pack(">I", len(image)))
    sock.sendall(image)


def stream(camera, sock):
    streaming = False
    set_color(RED)

    while True:
        command = read_command(sock)
        if command:
            # If several commands arrived together, the last one wins
            streaming = command.rfind(b"START") > command.rfind(b"STOP")
            set_color(GREEN if streaming else RED)

        if streaming:
            image = camera.capture()
            if image:
                send_frame(sock, image)


def main():
    # The sensor needs an external clock before it answers on I2C
    clock = PWM(Pin(CAMERA_CLOCK_PIN), freq=24000000, duty=512)

    try:
        camera = OV2640Camera()
        camera.set_jpeg_size(OV2640_160x120_JPEG)
        connect_wifi()

        sock = socket.socket()
        try:
            sock.connect((config.SERVER_IP, SERVER_PORT))
            print("Connected to the server")
            stream(camera, sock)
        finally:
            sock.close()
    except OSError as e:
        print("Stopped:", e)
        set_color(RED)
    finally:
        clock.deinit()


if __name__ == "__main__":
    main()
