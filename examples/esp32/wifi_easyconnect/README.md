# WiFi EasyConnect

This example shows how to use the WiFi-EasyConnect capabilities of ESP32 chips,
allowing to let ESP32 boards join WiFi networks using a device that supports
enrolling EasyConnect-capable devices (usually an Android phone).

To run this example you need to flash a MicroPython firmware that has been
compiled with the settings from `ports/esp32/boards/sdkconfig.dpp` first.  This
functionality takes up a fair bit of firmware space when enabled, and thus it is
not compiled in by default.

On a suitable firmware, you can run the `easyconnect.py` script in this
directory via `mpconnect run easyconnect.py`, and then follow the on-screen
instructions (reported here as well for convenience):

- Copy the printed QR code payload string into a QR code generator (single line,
  no trailing LF character) and generate a suitable code
- On an Android device connected to a WiFi network whose router supports
  EasyConnect, open the details panel of your current WiFi network, then tap on
  `Add device`
- Scan the QR code using the phone and confirm the action
- If everything goes as expected, the ESP32 board will report that network
  configuration settings have been received and will attempt to join the WiFi
  network

If you copy the supplied `qrcode.py` module to the device's flash first, you can
skip the first step after running the example (generating the QR code), as the
board will do it for you and print the resulting QR Code to the serial port.

**Note**

EasyConnect is currently *not* supported by iOS/iPadOS/etc. devices.  Apple uses
a different protocol and QR code format to achieve the same result (called
"Wireless Accessory Configuration").

---

The supplied `qrcode.py` file is a modified version of the
[`python-qrcode`](https://github.com/lincolnloop/python-qrcode) Python package,
updated to make it work with MicroPython limitations and packaged into a single
file.  This has not been tested on anything except generating EasyConnect QR
codes.

The original licence for the `python-qrcode` package can be found in this
directory as `LICENCE.qrcode`.

The modifications that have been made, besides repacking, are as follows:

- Precomputed as many table values as possible for a faster startup and a lower
  memory footprint and convert those into byte arrays whenever possible
- Removed calls to `math.floor` as they can be replaced with integer divisions
- Added a fallback for `bisect_left` if the `bisect` module is not available
- Made `Polynomial.__mod__` iterative rather than recursive
- Reworked code that referenced `typing.NamedTuple` to access values via named
  index constants
- Removed references to `re.escape` and fill in the precomputed output recorded
  from CPython
- Added a workaround for the lack of `re.Match.start()` and `re.Match.end()`
- Removed typing information as they required support for CPython 3.9+ type
  unions syntax
- Removed checks for output streams being TTYs, now they are all assumed as TTYs
- Removed code for interfacing with libraries to create QR code image files
- Removed calls to `.flush()` when writing QR codes to a stream
