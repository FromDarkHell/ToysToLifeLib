#include "skylanders_demo.h"

#include <Arduino.h>

#include "skylanders/packet.h"
#include "skylanders/packets.h"

using namespace Skylanders;

void runSkylandersDemo()
{
    // Reset the portal, then activate it so it starts sending status reports
    CommandPacket reset = ResetPacket::build();
    Serial.print("RESET packet: ");
    Serial.println(reset.toHexString());

    CommandPacket activate = ActivatePacket::build(/*enable=*/true);
    Serial.print("ACTIVATE packet: ");
    Serial.println(activate.toHexString());
    Serial.printf("  enabled=%s\n", ActivatePacket::fromCommand(activate) ? "true" : "false");

    CommandPacket speaker = ActivateSpeakerPacket::build(/*enable=*/true);
    Serial.print("AUDIO packet: ");
    Serial.println(speaker.toHexString());
    Serial.printf("  enabled=%s\n", ActivateSpeakerPacket::fromCommand(speaker) ? "true" : "false");

    // Set the main portal light to red, and parse it back
    CommandPacket color = ColorPacket::build(PadLocation::ALL, PadColor::Red());
    Serial.print("COLOR packet: ");
    Serial.println(color.toHexString());

    ColorPacket::ColorStatus colorStatus = ColorPacket::fromCommand(color);
    Serial.printf("  color=#%06X\n", colorStatus.color.toHex());

    // Trap Team only: set the left and right side lights independently
    CommandPacket leftLight = SideLightPacket::build(PadLocation::LEFT, PadColor::Green());
    Serial.print("SIDE_LIGHT (left) packet: ");
    Serial.println(leftLight.toHexString());

    ColorPacket::ColorStatus leftStatus = SideLightPacket::fromCommand(leftLight);
    Serial.printf("  left=%s color=#%06X\n",
                  leftStatus.padLocation == PadLocation::LEFT ? "true" : "false",
                  leftStatus.color.toHex());

    CommandPacket rightLight = SideLightPacket::build(PadLocation::RIGHT, PadColor::Blue());
    Serial.print("SIDE_LIGHT (right) packet: ");
    Serial.println(rightLight.toHexString());

    ColorPacket::ColorStatus rightStatus = SideLightPacket::fromCommand(rightLight);
    Serial.printf("  right=%s color=#%06X\n",
                  rightStatus.padLocation == PadLocation::RIGHT ? "true" : "false",
                  rightStatus.color.toHex());

    // Trap Team only: set the trap light brightness
    CommandPacket trapLight = TrapLightPacket::build(/*brightness=*/0x80);
    Serial.print("TRAP_LIGHT packet: ");
    Serial.println(trapLight.toHexString());
    Serial.printf("  brightness=0x%02X\n", TrapLightPacket::fromCommand(trapLight));
}
