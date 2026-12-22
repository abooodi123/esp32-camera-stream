# ESP32-S3 Camera Stream

A small wireless camera. A microcontroller captures JPEG images and sends them over Wi-Fi to a desktop viewer, which shows them live and can start and stop the stream.

**Built with:** MicroPython, Python (Tkinter, OpenCV), TCP sockets, ESP32-S3, ArduCAM OV2640

![The viewer on a laptop showing the live stream](docs/stream.gif)

*The camera is pointed at the laptop, so the viewer shows itself. Recorded with an earlier version of the code.*

## How it works

```mermaid
sequenceDiagram
    participant D as ESP32-S3
    participant V as Desktop viewer
    D->>V: Connect over TCP, port 4444
    V->>D: START
    loop Until STOP
        D->>V: 4-byte length
        D->>V: JPEG image
    end
    V->>D: STOP
```

- **Framing.** TCP is a stream with no message boundaries, so each image is preceded by its length (4 bytes, big-endian). The viewer always knows where one image ends and the next begins.
- **Low delay.** The viewer keeps only the newest image, so a slow screen never builds up a backlog.
- **JPEG in the sensor.** The OV2640 returns to raw mode whenever its resolution changes, which makes frames of about 150 KB. The driver turns JPEG back on afterwards, and frames shrink to a few kilobytes.
- **Status light.** Yellow while joining Wi-Fi, blue when joined, red when connected and idle, green while streaming.

## Hardware

An ESP32-S3 board and an ArduCAM Mini 2MP Plus (OV2640).

| Signal | ESP32-S3 pin |
|---|---|
| Camera SCK, MISO, MOSI, CS | 12, 11, 10, 9 |
| Camera SDA, SCL | 13, 14 |
| Camera clock (24 MHz) | 1 |
| On-board RGB LED | 38 |

## Run it

**On the PC**, with Python 3:

```sh
pip install -r server/requirements.txt
python server/viewer.py
```

**On the ESP32-S3**, with MicroPython installed:

1. Copy `device/config.example.py` to `device/config.py`, then enter your Wi-Fi details and the PC's IP address.
2. Copy the `.py` files in `device/` to the board, for example with Thonny.
3. Run `main.py`, then press **START** in the viewer.

## Limitations

The stream is not encrypted and has no login, so use it only on a network you trust.

## Credits

The camera driver is a MicroPython port of [ArduCAM's CircuitPython driver](https://github.com/ArduCAM/PICO_SPI_CAM). Its license is in [`device/LICENSE-ArduCAM`](device/LICENSE-ArduCAM).
