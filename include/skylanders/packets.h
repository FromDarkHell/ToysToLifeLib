#pragma once

#include "skylanders/packet.h"
#include <cassert>

namespace Skylanders
{
    /**
     * @brief A RESET packet is sent to the portal to reset it. It has no actual payload.
     *
     */
    struct ResetPacket : CommandPacket
    {
        const uint8_t *payload() const override { return nullptr; }
        uint8_t payloadSize() const override { return 0; }

        static CommandPacket build()
        {
            return CommandPacket::build(static_cast<uint8_t>(GatewayCommand::RESET));
        }
    };

    /**
     * @brief An Activate packet is sent to the portal to enable status outputs.
     *
     */
    struct ActivatePacket : CommandPacket
    {
        static CommandPacket build(bool enable = true)
        {
            const uint8_t payload[1] = {enable ? (uint8_t)0x01 : (uint8_t)0x00};

            return CommandPacket::build(static_cast<uint8_t>(GatewayCommand::ACTIVATE), payload, sizeof(payload));
        }

        static bool fromCommand(const CommandPacket &packet)
        {
            return packet.payload()[0] == 0x01;
        }
    };

    /**
     * @brief An ActivateSpeaker packet is sent to the portal to enable/disable the speaker output.
     *
     */
    struct ActivateSpeakerPacket : ActivatePacket
    {
        static CommandPacket build(bool enable = true)
        {
            const uint8_t payload[1] = {enable ? (uint8_t)0x01 : (uint8_t)0x00};

            return CommandPacket::build(static_cast<uint8_t>(GatewayCommand::AUDIO), payload, sizeof(payload));
        }
    };

    /**
     * @brief A Status packet asks the portal for its figure status.
     *
     */
    struct StatusPacket : CommandPacket
    {
        static CommandPacket build()
        {
            return CommandPacket::build(static_cast<uint8_t>(GatewayCommand::STATUS));
        }
    };

    /**
     * @brief A color packet is used to change the color of the LED(s).
     * On the Trap Team portal, this will change the color of all of the lights (sides included).
     *
     * When parsed, it will always return a PadLocation of ALL, since the color is applied to all lights.
     * The Trap Team portal has a separate SideLightPacket for changing the side lights independently.
     */
    struct ColorPacket : CommandPacket
    {
        struct ColorStatus
        {
            PadLocation padLocation;
            PadColor color;
        };

        static CommandPacket build(PadLocation pad, const PadColor &color)
        {
            assert(pad == PadLocation::ALL && "ColorPacket: Invalid pad location for Skylanders");

            const uint8_t payload[3] = {color.r, color.g, color.b};
            return CommandPacket::build(static_cast<uint8_t>(GatewayCommand::COLOR), payload, sizeof(payload));
        }

        static ColorStatus fromCommand(const CommandPacket &packet)
        {
            const PadColor padColor = PadColor::fromBuffer(&packet.payload()[0]);

            return {PadLocation::ALL, padColor};
        }
    };

    /**
     * @brief A SideLight packet is used explicitly for the Trap Team portal (which has little lights on the side).
     * This only would accept a PadLocation of LEFT or RIGHT, and will assert if given CENTER or ALL.
     *
     */
    struct SideLightPacket : ColorPacket
    {
        static CommandPacket build(PadLocation pad, const PadColor &color)
        {
            uint8_t properPad = 0xFF;
            switch (pad)
            {
            case PadLocation::CENTER:
            case PadLocation::ALL:
                assert(false && "SideLightPacket: Invalid pad location for Skylanders");
                break;
            case PadLocation::RIGHT:
                properPad = 0x00;
                break;
            case PadLocation::LEFT:
                properPad = 0x02;
                break;
            }

            assert(properPad != 0xFF && "SideLightPacket: Invalid pad location for Skylanders");

            const uint8_t payload[4] = {properPad, color.r, color.g, color.b};
            return CommandPacket::build(static_cast<uint8_t>(GatewayCommand::SIDE_LIGHT), payload, sizeof(payload));
        }

        static ColorStatus fromCommand(const CommandPacket &packet)
        {
            PadLocation padLocation = PadLocation::ALL;
            switch (packet.payload()[0])
            {
            case 0x00:
                padLocation = PadLocation::RIGHT;
                break;
            case 0x02:
                padLocation = PadLocation::LEFT;
                break;
            default:
                assert(false && "SideLightPacket: Invalid pad location for Skylanders");
                break;
            }

            const PadColor padColor = PadColor::fromBuffer(&packet.payload()[1]);

            return {padLocation, padColor};
        }
    };

    // TODO: Implement fade (?)

    /**
     * @brief This packet is used to control the brightness of the trap light on Trap Team portals.
     * Technically, this uses the same command type as SideLightPacket, but the payload ends up being different sooooo....
     */
    struct TrapLightPacket : CommandPacket
    {
        static CommandPacket build(uint8_t brightness)
        {
            const uint8_t payload[2] = {0x01, brightness};
            return CommandPacket::build(static_cast<uint8_t>(GatewayCommand::SIDE_LIGHT), payload, sizeof(payload));
        }

        static uint8_t fromCommand(const CommandPacket &packet)
        {
            const uint8_t brightness = packet.payload()[1];

            return brightness;
        }
    };
}