"""Constants for the Keepsmile LED integration."""

DOMAIN = "keepsmile"

CONF_ADDRESS = "address"
CONF_NAME = "name"

# Seconds to keep the BLE connection open after the last command before
# disconnecting, so the Keepsmile phone app can connect again. The strip
# only accepts one BLE connection at a time.
IDLE_DISCONNECT_SECONDS = 45

# Delay between packets in one command sequence. Writes are
# write-without-response, so blasting them back-to-back can drop packets.
PACKET_DELAY_SECONDS = 0.08

DEFAULT_BRIGHTNESS = 255
DEFAULT_RGB = (255, 255, 255)
DEFAULT_EFFECT_SPEED = 50
