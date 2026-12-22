"""Desktop viewer: receives the camera stream over TCP and shows it live."""

import queue
import socket
import struct
import threading
import tkinter as tk

import cv2
import numpy as np
from PIL import Image, ImageTk

PORT = 4444
VIEW_SIZE = (640, 480)


def read_exactly(conn, count):
    """Read count bytes from the stream, or return None if it closed."""
    data = bytearray()
    while len(data) < count:
        chunk = conn.recv(count - len(data))
        if not chunk:
            return None
        data += chunk
    return bytes(data)


class StreamServer(threading.Thread):
    """Accepts one camera at a time and keeps only its newest frame."""

    def __init__(self, port=PORT):
        super().__init__(daemon=True)
        self.frames = queue.Queue(maxsize=1)
        self.conn = None
        self.listener = socket.create_server(("", port))

    def run(self):
        while True:
            print(f"Waiting for a camera on port {self.listener.getsockname()[1]}...")
            conn, address = self.listener.accept()
            print(f"Camera connected: {address[0]}")
            self.conn = conn
            try:
                self.receive_frames(conn)
            except OSError as e:
                print(f"Connection error: {e}")
            finally:
                self.conn = None
                conn.close()
                print("Camera disconnected")

    def receive_frames(self, conn):
        while True:
            header = read_exactly(conn, 4)
            if header is None:
                return
            image = read_exactly(conn, struct.unpack(">I", header)[0])
            if image is None:
                return
            frame = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                continue   # damaged JPEG: skip it, the length prefix keeps us in sync

            try:
                self.frames.get_nowait()   # drop a frame that was never shown
            except queue.Empty:
                pass
            self.frames.put(frame)

    def send(self, command):
        conn = self.conn
        if conn is None:
            print("No camera connected")
            return
        try:
            conn.sendall(command)
        except OSError as e:
            print(f"Could not send command: {e}")


class Viewer:
    def __init__(self, root, server):
        self.root = root
        self.server = server
        root.title("ESP32 Camera")

        self.canvas = tk.Canvas(root, width=VIEW_SIZE[0], height=VIEW_SIZE[1], bg="black")
        self.canvas.pack()
        self.image_item = self.canvas.create_image(0, 0, anchor=tk.NW)

        buttons = tk.Frame(root)
        buttons.pack(pady=10)
        tk.Button(buttons, text="START", bg="green", fg="white",
                  command=lambda: server.send(b"START")).pack(side=tk.LEFT, padx=10)
        tk.Button(buttons, text="STOP", bg="red", fg="white",
                  command=lambda: server.send(b"STOP")).pack(side=tk.LEFT, padx=10)

        self.show_next_frame()

    def show_next_frame(self):
        try:
            frame = self.server.frames.get_nowait()
        except queue.Empty:
            pass
        else:
            frame = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), VIEW_SIZE)
            self.photo = ImageTk.PhotoImage(Image.fromarray(frame))
            self.canvas.itemconfig(self.image_item, image=self.photo)
        self.root.after(15, self.show_next_frame)


def main():
    server = StreamServer()
    server.start()
    root = tk.Tk()
    Viewer(root, server)
    root.mainloop()


if __name__ == "__main__":
    main()
