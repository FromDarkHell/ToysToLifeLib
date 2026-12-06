#pragma once

#include <cstdint>

namespace Common
{
    /**
     * @brief Information for a USB control transfer, used to send commands to the device.
     * This is basically only used for PS3 Skylanders which just *doesn't* use HID...???
     *
     */
    struct ControlTransferInfo
    {
        /// @brief Characteristics of the request
        uint8_t bmRequestType;
        /// @brief Specific request
        uint8_t bRequest;
        /// @brief Word-sized field that varies according to request
        uint16_t wValue;
        /// @brief Word-sized field that varies according to request; typically used to pass an index or offset
        uint16_t wIndex;
    };
}