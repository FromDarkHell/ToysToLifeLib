#pragma once

#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <constants.h>
#include <tags/mifare_s20.h>
#include <common/usb.h>

using namespace ToysToLifeLib;

namespace Skylanders
{
    constexpr int PLAYPAD_INTERFACE = 0x0000;

    constexpr int PLAYPAD_WRITE_EP_360 = 0x0002;
    static Common::ControlTransferInfo PLAYPAD_WRITE_PS3_TRANSFER = {
        0x21,   // Host-to-Device (OUT)
        0x09,   // SET_REPORT
        0x0200, // Report ID
        0x0000  // Report 0
    };

    constexpr int PLAYPAD_READ_EP = 0x0081;

    constexpr int PLAYPAD_MAX_PACKET_SIZE = 0x0020;
    constexpr int PLAYPAD_DELAY_MS = 100;

    constexpr int AUDIO_SAMPLE_RATE = 8000;

    /**
     * @brief An enum which describes all of the command types.
     */
    enum class GatewayCommand : uint8_t
    {
        ACTIVATE = 'A',
        COLOR = 'C',

        // TODO: Test this command
        FADE = 'J',

        // Trap Team side lights
        SIDE_LIGHT = 'L',

        // Gets the audio firmware version
        AUDIO = 'M',

        READ = 'Q',
        WRITE = 'W',

        // Shuts down the portal
        RESET = 'R',

        // Gets the status of the portal
        STATUS = 'S',

        UNK_V = 'V',
        UNK_Z = 'Z',
    };

    namespace portal_id_detail
    {
        /** Packs a 2-byte portal ID, first byte most significant: (0x01, 0x29) -> 0x0129. */
        constexpr uint32_t pack(uint8_t b0, uint8_t b1)
        {
            return (static_cast<uint32_t>(b0) << 8) | b1;
        }

        /** Packs a 4-byte portal ID, first byte most significant: (0x02, 0x0A, 0x03, 0x02) -> 0x020A0302. */
        constexpr uint32_t pack(uint8_t b0, uint8_t b1, uint8_t b2, uint8_t b3)
        {
            return (static_cast<uint32_t>(b0) << 24) |
                   (static_cast<uint32_t>(b1) << 16) |
                   (static_cast<uint32_t>(b2) << 8) |
                   b3;
        }
    }

    /**
     * @brief Portal Hardware IDs reported by each Skylanders portal.
     *
     * Taken from: https://github.com/Texthead1/Skylanders-Portal-IDs
     */
    enum class PortalID : uint32_t
    {
        UNK = 0x00,

        // Spyro's Adventure
        SPYROS_ADVENTURE_PS3 = portal_id_detail::pack(0x01, 0x29), // Wii/PS3 wireless, XLU83973790
        SPYROS_ADVENTURE_360 = portal_id_detail::pack(0x01, 0x28), // XLU84151790
        SPYROS_ADVENTURE_PC = portal_id_detail::pack(0x01, 0x2C),  // PC/Mac, XLU84157790
        SPYROS_ADVENTURE_3DS = portal_id_detail::pack(0x01, 0x34), // XLU84154790

        // Giants
        GIANTS = portal_id_detail::pack(0x01, 0x3D),     // XLU0000502
        GIANTS_PS3 = portal_id_detail::pack(0x01, 0x3C), // alt? PS3?, XLU0000502
        GIANTS_360 = portal_id_detail::pack(0x01, 0x48), // XLU84392790
        GIANTS_3DS = portal_id_detail::pack(0x01, 0x34), // XLU84154790 (same as SPYROS_ADVENTURE_3DS)

        // Battlegrounds (mobile)
        BATTLEGROUNDS_BLUETOOTH = portal_id_detail::pack(0x01, 0x40), // XLU84442790
        BATTLEGROUNDS_WIRED = portal_id_detail::pack(0x01, 0x3D),     // TV wired, XLU0000502 (same as GIANTS)

        // SWAP Force
        SWAP_FORCE = portal_id_detail::pack(0x02, 0x03),             // XLU0000547
        SWAP_FORCE_360 = portal_id_detail::pack(0x02, 0x03),         // XLU84704790
        SWAP_FORCE_3DS = portal_id_detail::pack(0x02, 0x02),         // XLU84721790
        SWAP_FORCE_RETAIL_DEMO = portal_id_detail::pack(0x02, 0x03), // XLU68067790

        // Trap Team
        TRAPTANIUM = portal_id_detail::pack(0x02, 0x18),            // XLU0000586
        TRAPTANIUM_360 = portal_id_detail::pack(0x02, 0x1B),        // XLU87031790
        TRAPTANIUM_XBOX_ONE = portal_id_detail::pack(0x02, 0x27),   // XLU87036790
        TRAPTANIUM_MOBILE_BLE = portal_id_detail::pack(0x02, 0x19), // XLU87131790

        // SuperChargers
        SUPERCHARGERS = portal_id_detail::pack(0x02, 0x0A, 0x03, 0x02),          // XLU0000655
        SUPERCHARGERS_360 = portal_id_detail::pack(0x02, 0x0A, 0x03, 0x02),      // XLU87504790
        SUPERCHARGERS_XBOX_ONE = portal_id_detail::pack(0x02, 0x14, 0x03, 0x02), // XLU87506790

        // Imaginators
        IMAGINATORS = portal_id_detail::pack(0x02, 0x0A, 0x05, 0x08),        // XLU0000726
        IMAGINATORS_SF_360 = portal_id_detail::pack(0x02, 0x0A, 0x05, 0x08), // XLU84704791
    };
    static_assert(static_cast<uint32_t>(PortalID::SPYROS_ADVENTURE_PS3) == 0x0129);
    static_assert(static_cast<uint32_t>(PortalID::SUPERCHARGERS) == 0x020A0302);

    static PortalID getFromBytes(const uint8_t *data, std::size_t size)
    {
        switch (size)
        {
        case 0x02:
            return static_cast<PortalID>(portal_id_detail::pack(data[0], data[1]));
        case 0x04:
            return static_cast<PortalID>(portal_id_detail::pack(data[0], data[1], data[2], data[3]));
        }

        return static_cast<PortalID>(0); // Default to an unknown ID if size is not 2 or 4
    }

    static bool hasSideLights(PortalID id)
    {
        switch (id)
        {
        case PortalID::TRAPTANIUM:
        case PortalID::TRAPTANIUM_360:
        case PortalID::TRAPTANIUM_XBOX_ONE:
        case PortalID::TRAPTANIUM_MOBILE_BLE:
            return true;
        default:
            return false;
        }
    }

    constexpr USBIdentifier PS3Identifier = {0x1430, 0x0150};
    constexpr USBIdentifier XBOX360Identifier = {0x1430, 0x1F17};

    static ToypadPlatform getToypadPlatformFromIDs(USBIdentifier identity)
    {
        if (identity == PS3Identifier)
            return ToypadPlatform::PS3;
        if (identity == XBOX360Identifier)
            return ToypadPlatform::X360;

        return ToypadPlatform::UNK;
    }
}