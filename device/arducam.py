"""MicroPython driver for the ArduCAM Mini 2MP Plus (OV2640).

Ported from ArduCAM's CircuitPython driver (https://github.com/ArduCAM/PICO_SPI_CAM)
to MicroPython on the ESP32-S3. See LICENSE-ArduCAM.
"""

import time

from machine import Pin, SPI, SoftI2C

from ov2640_reg import OV2640_320x240_JPEG, OV2640_JPEG, OV2640_JPEG_INIT, OV2640_YUV422

# ArduCAM controller registers and flags
REG_FIFO = 0x04
REG_TRIGGER = 0x41
FIFO_CLEAR = 0x01
FIFO_START = 0x02
CAPTURE_DONE = 0x08

MAX_FRAME_BYTES = 40000   # anything larger is a raw frame, not a JPEG


class OV2640Camera:
    def __init__(self):
        self.cs = Pin(9, Pin.OUT, value=1)
        self.spi = SPI(1, baudrate=4000000, sck=Pin(12), mosi=Pin(10), miso=Pin(11))
        self.i2c = SoftI2C(scl=Pin(14), sda=Pin(13), freq=100000)

        devices = self.i2c.scan()
        if not devices:
            raise OSError("camera not found on I2C")
        self.i2c_address = devices[0]

        # Reset the ArduCAM controller
        self.spi_write(0x07, 0x80)
        time.sleep_ms(100)
        self.spi_write(0x07, 0x00)
        time.sleep_ms(100)

        self.write_register(0xFF, 0x01)
        sensor_id = (self.read_register(0x0A), self.read_register(0x0B))
        if sensor_id not in ((0x26, 0x40), (0x26, 0x42)):
            raise OSError("camera is not an OV2640")

        self.write_register(0x12, 0x80)   # reset the sensor
        time.sleep_ms(100)
        self.write_registers(OV2640_JPEG_INIT)
        self.write_registers(OV2640_YUV422)
        self.write_registers(OV2640_JPEG)
        self.write_register(0xFF, 0x01)
        self.write_register(0x15, 0x00)
        self.write_registers(OV2640_320x240_JPEG)

    def write_register(self, addr, val):
        buffer = bytearray(2)
        buffer[0] = addr
        buffer[1] = val
        self.i2c.writeto(self.i2c_address, buffer)

    def read_register(self, addr):
        buffer = bytearray(1)
        buffer[0] = addr
        self.i2c.writeto(self.i2c_address, buffer)
        self.i2c.readfrom_into(self.i2c_address, buffer)
        return buffer[0]

    def spi_write(self, address, value):
        maskbits = 0x80
        buffer = bytearray(2)
        buffer[0] = address | maskbits
        buffer[1] = value
        self.cs.value(0)
        self.spi.write(buffer)
        self.cs.value(1)

    def spi_read(self, address):
        maskbits = 0x7f
        buffer = bytearray(1)
        buffer[0] = address & maskbits
        self.cs.value(0)
        self.spi.write(buffer)
        self.spi.readinto(buffer)
        self.cs.value(1)
        return buffer

    def set_fifo_burst(self):
        buffer = bytearray(1)
        buffer[0] = 0x3c
        self.spi.write(buffer)

    def write_registers(self, reg_value):
        for addr, val in reg_value:
            if addr == 0xFF and val == 0xFF:   # end of table
                return
            self.write_register(addr, val)
            time.sleep_ms(1)

    def set_jpeg_size(self, registers):
        """Set the resolution with one of the OV2640_*_JPEG tables, then turn JPEG on."""
        self.write_registers(registers)
        time.sleep(1)

        # Changing the resolution puts the sensor back in raw mode, so JPEG comes last
        self.write_register(0xFF, 0x01)
        self.write_register(0xE0, 0x14)   # enable JPEG compression
        self.write_register(0xD3, 0x16)
        self.write_register(0xFF, 0x00)
        self.write_register(0xDA, 0x10)   # JPEG output
        time.sleep_ms(500)

    def capture(self, timeout_ms=1000):
        """Take one picture and return it as JPEG bytes, or None if it failed."""
        self.spi_write(REG_FIFO, FIFO_CLEAR)
        self.spi_write(REG_FIFO, FIFO_START)

        start = time.ticks_ms()
        while not self.spi_read(REG_TRIGGER)[0] & CAPTURE_DONE:
            if time.ticks_diff(time.ticks_ms(), start) > timeout_ms:
                return None

        length = (((self.spi_read(0x44)[0] & 0x7F) << 16)
                  | (self.spi_read(0x43)[0] << 8)
                  | self.spi_read(0x42)[0])
        if not 0 < length < MAX_FRAME_BYTES:
            return None

        self.cs.value(0)
        self.set_fifo_burst()
        image = self.spi.read(length)
        self.cs.value(1)
        return image
