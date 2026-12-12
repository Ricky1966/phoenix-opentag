#include "tag_parser.h"
#include "delivery.h"
#include <cstring>

extern "C" int phoenix_decode_tag(
    const uint8_t *data,
    size_t size,
    const char *uid,
    const char *reader,
    const char *firmware,
    char *output,
    size_t capacity
) noexcept {
    if (!output || capacity == 0) return 4;
    output[0] = '\0';

    if (!data || !size || !uid || !reader || !firmware)
        return 4;

    if (std::strlen(uid) != 16) return 4;

    for (size_t i = 0; i < 16; ++i) {
        char c = uid[i];
        if (!((c >= '0' && c <= '9') ||
              (c >= 'A' && c <= 'F')))
            return 4;
    }

    try {
        SpoolData spool;
        spool.present = true;
        std::memcpy(spool.uid, uid, 17);

        switch (parseType5Tag(data, size, spool)) {
            case TagParseResult::Incomplete:
                return 1;
            case TagParseResult::Invalid:
                return 2;
            case TagParseResult::NotOpenPrintTag:
                return 3;
            case TagParseResult::Valid:
                break;
        }

        const std::string json =
            spoolJson(spool, reader, firmware);

        if (json.empty()) return 6;
        if (json.size() >= capacity) return 5;

        std::memcpy(output, json.c_str(), json.size() + 1);
        return 0;

    } catch (...) {
        return 6;
    }
}
