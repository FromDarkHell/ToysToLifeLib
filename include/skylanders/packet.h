#pragma once

#include "common/packet.h"
#include "skylanders/constants.h"

namespace Skylanders
{
    using Common::PacketValidationError;

    struct BasePacket : Common::BasePacket
    {
        uint8_t type() const { return data[0]; }
        uint8_t length() const { return Common::TOYPAD_MAX_PACKET_SIZE; } // Skylanders packets don't have a length byte
        uint8_t checksum() const { return 0xFF; }                         // Skylanders packets don't have a checksum byte

        const uint8_t *payload() const override { return &data[1]; }
        uint8_t payloadSize() const override { return (Common::TOYPAD_MAX_PACKET_SIZE - 1); }

        PacketValidationError isValid(uint8_t expectedType) const
        {
            if (type() != expectedType)
            {
                return PacketValidationError::BAD_TYPE;
            }

            return PacketValidationError::OK;
        }

        static BasePacket build(uint8_t type, const uint8_t *payload = nullptr, uint8_t payloadLen = 0)
        {
            BasePacket pkt;
            pkt.data[0] = type;

            if (payload && payloadLen > 0)
            {
                memcpy(pkt.data + 1, payload, payloadLen);
            }

            return pkt;
        }
    };

    using CommandPacket = Skylanders::BasePacket;
    using EventPacket = Skylanders::BasePacket;
    using ResponsePacket = Skylanders::BasePacket;
}
