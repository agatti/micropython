from network import WLAN
import io
import time
import sys

HAS_QR = False
try:
    import qrcode

    HAS_QR = True
except ImportError:
    pass


# Known EasyConnect-related error codes as of ESP-IDF 5.5.6.

ESP_ERR_WIFI_BASE = 0x3000
ERRORS = {
    ESP_ERR_WIFI_BASE + 151: "ESP_ERR_DPP_FAILURE",
    ESP_ERR_WIFI_BASE + 152: "ESP_ERR_DPP_TX_FAILURE",
    ESP_ERR_WIFI_BASE + 153: "ESP_ERR_DPP_INVALID_ATTR",
    ESP_ERR_WIFI_BASE + 154: "ESP_ERR_DPP_AUTH_TIMEOUT",
    ESP_ERR_WIFI_BASE + 155: "ESP_ERR_DPP_INVALID_LIST",
    ESP_ERR_WIFI_BASE + 156: "ESP_ERR_DPP_CONF_TIMEOUT",
}

# These can be changed to let the device listen for EasyConnect packets on one
# or more custom WiFi channels.

LISTENING_CHANNELS = (1, 6, 11)

print(
    "Listening on {} out of {} available channels...".format(
        len(LISTENING_CHANNELS), WLAN.DPP_MAX_CHANNELS
    )
)

wlan = WLAN(WLAN.IF_STA)
wlan.active(True)
while not wlan.active():
    time.sleep(0.1)

payload = wlan.dpp_start(LISTENING_CHANNELS)

if HAS_QR:
    qr_generator = qrcode.QRCode()
    qr_generator.add_data(payload)
    print("Scan this QR code from a phone connected to an EasyConnect-enabled access point:\n\n")
    qr_generator.print_ascii()
    print("or generate a QR code using the following payload:\n")
    print(payload + "\n")
else:
    print(
        "Generate a QR code with the following payload and scan it from a phone connected to an EasyConnect-enabled access point:\n"
    )
    print(payload + "\n")

while True:
    state, error_code = wlan.dpp_state()
    if state != WLAN.DPP_STATE_WAIT:
        break
    print("Waiting for configuration data", end="\r")
    time.sleep(0.5)

wlan.dpp_stop()

if state == WLAN.DPP_STATE_READY:
    print("WLAN interface configured, connecting to network...")
    wlan.connect()
    while not wlan.isconnected():
        time.sleep(0.5)
    print("Device connected, output of WLAN.ifconfig(): ", wlan.ifconfig())
elif state == WLAN.DPP_STATE_ERROR:
    name = ERRORS.get(error_code) or "ESP_ERR_WIFI_BASE + {}".format(
        error_code - ESP_ERR_WIFI_BASE
    )
    print("Failed to configure WLAN interface ({})".format(name))
else:
    print("Unexpected EasyConnect state {} with error code {}".format(state, error_code))
